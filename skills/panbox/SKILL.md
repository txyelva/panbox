---
name: panbox
description: 网盘入库 — 把夸克/阿里云盘/115网盘/百度网盘分享链接自动转存、TMDB 识别、按 Plex/Emby 布局重命名落库,每集自动生成 NFO + 缩略图。遇到已有剧集只补新集。触发词:pan.quark.cn、alipan.com、aliyundrive.com、115.com、115cdn.com、pan.baidu.com、夸克分享、阿里云盘、115分享、百度分享、入库、刮削、转存归档。
agents: [claude-code, openclaw, hermes, any-bash-capable-agent]
requires: panbox CLI (https://github.com/txyelva/panbox)
---

# panbox — 网盘入库

> **适用 Agent**:Claude Code · OpenClaw · Hermes · 任何支持 Bash 工具调用的 Agent
>
> **前提**:本机已安装 `panbox` CLI 并完成配置。一键安装见 [install.sh](https://github.com/txyelva/panbox)

一条命令完成「转存 → 识别 → 落库 → 刮削」:`panbox ingest <URL> --hint "<准确名>" --json`。根据 URL 自动选云盘(夸克 / 阿里云盘 / 115 / 百度网盘),落库后自动写 `tvshow.nfo` / `movie.nfo`、poster/fanart、每集 `episodedetails` NFO 和缩略图(TMDB 有图时)。

## 何时触发

满足任一条件就用这个 skill:

- 用户消息里包含以下任一链接:
  - 夸克:`https://pan.quark.cn/s/...`
  - 阿里云盘:`https://www.alipan.com/s/...` 或 `https://www.aliyundrive.com/s/...`
  - 115:`https://115.com/s/...` 或 `https://115cdn.com/s/...`
  - 百度网盘:`https://pan.baidu.com/s/...`
- 用户明确说「帮我入库」「刮削一下」「转存并归档」「这个剧加到库里」之类
- 用户只说「更新某剧」「收录某电影/电视剧/综艺」但没有给网盘链接 → 先用 `panbox search` 找候选资源,让用户选择
- 用户说「看看这个链接」并带网盘链接 → 通常也是入库意图,先问一句确认

**不适用**:单纯问链接内容是什么、或只想本地下载。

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

**必须加 `--json`**,拿结构化结果再向用户汇报。不要解析人类输出。

返回 JSON 字段:

| 字段 | 含义 |
|---|---|
| `status` | `ok` / `need_confirm` / `skipped` / `error` |
| `type` | `movie` 或 `tv` |
| `tmdb_id` | TMDB ID |
| `title` / `year` | TMDB 标准化标题和年份 |
| `path` | 最终落地的目录路径 |
| `added` | 本次入库的文件名列表 |
| `skipped` | 被跳过(库里已有或解析失败)的文件 |
| `skipped_details` | 跳过原因明细,每项含 `name/reason`,可能还有 `season/episodes/target/action` |
| `candidates` | `status=need_confirm` 时的候选 TMDB 结果,含 `tmdb_id/title/year/type/overview` |
| `planned` | dry-run 计划映射,综艺严格模式下含 `episode/source/target/score/reasons` |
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

## 可恢复工作流:分享、已转存、已入库

panbox 的核心原则是按“当前真实状态”继续,不要为了回到理想入口而删除重来:

- 用户只说要更新/收录,但没有链接 → `panbox search "<片名或剧名>" --json`,展示候选给用户选
- 还在分享链接里,未转存 → `panbox ingest <URL> ...`
- 已经转存到自己网盘的临时目录,还没归库 → `panbox ingest-folder "<目录路径>" --cloud <云盘> ...`
- 已经在媒体库或用户手动放好,只缺 NFO/海报/缩略图 → `panbox scrape-folder "<目录路径>" --cloud <云盘> ...`
- 只想验证标题/TMDB → `panbox identify --name/--file ...`

如果 OpenClaw/Claude 上一轮提示“31 集都 skipped,但没有生成元数据”,下一步不是建议 TinyMediaManager、删除重入库,也不是说 panbox 做不了;应该直接用 `scrape-folder` 补元数据。

## 批量重命名

当文件名太乱、日期缺年份、只有日期/期名导致 panbox 识别不了时,不要再用旧包装脚本,也不要调用内部私有函数。使用正式参数:

- 分享链接流程:`panbox ingest ... --rename-plan rename-plan.json --dry-run --json`
- 已经转存到自己网盘里的目录:`panbox ingest-folder "<目录路径>" --cloud <云盘> ... --dry-run --json`
- 已经在媒体库里,只需要原地改名和补元数据:`panbox scrape-folder "<目录路径>" --cloud <云盘> ... --rename-plan rename-plan.json --dry-run --json`

`rename-plan.json` 支持对象映射:

```json
{
  "0505.mp4": "Show - S01E03.mp4",
  "第3期下.mp4": "Show - S01E04.mp4"
}
```

也支持数组:

```json
[
  {"source": "0505.mp4", "target": "Show - S01E03.mp4"},
  {"source": "第3期下.mp4", "target": "Show - S01E04.mp4"}
]
```

如果同目录有重名文件,计划项可加 `fid` 精确命中。`target` 只能是文件名,不能带路径。

工作流:

1. 先列出用户要改名的源文件名和目标名,让用户确认。
2. 写 `rename-plan.json`。
3. 先 dry-run,检查 JSON 里的 `renamed`、`added/planned` 或 `metadata`。
4. 用户确认后,同一命令去掉 `--dry-run`。

绝对不要使用 `~/.openclaw/workspace/scripts/panbox_ingest_with_rename.py`;它是旧方案,会绕过 `--variety`、`library_variety` 和 TMDB Reality 分类逻辑。

## 自动命名会保留媒体标签

panbox 自动落库时,目标文件名会从源文件名中保留高置信度技术标签,例如:

```text
Scary.Movie.6.2026.2160p.iT.WEB-DL.DDP5.1.Atmos.DV.HDR.H.265.mkv
→ 惊声尖笑6 (2026) - 2160p WEB-DL DDP5.1 Atmos DV HDR H.265.mkv
```

会保留的主要是分辨率、来源类型、音频编码/声道/Atmos、DV/HDR/SDR/HLG、视频编码和 bit depth。不要把 dry-run 返回的长目标名手动简化成只有标题和年份;那会丢掉用户关心的媒体信息。也不要自行追加发行组、论坛名、站点名等低置信度信息。

### 电影多画质与分段

- 同一电影可以同时入库多个画质版本,例如 `片名 (2026) - 1080p WEB-DL.mkv` 和 `片名 (2026) - 2160p WEB-DL DV HDR.mkv`。
- 文件多于一个不代表分段。只有源文件明确带 `part1/CD1/disc1/disk1` 等标记才保留对应 `part` 号,不会按文件顺序编造 part1/part2。
- 可识别的 Extended、Directors Cut、Theatrical、IMAX、Unrated 版本信息也会保留。
- `on_movie_exists: skip` 按版本判断:库里已有 1080p 不阻止新增 2160p。`replace` 只替换同版本,不会删除其他画质。
- 分享入库、已存文件夹入库和 dry-run 共用电影版本计划。读取 `planned` 中的 `source/target/action/reason`;`action` 为 `add/replace/skip`。
- `existing_movie_version` 表示同版本已在库里;`already_in_library` 表示源文件已在目标目录;`movie_target_conflict` 表示多个源文件无法区分且生成同一版本名;`movie_version_unresolved` 表示库里已有视频但新文件无可识别的版本信息。后两项应展示源文件和原因,向用户核实版本信息,不能伪造画质标签或 part 号。
- 本地仓库修复不代表远程 OpenClaw/Hermes 的 CLI 已升级。远程仍输出按数量添加 part 时,核对其实际使用的安装路径和提交版本,更新 CLI 和 skill 后重新 dry-run。panbox 是用户自有开源项目,不要称为无法修复的第三方工具,也不要推荐绕过正式命令的脚本。

## 已入库目录补刮削

`scrape-folder` 只处理元数据,不移动视频。适用场景:

- 分享转存/入库中途限流,视频已经在目录里,但 NFO、poster、fanart 没写完。
- 用户手动把文件放进媒体库目录后,希望 panbox 继续生成元数据。
- `ingest-folder` 返回 `added=[]` 或大量 `skipped`,但用户明确要补海报/NFO。

示例:

```bash
panbox scrape-folder "/影视剧/Variety/开始推理吧 (2022)" \
  --cloud 115 \
  --tmdb-id 203003 \
  --season 1 \
  --type tv \
  --dry-run \
  --json
```

确认 JSON 的 `metadata` 后,去掉 `--dry-run` 执行。默认只补缺失文件;如果用户明确要重刷,才加 `--force` 覆盖已存在的 NFO/图片。电影必须加 `--type movie` 或提供足够明确的 hint,否则 `--tmdb-id` 默认按 TV 处理。

## 综艺严格模式

遇到综艺，尤其是分享里混有正片、加更、会员版、花絮、彩蛋、纯享、直播、训练室、发布会等内容时，优先让用户提供或自行识别 TMDB season URL，然后用 TMDB 集数反向匹配文件。

TMDB season URL 形如:

```
https://www.themoviedb.org/tv/98031/season/14
```

从中提取:

- `--tmdb-id 98031`
- `--season 14`
- `--type tv`
- `--variety`

命令示例:

```bash
panbox ingest "https://www.alipan.com/s/QZF6jNbfX55" \
  --tmdb-id 98031 \
  --season 14 \
  --type tv \
  --variety \
  --dry-run \
  --json
```

`--variety` 会先读取 TMDB season 的 episode 列表，再用以下信号匹配网盘文件:

- 标准季集: `S01E01`、`s01.e02`、`E03`
- air date: `20260424`、`2026.04.24`、`26.04.24`
- 期数/集数: `第1期`、`第一期`、`第 2 集`
- 上中下: `第1期上`、`第1期：初舞台（下）`
- 标题关键词: 如 `初舞台`、`撕名牌`、`一公`

如果文件名已经是标准 `SxxEyy`,即使没有日期也应作为强匹配信号;不要因为缺日期就判定综艺严格模式无法匹配。若同一个分享混有多季,每次仍按用户给定的 `--season` 只处理该季,例如 S01 跑一次、S02 再跑一次。

综艺严格模式不要求整季完整。缺 `S02E01` 不能阻止 `S02E02-E20` 入库;只要 dry-run 的 `planned` 里有匹配到的正片,就可以继续入库这些集数,并在报告里说明缺失的集数。绝对不要复制其他集冒充缺集。

如果文件日期与 TMDB air date 只差 1 天，只有在期数/上下也匹配时才接受，用来兼容网盘文件写上传日期或次日日期的情况。

并主动排除常见衍生内容: `加更`、`会员`、`彩蛋`、`精华`、`花絮`、`预告`、`直播`、`发布会`、`跑男来了`、`训练室`、`全纪录`、`纯享`、`超前企划`、`火锅局`、`天真时间`、`姐姐请上车`、`红毯`、`倒计时`、`运动会` 等。

综艺目录:TMDB TV details 里 `type=Reality` 或 genre `Reality/真人秀` 会被视为综艺;显式 `--variety` 也会视为综艺。综艺优先落入云盘配置的 `library_variety`,未配置时落到 `library_tv` 的同级 `Variety` 目录,例如 `/影视剧/TV` → `/影视剧/Variety`。

### 综艺特殊案例

**奔跑吧**: TMDB 的 season 号和官方季名不一致时，以 TMDB season URL 为准。例如 `tv/98031/season/14` 的 season 号是 14，但 TMDB season 名可能是“奔跑吧 第10季”。网盘文件常只有日期和“第几期”，必须用 `--tmdb-id 98031 --season 14 --variety`。

**乘风/浪姐**: 同一季可能既在老条目 `乘风破浪的姐姐` 下作为 S07，也可能有单独条目 `乘风2026` 作为 S01。用户给了 TMDB URL 时必须尊重 URL:

- `https://www.themoviedb.org/tv/104716/season/7` → `--tmdb-id 104716 --season 7`
- 如果用户明确选择单独的 `乘风2026` 条目 → 用该条目的 TMDB ID 和 `--season 1`

## 标准流程

### 0. 用户没有给链接时先搜资源

如果用户只说“更新/收录某剧、电影、综艺”,但没有贴夸克/阿里/115/百度分享链接,不要编造链接,也不要直接说做不了。先搜 PanSou:

```bash
panbox search "<用户说的片名或剧名>" --json
```

需要限定网盘时:

```bash
panbox search "<片名>" --cloud 115 --cloud quark --limit 8 --json
```

如果用户明确是更新某一季,把 season 上下文放进搜索:

```bash
panbox search "哈哈哈哈哈 (2020)" --cloud quark --type tv --season 6 --variety --json
```

把 `candidates` 展示给用户确认,至少展示:

- `index`
- `cloud`
- `note`
- `datetime`
- `source`
- `score/signals`
- `url` 和 `password`
- `suggested_ingest_args` 的关键参数,尤其是 `--season`、`--tmdb-id`、`--variety`

用户选定候选后,优先使用候选里的 `suggested_ingest_args` 进入 dry-run 流程:

```bash
panbox ingest "<候选 url>" --hint "<用户原始片名或剧名>" --type tv --season 6 --variety --yes --dry-run --json
```

若候选有 `password` 但 URL 里没有密码参数,补 `--passcode <password>`。`panbox search --check-links` 是可选项;当前公共站可能不开放检测接口,若 `check_state=unavailable`,只说明检测不可用,不能据此判定资源失效。

### 1. 提取 URL 和 hint

从用户消息里拿这些信息:

- **TMDB season URL**:如果用户同时给了 TMDB 链接,优先提取 `tmdb_id` 和 `season`,并在 dry-run 中加 `--variety`

- **URL**:直接拿原始链接,含密码参数一起传(工具自动提取)
  - 夸克:`https://pan.quark.cn/s/XXXXXX?pwd=yyyy`
  - 阿里:`https://www.alipan.com/s/XXXXXX`
  - 115:`https://115cdn.com/s/XXXXXX?password=yyyy`(注意是 `password=`,不是 `pwd=`)
  - 百度:`https://pan.baidu.com/s/XXXXXX?pwd=yyyy`
- **hint**:用户通常会把准确名称写在链接旁边。例:
  - `https://pan.quark.cn/s/abc 凡人修仙传 第二季 4K` → hint = `"凡人修仙传 第二季 4K"`
  - `https://115cdn.com/s/xyz?password=t58d 蜜语纪.2026` → hint = `"蜜语纪 2026"`
  - `https://www.alipan.com/s/abc 冰湖重生(2026）4K 更新至15集` → hint = `"冰湖重生 (2026)"`

**hint 很关键** — 分享者为避和谐常故意改成无意义名字,文件名不可靠。用户在链接边上写的准确名必须作为权威输入。

hint 里可以保留季度、年份、画质 tag(S01E01、(2026)、4K、WEB-DL),工具会自动清理。
TV 季度 hint 里的年份常是该季年份,不是 TMDB 剧集首播年;不要因为 `TMDB 未找到 ... year=2026 type=tv` 就判定资源错误。优先去掉年份重试,或直接使用正确 `--tmdb-id`。

如果用户没给准确名,不要瞎猜 — 先跑 dry-run 看识别结果,识别不对再回问用户。

### 2. 先 dry-run

第一次**必须**先跑 `--dry-run`,只识别不写入:

```bash
panbox ingest <URL> --hint "<hint>" --yes --dry-run --json
```

如果有 TMDB season URL:

```bash
panbox ingest <URL> --tmdb-id <id> --season <season> --type tv --variety --dry-run --json
```

如果用户要处理已转存目录:

```bash
panbox ingest-folder "<目录路径>" --cloud <quark|ali|115|baidu> --hint "<hint>" --dry-run --json
```

如果视频已经在媒体库/最终目录里,只是要补 NFO、海报、缩略图:

```bash
panbox scrape-folder "<目录路径>" --cloud <quark|ali|115|baidu> --tmdb-id <id> --season <season> --type tv --dry-run --json
```

### 3. 根据结果分支

**`status: ok`**:给用户展示识别结果,问一句确认:
```
识别为:{title} ({year})  [{type}]
目标路径:{path}
要入库吗?
```

如果返回 `planned`,必须展示 source → target 的映射,方便用户确认综艺正片是否选对。

如果返回 `renamed`,必须展示 rename source → target 的映射,让用户确认改名是否符合预期。

如果返回 `metadata`,必须汇总哪些会创建/已存在/失败。`dry-run` 时重点看 `would_create` 和 `would_overwrite`;正式执行后重点看 `created`、`exists`、`error`。

如果返回 `skipped`,必须优先读取 `skipped_details.reason`,绝对不要根据文件名猜原因。常见 reason:
- `existing_episode`: 目标季集已经在库里,这是正常补缺更新。
- `unparsed_episode`: 文件名无法解析集数。
- `missing_season`: 多季资源里无法确定 season。
- `invalid_episode`: 集数字段异常。
- `variety_unmatched`: 综艺严格模式下未匹配到 TMDB 正集。
- `movie_exists`: 电影目录已有视频,按策略跳过。
- `existing_movie_version`: 电影同版本已存在,其他画质可以正常新增。
- `already_in_library`: 电影源文件已在目标目录,无需重复移动。
- `movie_target_conflict`: 多个电影文件生成同一版本名,需确认版本信息。
- `movie_version_unresolved`: 电影缺少版本信息,无法判断是否与已有版本重复。

如果没有 `skipped_details`,只能说“工具未返回跳过原因”,不能自行推断“命名不规范”或“资源有问题”。

**`status: need_confirm`**:把 `candidates` 展示成编号列表,让用户选哪个。选好后把该候选的 `title ({year})` 作为新 hint 重跑(可加 `--yes` 跳过二次候选)。

**`status: error`**:展示 `message`,常见原因:
- 分享里没视频 → 链接失效或是压缩包
- TMDB 未找到 → hint 不准,请用户补英文名或年份
- 链接不合法 → 检查 URL 格式

### 4. 真的执行

用户确认后,**同一条命令去掉 `--dry-run`** 再跑一次:

```bash
panbox ingest <URL> --hint "<同样的 hint>" --yes --json
```

综艺严格模式同理保留 `--tmdb-id/--season/--type tv/--variety`,只去掉 `--dry-run`。

`ingest-folder` 和 `scrape-folder` 同理,用户确认后只去掉 `--dry-run`;不要在不同命令之间来回切换。

### 5. 报告结果

从返回的 JSON 里总结给用户:

```
✅ 已入库:{title} ({year})
目标:{path}
新增 {len(added)} 集/个文件
跳过 {len(skipped)} 项(库里已有)
元数据 created/exists/error 数量
```

如果 `added` 是空但 `metadata` 有 `created` 或 `would_create`,说明本轮是在补刮削,不要误报“什么都没做”。如果 `added` 是空且 `status=skipped`、`metadata` 也为空 → 说明库里已经有完整版且没有触发补元数据,如实告知。
如果跳过项的 `reason=existing_episode`,要说“库里已有对应集数”,不要说“命名不规范”。
电影 `planned.action=replace` 也会计入 `added`,报告时应区分“新增版本”和“替换版本”。`metadata.status=error` 必须报告为元数据失败,不能称为全部刮削成功。转存结果提示视频数量不完整时,按 `message/path` 等待并使用 `ingest-folder` 继续,不要从部分已到达文件推断整批成功。

## 各云盘注意事项

| 云盘 | URL 格式 | 密码参数 | 凭据 |
|---|---|---|---|
| 夸克 | `pan.quark.cn/s/XXX` | `?pwd=XXXX` | cookie |
| 阿里云盘 | `alipan.com/s/XXX` 或 `aliyundrive.com/s/XXX` | 无密码 | refresh_token |
| 115 | `115.com/s/XXX` 或 `115cdn.com/s/XXX` | `?password=XXXX` | cookie(UID/CID/SEID) |
| 百度网盘 | `pan.baidu.com/s/XXX` | `?pwd=XXXX` | cookie(BDUSS/BAIDUID/STOKEN) |

**115 特殊行为**:
- 同一分享链接转存两次会报"文件已接收"(幂等,不报错继续)
- `save_share` 不返回新 fid,工具会先用快照差定位新文件;如果 115 表示已接收且快照差为空,新版 panbox 会复用 staging 中同名的既有顶层条目
- 文件名常为裸集数(`01 4K.mp4`),工具会用父目录名推断 season

## 断链恢复

- dry-run 成功但用户犹豫很久再确认 → 真跑如报错再 dry-run 验证
- 不要同一链接连续 dry-run 多次 — 浪费 API 配额

## 绝对不要做的事

- **不要自己解析链接内容** — 这是 `panbox ingest` 的职责
- **不要跳过 `--dry-run`** 去执行头一次调用,除非用户明确说"直接入库"
- **不要绕开 hint** — 用户给了就一定要传进去
- **不要把 cookie、TMDB key 暴露在输出里**(它们在 `~/.config/panbox/config.yaml`,`chmod 600`)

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
