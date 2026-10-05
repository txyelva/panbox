from __future__ import annotations

from dataclasses import replace

import unittest
from types import SimpleNamespace
from typing import Iterable
from unittest.mock import patch

from panbox.clouds.base import RemoteFile
from panbox.config import Config, TMDBConfig
from panbox.library import Layout
from panbox.pipeline import (
    _ensure_staging_season_match,
    _finalize_tv,
    _finalize_movie,
    _movie_plan,
    _cleanup_empty,
    _apply_rename_rules,
    _collect_existing_staging_items_by_name,
    _pick_query,
    _plan_tv_targets,
    scrape_folder,
    ingest,
    ingest_folder,
    _tmdb_says_variety,
    _tv_library_root,
    normalize_rename_plan,
)


class RenameOnlyCloud:
    def __init__(self) -> None:
        self.children = [RemoteFile(fid="dir1", name="第一季", is_dir=True)]
        self.renamed: list[tuple[str, str]] = []

    def list_dir(self, pdir_fid: str) -> list[RemoteFile]:
        return self.children

    def rename(self, fid: str, new_name: str) -> None:
        self.renamed.append((fid, new_name))


class FakeCloud:
    def __init__(self) -> None:
        self._next = 0
        self.path_to_fid: dict[str, str] = {}
        self.children: dict[str, list[RemoteFile]] = {}
        self.renamed: list[tuple[str, str]] = []
        self.moved: list[tuple[tuple[str, ...], str]] = []
        self.uploaded: list[tuple[str, str, str]] = []

    def mkdir_p(self, path: str) -> str:
        if path in self.path_to_fid:
            return self.path_to_fid[path]

        self._next += 1
        fid = f"dir{self._next}"
        self.path_to_fid[path] = fid
        self.children.setdefault(fid, [])

        parent_path, _, name = path.rstrip("/").rpartition("/")
        if parent_path:
            parent_fid = self.path_to_fid.get(parent_path)
            if parent_fid:
                self.children.setdefault(parent_fid, []).append(
                    RemoteFile(fid=fid, name=name, is_dir=True, parent_fid=parent_fid)
                )
        return fid

    def list_dir(self, pdir_fid: str) -> list[RemoteFile]:
        return list(self.children.get(pdir_fid, []))

    def resolve_path(self, path: str) -> str | None:
        return self.path_to_fid.get(path.rstrip("/") or "/")

    def rename(self, fid: str, new_name: str) -> None:
        self.renamed.append((fid, new_name))
        for children in self.children.values():
            for idx, child in enumerate(children):
                if child.fid == fid:
                    children[idx] = RemoteFile(
                        fid=child.fid,
                        name=new_name,
                        is_dir=child.is_dir,
                        size=child.size,
                        parent_fid=child.parent_fid,
                        fid_token=child.fid_token,
                    )

    def move(self, fids: Iterable[str], to_pdir_fid: str) -> None:
        moving = tuple(fids)
        self.moved.append((moving, to_pdir_fid))
        files = [f for children in self.children.values() for f in children if f.fid in moving]
        self.delete(moving)
        self.children.setdefault(to_pdir_fid, []).extend(
            replace(f, parent_fid=to_pdir_fid) for f in files
        )

    def delete(self, fids: Iterable[str]) -> None:
        doomed = set(fids)
        for parent, children in list(self.children.items()):
            self.children[parent] = [c for c in children if c.fid not in doomed]

    def upload_bytes(
        self,
        parent_fid: str,
        name: str,
        data: bytes,
        mime: str = "application/octet-stream",
    ) -> str:
        self._next += 1
        fid = f"file{self._next}"
        self.children.setdefault(parent_fid, []).append(
            RemoteFile(fid=fid, name=name, is_dir=False, parent_fid=parent_fid)
        )
        self.uploaded.append((parent_fid, name, mime))
        return fid


