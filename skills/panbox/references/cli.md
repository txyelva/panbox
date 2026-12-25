# CLI 与 JSON 契约

## CLI

```bash
panbox ingest <URL> \
    [--hint "准确剧名"] \
    [--type movie|tv] \
    [--tmdb-id 12345] \
    [--season 14] \
    [--variety] \
    [--rename-plan rename-plan.json] \
    [--passcode XXXX] \
    [--yes] \
    [--dry-run] \
    --json

panbox ingest-folder <网盘内目录路径> \
    --cloud quark|ali|115|baidu \
    [--hint "准确剧名"] \
    [--type movie|tv] \
    [--tmdb-id 12345] \
    [--season 14] \
    [--variety] \
    [--rename-plan rename-plan.json] \
    [--yes] \
    [--dry-run] \
    --json

panbox scrape-folder <网盘内目录路径> \
    --cloud quark|ali|115|baidu \
    [--hint "准确剧名"] \
    [--type movie|tv] \
    [--tmdb-id 12345] \
    [--season 14] \
    [--variety] \
    [--rename-plan rename-plan.json] \
    [--force] \
    [--yes] \
    [--dry-run] \
    --json

panbox search <片名或剧名> \
    [--cloud 115|ali|aliyun|quark|baidu]... \
    [--type movie|tv] \
    [--season 6] \
    [--tmdb-id 12345] \
    [--variety] \
    [--limit 8] \
    [--base-url https://so.252035.xyz] \
    [--refresh] \
    [--check-links] \
    --json
```

以上入库、搜索和刮削命令使用 `--json`。下文扩展能力以所安装 CLI 的帮助为准。`panbox mp copy` 和 `panbox mp handoff` 自带 JSON 输出，不额外传 `--json`。

返回 JSON 字段:

| 字段 | 含义 |
|---|---|
| `status` | 独立模式使用 `ok`、`need_confirm`、`skipped`、`error`。115 验收另有 `pending`、`partial`、`review`、`unverified` |
| `final_115` | 正式目标和本批实盘核对。详见 [115 验收与恢复](moviepilot.md) |
| `source_status` / `reused_files` | 源盘结果及复用的源库文件 |
| `copy_115` | Helper 单份回执或分批 jobs，不能代替实盘核验 |
| `type` | `movie` 或 `tv` |
| `tmdb_id` | TMDB ID |
| `title` / `year` | TMDB 标准化标题和年份 |
| `path` | 源盘目录，跨盘最终位置见 `final_115.destination` |
| `added` | 本次入库的文件名列表 |
| `skipped` | 被跳过(库里已有或解析失败)的文件 |
| `skipped_details` | 跳过原因明细,每项含 `name/reason`,可能还有 `season/episodes/target/action` |
| `candidates` | `status=need_confirm` 时的候选 TMDB 结果,含 `tmdb_id/title/year/type/overview` |
| `planned` | dry-run 计划映射；TV/综艺含 `source/target/season/episodes/target_dir/action`，115 模式按 `add / skip / reuse_source / wait / defer / review` 区分；综艺另含 `score/reasons` |
| `renamed` | dry-run 或执行时的批量重命名映射,含 `source/target/fid` |
| `metadata` | 元数据补写结果,含 `kind/name/path/status/message`;`status` 可能是 `created` / `exists` / `would_create` / `would_overwrite` / `overwritten` / `error` |
| `message` | 补充说明或错误信息 |

`panbox search` 返回 JSON 字段:

| 字段 | 含义 |
|---|---|
| `status` | `ok` / `error` |
| `query` | 搜索关键词 |
| `base_url` | 使用的 PanSou API 地址,默认 `https://so.252035.xyz` |
| `total` | PanSou 返回的候选总数 |
| `cloud_types` | 本次搜索限制的网盘类型 |
| `searched_queries` | 实际使用的搜索关键词;传 `--season` 时会包含 S06/第六季等变体 |
| `candidates` | 候选资源数组,每项含 `index/cloud/panbox_cloud/url/password/note/datetime/source/score/signals/check_state/check_summary/suggested_ingest_args` |

`score/signals` 只用于排序和人工判断,不要当作入库成功依据。真正能否入库,必须在用户选候选后继续跑 `suggested_ingest_args` 对应的 `panbox ingest ... --dry-run --json`。

`panbox search` 的网盘范围规则:

- 用户明确说“找 115/夸克/百度/阿里资源”时,必须加对应 `--cloud`。
- 用户没有指定网盘时,不要手动补全所有网盘;直接不带 `--cloud`,让 panbox 按配置里已填凭据的网盘自动过滤。
- 返回 JSON 的 `cloud_source=configured` 表示使用了已配置网盘过滤;`cloud_source=explicit` 表示用户或 agent 显式传了 `--cloud`。
- 如果返回“未指定 --cloud,且配置里没有已启用的网盘凭据”,要让用户先配置网盘或明确指定要搜哪个网盘。
- 用户说“更新 S06 / 第六季 / 库里已有 S06”时,必须给 `panbox search` 加 `--type tv --season 6`。
- 用户说的是综艺,或目标在 Variety 库,或你已经知道该条目是 Reality/真人秀,必须给 `panbox search` 和后续 `ingest` 都带 `--variety`。
- 不要常规使用 `--check-links`;当前公共站可能不开放检测接口。`check_state=unavailable` 只表示检测接口不可用,绝不表示资源失效。


