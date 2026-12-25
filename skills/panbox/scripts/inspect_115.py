"""Read a single-season TV delivery from the local journal. Never submit or retry."""

import argparse
import json
import re
from pathlib import PurePosixPath


class InvalidEvidence(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise InvalidEvidence(reason)


def inspect_delivery(args):
    from panbox import final115
    from panbox.config import Config
    from panbox.moviepilot import copy_id
    from panbox.outbox import copy_root, digest

    require(re.fullmatch("[0-9a-f]{32}", args.job_id), "invalid_job_id")
    dest = PurePosixPath(args.destination)
    require(dest.anchor == "/" and ".." not in dest.parts and dest.name
            and str(dest) == args.destination, "invalid_destination")
    matches = []
    for path in copy_root().glob("*/*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        if args.job_id in data.get("groups", {}):
            matches.append(data)
    require(len(matches) == 1, "no_unique_journal")
    job = matches[0]
    group = job["groups"][args.job_id]
    payload = group["payload"]
    scope = job["final_115"]
    identity = scope["identity"]
    cfg = Config.load()
    require(job["bridge"] == digest(cfg.moviepilot.base_url), "bridge_changed")
    require(group["attempts"] > 0 and copy_id(payload) == args.job_id, "invalid_request")
    require(payload["source_show"] == scope["source"] and scope["destination"] == str(dest),
            "path_mismatch")
    require(identity["media_type"] == payload["media_type"] == "tv"
            and identity["tmdb_id"] == payload["tmdb_id"] == args.tmdb_id
            and identity["profile"] == payload["profile"]
            and identity["season"] == args.season > 0, "identity_mismatch")

    # A partial or multi-season scope must not certify the requested batch.
    expected = {}
    for row in scope["videos"] + scope["companions"]:
        name = row.get("source_name") or row["name"]
        key = (row["season"], name)
        require(key not in expected and row["size"] > 0
                and row["season"] in (None, args.season), "invalid_scope")
        expected[key] = row["size"]
    require(scope["videos"] and all(v["season"] == args.season and v["episodes"]
                                    for v in scope["videos"]), "invalid_season")
    for row in payload["files"]:
        key = (row["season"], PurePosixPath(row["path"]).name)
        require(key in expected and expected[key] == row["size"], "incomplete_scope")
    report = final115.inspect(cfg, scope)
    require(report["destination"] == str(dest)
            and len(report["files"]) == len(scope["videos"]), "inconsistent_inventory")
    complete = (report["status"] == "verified" and report["verified"] == report["total"]
                == len(scope["videos"]) and not report["missing_metadata"]
                and not report["metadata_conflicts"] and not report["metadata_error"])
    # Keep cloud filenames, connection details and raw exceptions out of logs.
    return {
        "check": "independent_115_inventory",
        "complete": complete,
        "final_115": {key: report[key] for key in ("status", "verified", "total")},
        "episodes": [{"episodes": video["episodes"], "expected_bytes": video["size"],
                      "status": result["status"]}
                     for video, result in zip(scope["videos"], report["files"])],
        "expected_attachments": len(scope["companions"]),
        "missing_metadata": len(report["missing_metadata"]),
        "metadata_conflicts": len(report["metadata_conflicts"]),
        "metadata_error": report["metadata_error"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job_id")
    parser.add_argument("--tmdb-id", type=int, required=True)
    parser.add_argument("--season", type=int, required=True)
    parser.add_argument("--destination", required=True)
    args = parser.parse_args()
    try:
        result = inspect_delivery(args)
    except ImportError:
        result = {"complete": False, "error": "requires_panbox_final115"}
    except InvalidEvidence as exc:
        result = {"complete": False, "error": str(exc)}
    except Exception:
        result = {"complete": False, "error": "journal_or_inventory_unverified"}
    print(json.dumps(result))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