class FakeTMDB:
    def __init__(self, api_key: str, language: str) -> None:
        self.api_key = api_key
        self.language = language

    def movie_details(self, tmdb_id: int) -> dict:
        return {"id": tmdb_id, "title": "Movie", "release_date": "2026-01-01"}

    def tv_details(self, tmdb_id: int) -> dict:
        return {
            "id": tmdb_id,
            "name": "Show",
            "original_name": "Show",
            "first_air_date": "2024-01-01",
            "overview": "",
            "genres": [],
            "external_ids": {},
            "credits": {},
        }

    def tv_episode(self, tmdb_id: int, season: int, episode: int) -> dict:
        return {
            "id": 9000 + episode,
            "name": f"Episode {episode}",
            "season_number": season,
            "episode_number": episode,
            "overview": "",
            "air_date": "2024-01-01",
            "credits": {},
        }


class PipelineTest(unittest.TestCase):
    def test_staging_cleanup_keeps_subtitles_and_unrelated_folders(self):
        cloud = FakeCloud()
        staging = cloud.mkdir_p("/staging")
        subtitle_dir = cloud.mkdir_p("/staging/subtitles")
        empty_dir = cloud.mkdir_p("/staging/empty")
        unrelated_dir = cloud.mkdir_p("/staging/unrelated")
        cloud.children[subtitle_dir] = [RemoteFile("sub", "Movie.srt", False)]
        cloud.list_dir_recursive = lambda fid: cloud.list_dir(fid)
        _cleanup_empty(cloud, staging, {subtitle_dir, empty_dir})
        self.assertEqual({f.fid for f in cloud.children[staging]}, {subtitle_dir, unrelated_dir})

    def test_staging_cleanup_without_transfer_ids_does_not_scan_everything(self):
        cloud = FakeCloud()
        staging = cloud.mkdir_p("/staging")
        empty_dir = cloud.mkdir_p("/staging/unrelated")
        _cleanup_empty(cloud, staging, set())
        self.assertEqual([f.fid for f in cloud.children[staging]], [empty_dir])

    def movie_setup(self, names: list[str]):
        cfg = Config(tmdb=TMDBConfig(api_key="test"))
        cfg.policy.write_metadata = False
        cloud = FakeCloud()
        folder = cloud.mkdir_p("/staging")
        videos = [RemoteFile(fid=f"v{i}", name=name, is_dir=False, parent_fid=folder)
                  for i, name in enumerate(names)]
        cloud.children[folder] = videos
        return cfg, cloud, videos, Layout("Movie", "2026", "movie")

    def test_movie_multi_quality_preview_and_execution_agree(self):
        cfg, cloud, videos, layout = self.movie_setup([
            "Movie.1080p.WEB-DL.mkv", "Movie.2160p.WEB-DL.DV.HDR.mkv",
        ])
        with patch("panbox.pipeline.cloud_by_name", return_value=cloud), patch(
            "panbox.pipeline.TMDB", FakeTMDB
        ):
            preview = ingest_folder(cfg, "115", "/staging", tmdb_id=1,
                                    media_type="movie", dry_run=True)
            self.assertEqual(cloud.renamed, [])
            self.assertEqual(cloud.moved, [])
            result = ingest_folder(cfg, "115", "/staging", tmdb_id=1, media_type="movie")
        self.assertEqual(preview.added, result.added)
        self.assertEqual(result.added, [
            "Movie (2026) - 1080p WEB-DL.mkv",
            "Movie (2026) - 2160p WEB-DL DV HDR.mkv",
        ])
        self.assertTrue(all("part" not in n for n in result.added))

    def test_movie_share_preview_uses_same_version_plan(self):
        cfg, cloud, videos, layout = self.movie_setup([
            "Movie.1080p.mkv", "Movie.2160p.mkv",
        ])
        cloud.get_stoken = lambda *args: "test"
        cloud.list_share_recursive = lambda *args: videos
        sources = [v.name for v in videos]
        with patch("panbox.pipeline.cloud_from_url", return_value=(cloud, None)), patch(
            "panbox.pipeline.TMDB", FakeTMDB
        ):
            preview = ingest(cfg, "https://pan.baidu.com/s/test", tmdb_id=1,
                             media_type="movie", dry_run=True)
        result = _finalize_movie(cloud, cfg, cfg.baidu, layout, [(v, None) for v in videos])
        self.assertEqual(preview.added, result.added)
        self.assertEqual([r["source"] for r in preview.planned], sources)

    def test_movie_missing_quality_is_added_but_existing_version_skipped(self):
        cfg, cloud, videos, layout = self.movie_setup([
            "Movie.1080p.mkv", "Movie.2160p.mkv",
        ])
        target = cloud.mkdir_p(layout.movie_dir(cfg.drive115.library_movies))
        cloud.children[target] = [RemoteFile("existing", "Movie (2026) - 1080p.mp4", False)]
        result = _finalize_movie(cloud, cfg, cfg.drive115, layout, [(v, None) for v in videos])
        self.assertEqual(result.added, ["Movie (2026) - 2160p.mkv"])
        self.assertEqual(result.skipped_details[0]["reason"], "existing_movie_version")
        self.assertEqual(cloud.renamed, [("v1", "Movie (2026) - 2160p.mkv")])
        self.assertEqual(len(cloud.children[target]), 2)

    def test_movie_rejected_policy_only_moves_duplicate_versions(self):
        cfg, cloud, videos, layout = self.movie_setup(["Movie.1080p.mkv", "Movie.2160p.mkv"])
        cfg.policy.rejected_dir_movies = "/rejected"
        target = cloud.mkdir_p(layout.movie_dir(cfg.drive115.library_movies))
        cloud.children[target] = [RemoteFile("old", "Movie (2026) - 1080p.mkv", False)]
        result = _finalize_movie(cloud, cfg, cfg.drive115, layout, [(v, None) for v in list(videos)])
        self.assertEqual(result.added, ["Movie (2026) - 2160p.mkv"])
        rejected = cloud.resolve_path("/rejected")
        self.assertEqual([f.fid for f in cloud.children[rejected]], ["v0"])
        self.assertEqual(result.skipped_details[0]["action"], "moved_to_rejected")

    def test_movie_repeated_update_skips_both_existing_versions(self):
        cfg, cloud, videos, layout = self.movie_setup(["Movie.1080p.mkv", "Movie.2160p.mkv"])
        original = list(videos)
        _finalize_movie(cloud, cfg, cfg.drive115, layout, [(v, None) for v in original])
        copies = [replace(v, fid=v.fid + "copy") for v in original]
        rows = _movie_plan(cloud, cfg, cfg.drive115, layout, copies)
        self.assertEqual([r.get("reason") for r in rows], ["existing_movie_version"] * 2)

    def test_movie_replace_only_replaces_matching_quality(self):
        cfg, cloud, videos, layout = self.movie_setup(["Movie.1080p.mkv"])
        cfg.policy.on_movie_exists = "replace"
        target = cloud.mkdir_p(layout.movie_dir(cfg.drive115.library_movies))
        cloud.children[target] = [
            RemoteFile("low", "Movie (2026) - 1080p.mp4", False),
            RemoteFile("high", "Movie (2026) - 2160p.mkv", False),
        ]
        result = _finalize_movie(cloud, cfg, cfg.drive115, layout, [(v, None) for v in list(videos)])
        self.assertEqual(result.planned[0]["action"], "replace")
        self.assertEqual({f.fid for f in cloud.children[target]}, {"v0", "high"})

    def test_movie_replace_move_failure_restores_existing_video(self):
        cfg, cloud, videos, layout = self.movie_setup(["Movie.1080p.mkv"])
        cfg.policy.on_movie_exists = "replace"
        target = cloud.mkdir_p(layout.movie_dir(cfg.drive115.library_movies))
        old_name = "Movie (2026) - 1080p.mkv"
        cloud.children[target] = [RemoteFile("old", old_name, False)]
        cloud.move = lambda *args: (_ for _ in ()).throw(RuntimeError("rate limited"))
        result = _finalize_movie(cloud, cfg, cfg.drive115, layout, [(v, None) for v in list(videos)])
        self.assertEqual(result.status, "error")
        self.assertEqual(result.added, [])
        self.assertEqual(cloud.children[target][0].name, old_name)
        self.assertIn("rate limited", result.message)

    def test_movie_explicit_parts_preserve_source_numbers_and_order_independence(self):
        cfg, cloud, videos, layout = self.movie_setup([
            "Movie.CD2.1080p.mkv", "Movie.CD1.1080p.mkv",
        ])
        result = _finalize_movie(cloud, cfg, cfg.drive115, layout, [(v, None) for v in videos])
        self.assertEqual(result.added, [
            "Movie (2026) - part2 - 1080p.mkv", "Movie (2026) - part1 - 1080p.mkv",
        ])

    def test_movie_same_quality_ambiguous_files_do_not_overwrite_or_get_parts(self):
        cfg, cloud, videos, layout = self.movie_setup([
            "Movie.1080p-GroupA.mkv", "Movie.1080p-GroupB.mp4",
        ])
        result = _finalize_movie(cloud, cfg, cfg.drive115, layout, [(v, None) for v in videos])
        self.assertEqual(result.status, "skipped")
        self.assertEqual(result.added, [])
        self.assertEqual({r["reason"] for r in result.skipped_details}, {"movie_target_conflict"})
        self.assertEqual(cloud.moved, [])
        self.assertEqual(cloud.renamed, [])

    def test_movie_known_editions_are_distinct_versions(self):
        cfg, cloud, videos, layout = self.movie_setup([
            "Movie.1080p.Extended.mkv", "Movie.1080p.Theatrical.mkv",
        ])
        result = _finalize_movie(cloud, cfg, cfg.drive115, layout, [(v, None) for v in videos])
        self.assertEqual(result.added, [
            "Movie (2026) - Extended - 1080p.mkv", "Movie (2026) - Theatrical - 1080p.mkv",
        ])

    def test_movie_already_in_library_never_moves_or_deletes_itself(self):
        cfg, cloud, videos, layout = self.movie_setup(["Movie (2026) - 1080p.mkv"])
        target = cloud.mkdir_p(layout.movie_dir(cfg.drive115.library_movies))
        cloud.children[target] = videos
        cfg.policy.on_movie_exists = "replace"
        result = _finalize_movie(cloud, cfg, cfg.drive115, layout, [(v, None) for v in videos])
        self.assertEqual(result.skipped_details[0]["reason"], "already_in_library")
        self.assertEqual(cloud.children[target], videos)
        self.assertEqual(cloud.moved, [])

    def test_movie_unknown_quality_with_existing_library_requires_review(self):
        cfg, cloud, videos, layout = self.movie_setup(["unknown.mkv"])
        target = cloud.mkdir_p(layout.movie_dir(cfg.drive115.library_movies))
        cloud.children[target] = [RemoteFile("existing", "Movie (2026) - 2160p.mkv", False)]
        rows = _movie_plan(cloud, cfg, cfg.drive115, layout, videos)
        self.assertEqual(rows[0]["reason"], "movie_version_unresolved")

    def test_ingest_folder_rename_plan_reaches_cloud_when_final_name_is_identical(self):
        cfg, cloud, videos, layout = self.movie_setup(["unnamed.mkv"])
        with patch("panbox.pipeline.cloud_by_name", return_value=cloud), patch(
            "panbox.pipeline.TMDB", FakeTMDB
        ):
            result = ingest_folder(cfg, "115", "/staging", tmdb_id=1, media_type="movie",
                                   rename_plan={"unnamed.mkv": "Movie (2026) - 1080p.mkv"})
        self.assertEqual(result.added, ["Movie (2026) - 1080p.mkv"])
        self.assertIn(("v0", "Movie (2026) - 1080p.mkv"), cloud.renamed)

    def test_partial_share_transfer_does_not_finalize_incomplete_movie(self):
        cfg, cloud, videos, layout = self.movie_setup(["Movie.1080p.mkv", "Movie.2160p.mkv"])
        cloud.get_stoken = lambda *args: "test"
        cloud.list_share_recursive = lambda *args: list(videos)
        cloud.list_share = lambda *args: list(videos)
        cloud.save_share = lambda *args: [videos[0].fid]
        cloud.path_to_fid[cfg.baidu.staging_movies] = cloud.path_to_fid["/staging"]
        with patch("panbox.pipeline.cloud_from_url", return_value=(cloud, None)), patch(
            "panbox.pipeline.TMDB", FakeTMDB
        ), patch("panbox.pipeline.time.time", side_effect=[0, 100]):
            result = ingest(cfg, "https://pan.baidu.com/s/test", tmdb_id=1, media_type="movie")
        self.assertEqual(result.status, "error")
        self.assertIn("1/2", result.message)
        self.assertEqual(cloud.moved, [])
        self.assertEqual(cloud.renamed, [])

    def test_movie_metadata_failure_is_reported_in_json(self):
        cfg, cloud, videos, layout = self.movie_setup(["Movie.1080p.mkv"])
        cfg.policy.write_metadata = True
        with patch("panbox.pipeline.cloud_by_name", return_value=cloud), patch(
            "panbox.pipeline.TMDB", FakeTMDB
        ), patch("panbox.pipeline._write_show_metadata", side_effect=RuntimeError("rate limited")):
            result = ingest_folder(cfg, "115", "/staging", tmdb_id=1, media_type="movie")
        self.assertEqual(result.added, ["Movie (2026) - 1080p.mkv"])
        self.assertEqual(result.metadata[0]["status"], "error")
        self.assertEqual(result.metadata[0]["message"], "rate limited")

    def test_tv_episode_metadata_failure_is_reported_in_json(self):
        cfg = Config(tmdb=TMDBConfig(api_key="test"))
        cloud = FakeCloud()
        video = RemoteFile("v1", "Show.S01E01.mkv", False)
        with patch("panbox.pipeline._write_episode_metadata", side_effect=RuntimeError("upload failed")):
            result = _finalize_tv(cloud, cfg, cfg.drive115, Layout("Show", "2024", "tv"),
                                  [(video, None)], 1, tmdb=FakeTMDB("test", "zh-CN"), tmdb_id=1)
        self.assertEqual(result.added, ["Show - S01E01.mkv"])
        self.assertEqual(result.metadata[0]["status"], "error")
        self.assertEqual(result.metadata[0]["message"], "upload failed")

    def test_variety_tmdb_failure_is_not_reported_as_unmatched_resource(self):
        cfg = Config(tmdb=TMDBConfig(api_key="test"))
        cloud = FakeCloud()
        tmdb = SimpleNamespace(tv_season=lambda *args: (_ for _ in ()).throw(RuntimeError("timeout")))
        result = _finalize_tv(cloud, cfg, cfg.drive115, Layout("Show", "2024", "tv"),
                              [(RemoteFile("v1", "Show.S01E01.mkv", False), None)],
                              1, tmdb=tmdb, tmdb_id=1, variety=True)
        self.assertEqual(result.status, "error")
        self.assertIn("timeout", result.message)
        self.assertEqual(result.skipped_details, [])
        self.assertEqual(cloud.moved, [])

    def test_ensure_staging_season_match_replaces_chinese_season_name(self) -> None:
        cloud = RenameOnlyCloud()

        _ensure_staging_season_match(cloud, "staging", {"dir1"}, season_hint=2)

        self.assertEqual(cloud.renamed, [("dir1", "第2季")])

    def test_finalize_tv_does_not_duplicate_orphan_skipped_names(self) -> None:
        cfg = Config(tmdb=TMDBConfig(api_key="test"))
        cloud_cfg = SimpleNamespace(library_tv="/TV", rejected_dir_tv="")
        layout = Layout(title="Show", year="2024", media_type="tv")
        cloud = FakeCloud()
        staged = [
            (RemoteFile(fid="video1", name="Show.S01E01.mkv", is_dir=False), None),
            (RemoteFile(fid="video2", name="unparsed.video.mkv", is_dir=False), None),
        ]

        result = _finalize_tv(
            cloud, cfg, cloud_cfg, layout, staged, season_hint=None
        )

        self.assertEqual(result.status, "ok")
        self.assertEqual(result.skipped, ["unparsed.video.mkv"])
        self.assertEqual(result.added, ["Show - S01E01.mkv"])

    def test_finalize_tv_can_use_variety_library_root(self) -> None:
        cfg = Config(tmdb=TMDBConfig(api_key="test"))
        cloud_cfg = SimpleNamespace(library_tv="/TV", rejected_dir_tv="")
        layout = Layout(title="奔跑吧", year="2014", media_type="tv")
        cloud = FakeCloud()
        staged = [(RemoteFile(fid="video1", name="奔跑吧.S14E01.mp4", is_dir=False), None)]

        result = _finalize_tv(
            cloud, cfg, cloud_cfg, layout, staged, season_hint=None,
            library_tv_root="/Variety",
        )

        self.assertEqual(result.status, "ok")
        self.assertEqual(result.path, "/Variety/奔跑吧 (2014)/Season 14")
        self.assertEqual(result.added, ["奔跑吧 - S14E01.mp4"])

    def test_finalize_tv_reports_existing_episode_skip_reason(self) -> None:
        cfg = Config(tmdb=TMDBConfig(api_key="test"))
        cloud_cfg = SimpleNamespace(library_tv="/TV", rejected_dir_tv="")
        layout = Layout(title="Show", year="2024", media_type="tv")
        cloud = FakeCloud()
        cloud.mkdir_p("/TV/Show (2024)")
        season_fid = cloud.mkdir_p("/TV/Show (2024)/Season 01")
        cloud.children[season_fid].append(
            RemoteFile(fid="existing1", name="Show - S01E01.mkv", is_dir=False)
        )
        staged = [
            (RemoteFile(fid="video1", name="01 4K.mp4", is_dir=False), None),
        ]

        result = _finalize_tv(
            cloud, cfg, cloud_cfg, layout, staged, season_hint=1
        )

        self.assertEqual(result.added, [])
        self.assertEqual(result.skipped, ["01 4K.mp4"])
        self.assertEqual(result.skipped_details[0]["reason"], "existing_episode")
        self.assertEqual(result.skipped_details[0]["episodes"], [1])

    def test_tmdb_variety_detection_uses_type_or_genre(self) -> None:
        self.assertTrue(_tmdb_says_variety({"type": "Reality", "genres": []}))
        self.assertTrue(_tmdb_says_variety({"genres": [{"id": 10764, "name": "真人秀"}]}))
        self.assertFalse(_tmdb_says_variety({"type": "Scripted", "genres": [{"id": 18, "name": "剧情"}]}))

    def test_tv_library_root_defaults_variety_to_sibling_folder(self) -> None:
        cloud_cfg = SimpleNamespace(library_tv="/TV", library_variety="")
        self.assertEqual(_tv_library_root(cloud_cfg, is_variety=False), "/TV")
        self.assertEqual(_tv_library_root(cloud_cfg, is_variety=True), "/Variety")
        cloud_cfg.library_variety = "/Variety"
        self.assertEqual(_tv_library_root(cloud_cfg, is_variety=True), "/Variety")

    def test_rename_plan_updates_virtual_staged_names(self) -> None:
        staged = [
            (RemoteFile(fid="v1", name="20260505.mp4", is_dir=False), None),
        ]
        rules = normalize_rename_plan({
            "20260505.mp4": "Show - S01E03.mp4",
        })

        renamed_staged, rows = _apply_rename_rules(
            None, staged, rules, dry_run=True
        )

        self.assertEqual(renamed_staged[0][0].name, "Show - S01E03.mp4")
        self.assertEqual(rows[0]["source"], "20260505.mp4")
        self.assertEqual(rows[0]["target"], "Show - S01E03.mp4")

    def test_plan_tv_targets_uses_renamed_names(self) -> None:
        layout = Layout(title="Show", year="2026", media_type="tv")
        staged = [
            (RemoteFile(fid="v1", name="Show - S01E03.mp4", is_dir=False), None),
        ]

        added, skipped, skipped_details = _plan_tv_targets(
            layout, staged, season_hint=None
        )

        self.assertEqual(added, ["Show - S01E03.mp4"])
        self.assertEqual(skipped, [])
        self.assertEqual(skipped_details, [])

    def test_plan_tv_targets_preserves_media_tags_from_source_name(self) -> None:
        layout = Layout(title="Show", year="2026", media_type="tv")
        staged = [
            (
                RemoteFile(
                    fid="v1",
                    name="Show.S01E03.2160p.WEB-DL.H265.DDP5.1.mkv",
                    is_dir=False,
                ),
                None,
            ),
        ]

        added, skipped, skipped_details = _plan_tv_targets(
            layout, staged, season_hint=None
        )

        self.assertEqual(
            added,
            ["Show - S01E03 - 2160p WEB-DL DDP5.1 H.265.mkv"],
        )
        self.assertEqual(skipped, [])
        self.assertEqual(skipped_details, [])

    def test_plan_tv_targets_reports_unparsed_episode_reason(self) -> None:
        layout = Layout(title="Show", year="2026", media_type="tv")
        staged = [
            (RemoteFile(fid="v1", name="bonus.clip.mp4", is_dir=False), None),
        ]

        added, skipped, skipped_details = _plan_tv_targets(
            layout, staged, season_hint=1
        )

        self.assertEqual(added, [])
        self.assertEqual(skipped, ["bonus.clip.mp4"])
        self.assertEqual(skipped_details[0]["reason"], "unparsed_episode")

    def test_tv_season_hint_ignores_season_release_year_for_search(self) -> None:
        pick = _pick_query([], "黑袍纠察队 第五季(2026)", "tv")

        self.assertEqual(pick.query, "黑袍纠察队")
        self.assertEqual(pick.season, 5)
        self.assertIsNone(pick.year)

    def test_existing_staging_items_can_be_reused_for_duplicate_115_receive(self) -> None:
        cloud = FakeCloud()
        staging_fid = cloud.mkdir_p("/staging")
        show_fid = cloud.mkdir_p("/staging/The Boys S05")
        cloud.children[show_fid].append(
            RemoteFile(
                fid="video1",
                name="The.Boys.S05E01.mkv",
                is_dir=False,
                size=123,
                parent_fid=show_fid,
            )
        )
        share_videos = [
            RemoteFile(fid="share1", name="The.Boys.S05E01.mkv", is_dir=False, size=123)
        ]

        staged = _collect_existing_staging_items_by_name(
            cloud, staging_fid, {"The Boys S05"}, share_videos
        )

        self.assertEqual([v.name for v, _ in staged], ["The.Boys.S05E01.mkv"])

    def test_scrape_folder_backfills_existing_tv_metadata(self) -> None:
        cfg = Config(tmdb=TMDBConfig(api_key="test"))
        cloud = FakeCloud()
        show_fid = cloud.mkdir_p("/TV/Show (2024)")
        season_fid = cloud.mkdir_p("/TV/Show (2024)/Season 01")
        cloud.children[season_fid].append(
            RemoteFile(
                fid="video1",
                name="Show - S01E01.mkv",
                is_dir=False,
                parent_fid=season_fid,
            )
        )

        with patch("panbox.pipeline.cloud_by_name", return_value=cloud), patch(
            "panbox.pipeline.TMDB", FakeTMDB
        ):
            result = scrape_folder(
                cfg,
                "115",
                "/TV/Show (2024)",
                tmdb_id=123,
                media_type="tv",
                season=1,
            )

        self.assertEqual(result.status, "ok")
        self.assertEqual(result.path, "/TV/Show (2024)")
        self.assertEqual(result.skipped, [])
        self.assertEqual(
            {(row["name"], row["status"]) for row in result.metadata},
            {
                ("tvshow.nfo", "created"),
                ("Show - S01E01.nfo", "created"),
            },
        )
        self.assertIn((show_fid, "tvshow.nfo", "application/xml"), cloud.uploaded)
        self.assertIn((season_fid, "Show - S01E01.nfo", "application/xml"), cloud.uploaded)


if __name__ == "__main__":
    unittest.main()