## 各云盘注意事项

| 云盘 | URL 格式 | 密码参数 | 凭据 |
|---|---|---|---|
| 夸克 | `pan.quark.cn/s/XXX` | `?pwd=XXXX` | cookie |
| 阿里云盘 | `alipan.com/s/XXX` 或 `aliyundrive.com/s/XXX` | 无密码 | refresh_token |
| 115 | `115.com/s/XXX` 或 `115cdn.com/s/XXX` | `?password=XXXX` | cookie(UID/CID/SEID) |
| 百度网盘 | `pan.baidu.com/s/XXX` | `?pwd=XXXX` | cookie(BDUSS/BAIDUID/STOKEN) |

**115 接收**使用独立暂存目录。接收回执不返回文件 ID 时核对接收前后差异、大小及季号。快照差为空、重名或身份不明就停止，不认领同名旧暂存。115 直接入库不发起跨盘复制。

## 配置

配置文件 `~/.config/panbox/config.yaml`:

```yaml
tmdb:
  api_key: "..."
  language: zh-CN
clouds:
  quark:
    cookie: "..."           # 夸克网页登录后 F12 复制
    staging_movies: /影视剧/待刮削/待刮削电影
    staging_tv:     /影视剧/待刮削/待刮削电视剧
    library_movies: /影视剧/Movies
    library_tv:     /影视剧/TV
    library_variety: /影视剧/Variety
  ali:
    refresh_token: "..."    # alipan.com 登录后本地存储里拿
    staging_movies: /影视剧/待刮削/待刮削电影
    staging_tv:     /影视剧/待刮削/待刮削电视剧
    library_movies: /影视剧/Movies
    library_tv:     /影视剧/TV
    library_variety: /影视剧/Variety
  "115":                    # 注意引号,YAML 中纯数字 key 需加引号
    cookie: "UID=xxx; CID=xxx; SEID=xxx"   # F12 → Application → Cookies
    staging_movies: /影视剧/待刮削/待刮削电影
    staging_tv:     /影视剧/待刮削/待刮削电视剧
    library_movies: /影视剧/Movies
    library_tv:     /影视剧/TV
    library_variety: /影视剧/Variety
  baidu:
    cookie: "BDUSS=xxx; STOKEN=xxx; BAIDUID=xxx"   # 百度网盘网页登录后 F12 复制 Cookie
    staging_movies: /影视剧/待刮削/待刮削电影
    staging_tv:     /影视剧/待刮削/待刮削电视剧
    library_movies: /影视剧/Movies
    library_tv:     /影视剧/TV
    library_variety: /影视剧/Variety
policy:
  on_movie_exists: skip        # skip | replace
  on_tv_incomplete: diff_only  # diff_only 只补新集
  ask_when_ambiguous: true
  write_metadata: true         # 自动写 NFO + poster/fanart + 每集 thumb
```

调试用:
- `panbox doctor` — 检查配置和多云盘连通性
- `panbox identify --name "..."` — 只识别不入库,验证 hint 解析
- `panbox config path` — 打印配置路径

## 转存结果不明

1. 先区分预演、已提交和回执未知。若服务提供容量，按本次缺项字节数加附件余量核对源盘空间。百度的预演中 `space_shortage=false` 不保证容量充足。容量不足可解释风险，腾出空间不能证明旧任务已终止。
2. 查原任务号、原批清单、实际专用暂存路径、源库和 115 正式库。正在接收时按原编号查询。服务端未返回任务号或错误码就说明未知。区分路径不存在、读取失败和目录为空。
3. 文件迟到时对照原清单核对来源、季集、对象身份、非零字节数与可用指纹。托管接收用下节回执续办。旧版未托管目录需有本批独立目录与可验证的接收前后差异，确认文件稳定后才预演 `ingest-folder`。源库已完成就只查跨盘复制。
4. 只读复核不写入。不能排除重复时不自行重发。用户已明确接受重复风险并授权重转一次时，先查迟到结果、重新预演，只对仍缺项用受支持的独立新批次，保留原记录。已有同批保护时不要改清单或关闭保护；仅在支持独立备存时先核实名单，再从实际新目录续办。本次写回执仍不明就只对账，不再重提。

## 夸克和百度暂存回执

夸克和百度分别通过 `clouds.quark.cleanup_received` 和 `clouds.baidu.cleanup_received` 启用，默认关闭。也可在配置文件名后加 `.quark-cleanup` 或 `.baidu-cleanup`，在这个独立文件中写入 `enabled`。显式布尔配置优先。停用时将相应配置设为 false 或移走对应开关文件。保留清单，停用期间不会执行该盘清理。

- `panbox cleanup --json` 只读本机清单。查看 `enabled`（夸克）、`baidu_enabled`（百度）及 `cleanup[].cloud/batch/status/paths/removed_files/removed_dirs/protected/reason`。指定批号可查已完成记录。入库命令直接返回单个 `cleanup` 对象。清理未完成时正式入库命令非零退出，源盘已新增的文件仍可正常交接。
- 百度只接收选定视频叶文件。独立目录位于 `staging_movies` 或 `staging_tv` 下的 `_panbox-receive/<批号>-<序号>`。核对共享父目录 ID、新建目录回执、分享源 ID、转存目标 ID、路径、文件类型、大小和可用指纹。重复、无新增、未匹配或确认失败时也要看回执。只在已终结时清理本批无依赖的临时文件，再次核空后才移除本批目录。百度按路径提交删除，最后一次核对和提交之间仍有并发风险，勿向该目录另写文件。共享父目录始终保留。
- `panbox cleanup BATCH --apply --json` 会续办指定批次，可能执行清理。只读查看用 `panbox cleanup BATCH --json`。转存回执未明是 `receiving`，迟到的成功验盘后为 `pending`。回执只报成功但没有可关联的目标 ID 时保留原目录。不要根据目录名、数量或同名文件补认。未知删除没有任务号时只回读，不盲目重发。清理未确认是 `cleanup`，看 `reason` 和百度的 `remaining_dirs`。只有 `done` 表示本批已核清。
- 对已验盘的待入库路径，先运行 `panbox ingest-folder PATH --cloud baidu --resume-batch BATCH --tmdb-id ID --type tv --dry-run --json`。夸克使用 `--cloud quark`。保留原任务类型、季号、改名等参数。确认后去掉预演参数。多个路径分别处理，全部完成才清理。普通 `ingest-folder` 不授权清理原目录。
- 仅在确认已放弃或单独完成入库，且没有在途、恢复或复制依赖时，用 `panbox cleanup BATCH --apply --finish --json` 终结待定批。不能覆盖身份校验、受保护 ID 或未知操作。百度托管入库只新增，遇到已有电影版本跳过。两盘正式库正片、元数据和目录始终留给用户管理。
- `panbox recover` 还会恢复洗版，单独处理暂存请使用 `cleanup`。不要操作历史 temp、共享目录、rejected、MP 降级转存、洗版、备份或回收站。115 复制另行核实，接单不代表验盘通过。

## 普通 TV 多季合集

用户明确要整个多季合集时，使用公开参数 `--all-seasons`，不要循环强传一个 `--season`，也不要绕过季号冲突检查：

~~~bash
panbox ingest "URL" --tmdb-id ID --type tv --all-seasons --dry-run --json
panbox ingest-folder "PATH" --cloud baidu --tmdb-id ID --type tv --all-seasons --dry-run --json
~~~

该参数仅支持 `ingest` / `ingest-folder`，与 `--season`、`--variety`、`--type movie` 互斥；自动识别为综艺或综艺路由同样停止，综艺仍逐季明确映射。文件名或祖先目录必须提供可靠季号，且全部证据一致；未知季号绝不默认为 S01。任一视频存在 `missing_season`、`season_conflict` 或 `special_requires_mapping`，整次预检返回 `need_confirm`，不开始转存/落库。特辑/SP/OVA/S00 不猜成正季；核对后用明确逐文件映射另行单季处理。

核对 `planned` 中每个 `season/episodes/target_dir/action`：各季独立检查正式库与批内重复，每集元数据使用对应季号。正式执行保留 `--all-seasons`，只移除 `--dry-run`。单季 `--season` 不是覆盖源季号的开关，混入其他季时不能强灌目标季。

多季模式不自动创建单季 MP handoff，追更需求另行逐季核对。百度分享 URL 的 `#list/path` fragment 暂未支持子目录选择；需要限定范围时使用已转存目录入口，不能声称仅处理 fragment 所指子目录。

### 精确排除已确认不处理的文件

仅在用户明确指定文件时，对 `ingest` / `ingest-folder` 追加可重复的 `--exclude-file '完整原始文件名.mkv'`。区分大小写、标点及扩展名，按源视频 basename 精确匹配，不做子串、通配符或特辑类别匹配，不接受路径。每个指定名字必须唯一命中一个视频；零匹配、重名歧义、排除后为空均停止且不写入。重复指定同名参数幂等。

例如用户明确跳过白色圣诞时：

~~~bash
panbox ingest "SHARE_URL" --tmdb-id 42009 --type tv --all-seasons --exclude-file '圣诞特辑.白色圣诞..mkv' --dry-run --json
~~~

排除发生在重命名、身份识别和季号检查之前；其他文件仍完整接受身份/季号/特辑冲突保护。JSON 的 `exclude_files` 记录请求，`excluded` 与 `skipped_details` 记录 `explicit_exclude_file`、原文件名、fid 和父目录。正式执行必须原样保留排除参数。分享排除模式只转存保留的视频叶文件，不转存含排除项的祖先目录（也不顺带转存非视频附件）；保留视频重名时预检停止，避免扁平转存碰撞及跨季串集。转存后保留源季号证据，遇到意外文件或改名停止落库；不复用 staging 中仅同名的旧文件。目录入口不移动或重命名排除项。
