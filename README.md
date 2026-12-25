# panbox

一句话把网盘分享链接变成 Plex / Emby 规范媒体库。

```
panbox ingest https://pan.quark.cn/s/xxx?pwd=yyyy --hint "凡人修仙传 第二季"
```

**支持云盘**：夸克 · 阿里云盘 · 115网盘 · 百度网盘

**自动完成**：
1. 把分享内容转存到你的网盘暂存目录
2. TMDB 识别标题 / 年份 / 剧集
3. 按 `Title (Year)/Season XX/Title - S01E01.ext` 布局重命名并移入媒体库
4. 写入 `tvshow.nfo` / `movie.nfo`、`poster.jpg`、`fanart.jpg`、每集 `episodedetails` NFO 和缩略图

已有剧集只补缺集，不重复入库。

---

## 架构说明

panbox 由两部分组成，缺一不可：

```
用户 → Agent (Claude Code / OpenClaw / Hermes / ...) 
           ↓  读取 skills/panbox/SKILL.md（告诉 Agent 怎么调用）
       panbox CLI（本地安装，真正发起 API 请求、操作云盘）
           ↓
       ~/.config/panbox/config.yaml（本地凭据，永不上传）
```

**Skill 目录**包含入口、按需查阅的参考文档和可选的只读验盘工具。
**panbox CLI 是实际执行者**，负责所有网络请求和文件操作。

> 因此，仅复制 Skill 文件是不够的——本机必须安装 panbox CLI 并填好配置，Skill 才能工作。

---

## 安装

### 一键安装（推荐）

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/txyelva/panbox/main/install.sh)
```

脚本会自动完成：下载代码 → 创建虚拟环境 → 安装依赖 → 生成配置模板 → 检测并安装 Agent Skill（Claude Code / OpenClaw / Hermes）。

### 手动安装

```bash
git clone https://github.com/txyelva/panbox.git
cd panbox
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
panbox config init
```

> Python ≥ 3.9 required

---

## 配置

### 初始化配置文件

```bash
panbox config init
```

生成 `~/.config/panbox/config.yaml`，按下面说明填入凭据。

### TMDB

在 [themoviedb.org/settings/api](https://www.themoviedb.org/settings/api) 申请免费 API Key（v3 auth）。

```yaml
tmdb:
  api_key: "YOUR_TMDB_API_KEY"
  language: zh-CN
```

### 夸克网盘

1. 浏览器登录 [pan.quark.cn](https://pan.quark.cn)
2. F12 → Network → 任意请求 → Request Headers → 复制 `Cookie` 值

```yaml
clouds:
  quark:
    cookie: "QUARK_COOKIE_STRING"
    staging_movies: /影视剧/待刮削/待刮削电影
    staging_tv:     /影视剧/待刮削/待刮削电视剧
    library_movies: /影视剧/Movies
    library_tv:     /影视剧/TV
    library_variety: /影视剧/Variety
```

### 阿里云盘

1. 浏览器登录 [alipan.com](https://www.alipan.com)
2. F12 → Application → Local Storage → `token` → 复制 `refresh_token` 字段值

```yaml
  ali:
    refresh_token: "YOUR_REFRESH_TOKEN"
    staging_movies: /待刮削/电影
    staging_tv:     /待刮削/剧集
    library_movies: /影视剧/Movies
    library_tv:     /影视剧/TV
    library_variety: /影视剧/Variety
```

### 115网盘

1. 浏览器登录 [115.com](https://115.com)
2. F12 → Application → Cookies → 复制 `UID`、`CID`、`SEID` 拼成字符串

```yaml
  "115":            # 注意引号，YAML 中纯数字 key 需加引号
    cookie: "UID=xxx; CID=xxx; SEID=xxx"
    staging_movies: /待刮削/电影
    staging_tv:     /待刮削/剧集
    library_movies: /影视剧/Movies
    library_tv:     /影视剧/TV
    library_variety: /影视剧/Variety
```

### 百度网盘

1. 浏览器登录 [pan.baidu.com](https://pan.baidu.com)
2. F12 → Application → Cookies → 复制完整 Cookie 字符串（至少包含 `BDUSS`、`BAIDUID`、`STOKEN`）

```yaml
  baidu:
    cookie: "BDUSS=xxx; BAIDUID=xxx; STOKEN=xxx"
    staging_movies: /待刮削/电影
    staging_tv:     /待刮削/剧集
    library_movies: /影视剧/Movies
    library_tv:     /影视剧/TV
    library_variety: /影视剧/Variety
```

### 策略

```yaml
policy:
  on_movie_exists: skip         # skip | replace, 按电影版本判断,允许新增不同画质
  on_tv_incomplete: diff_only   # 只补缺集
  ask_when_ambiguous: true      # TMDB 多结果时暂停确认
  write_metadata: true          # 写 NFO + 封面 + 每集缩略图
```

### PanSou 资源搜索

用户没有直接提供网盘链接、只说“更新某剧”或“收录某电影”时,panbox 可以先用 PanSou 搜资源,再让用户选择候选链接。默认使用官方公共 API；本地部署时把 `base_url` 改成自己的地址即可。

```yaml
pansou:
  base_url: https://so.252035.xyz
  fallback_url: ""
  use_public_fallback: false
  # 用户没显式 --cloud 时,只会在这里的顺序中筛出“已配置凭据”的网盘
  cloud_types: ["115", "aliyun", "quark", "baidu"]
  max_results: 8
  timeout: 30
```

---

## 电影多版本

同一电影的不同画质保存在同一电影目录,例如:

```text
蜘蛛侠：崭新之日 (2026)/
  蜘蛛侠：崭新之日 (2026) - 2160p WEB-DL DDP5.1 Atmos DV HDR H.265.mkv
  蜘蛛侠：崭新之日 (2026) - 1080p WEB-DL DDP5.1 H.264.mkv
```

仅源文件明确带 `part1/CD1/disc1/disk1` 等分段标记时保留对应 part 号。可识别的剪辑版、IMAX 等标签也会保留。`on_movie_exists: skip` 只跳过已有版本,允许补充其他画质;`replace` 只替换匹配版本。

电影 dry-run 和执行结果的 `planned` 会返回源文件、目标文件、`action=add/replace/skip` 和跳过原因。多个文件生成同一版本名时返回 `movie_target_conflict`,不会用虚假的 part 号区分。库里已有视频而新文件无版本信息时返回 `movie_version_unresolved`,需先核实版本。

## 使用

### 搜资源

```bash
# 用户没给分享链接时,先搜候选资源
panbox search "爱情没有神话" --json

# 限定网盘和数量
panbox search "黑袍纠察队 第五季" \
  --cloud 115 \
  --cloud quark \
  --type tv \
  --season 5 \
  --limit 8 \
  --json

# 综艺更新:把 season/variety 上下文带进搜索,候选会返回 suggested_ingest_args
panbox search "哈哈哈哈哈 (2020)" \
  --cloud quark \
  --type tv \
  --season 6 \
  --variety \
  --json

# 调试项:尝试检测链接是否有效。公共 API 可能不开放检测接口,此时会标记 unavailable,不影响搜索候选。
panbox search "爱情没有神话" --cloud quark --check-links --json
```

`panbox search` 只负责找资源,不会转存、不会入库。返回 JSON 的 `candidates` 每项包含 `index/cloud/panbox_cloud/url/password/note/datetime/source/score/signals/suggested_ingest_args`。Agent 应把候选展示给用户确认;用户选定后,优先按 `suggested_ingest_args` 继续 dry-run。

默认不指定 `--cloud` 时,搜索范围会自动限制为本机配置里已填凭据的网盘,顺序取自 `pansou.cloud_types`。如果用户明确指定 `--cloud baidu` 或 `--cloud aliyun`,则尊重用户选择,即使该网盘暂未配置凭据。

### 入库

```bash
# 基本用法（会先识别，再询问确认）
panbox ingest https://pan.quark.cn/s/xxx?pwd=yyyy --hint "凡人修仙传 第二季"

# 只识别不写入（dry-run）
panbox ingest https://pan.quark.cn/s/xxx --hint "某某剧" --dry-run

# 自动选 TMDB 热度第一（跳过确认）
panbox ingest https://pan.quark.cn/s/xxx --hint "某某剧" --yes

# 指定类型
panbox ingest https://115cdn.com/s/xxx?password=yyyy --hint "某某电影" --type movie

# 综艺严格模式:按 TMDB season 集数反向匹配网盘正片,排除加更/花絮/会员版等
panbox ingest https://www.alipan.com/s/xxx \
  --tmdb-id 98031 \
  --season 14 \
  --type tv \
  --variety \
  --dry-run

# 转存后先按重命名计划改名,再刮削入库
panbox ingest https://pan.quark.cn/s/xxx \
  --tmdb-id 12345 \
  --season 1 \
  --type tv \
  --rename-plan rename-plan.json \
  --dry-run \
  --json

# 刮削已经转存到自己网盘里的某个文件夹
panbox ingest-folder "/待刮削/剧集/某节目" \
  --cloud quark \
  --tmdb-id 12345 \
  --season 1 \
  --type tv \
  --rename-plan rename-plan.json \
  --dry-run \
  --json

# 已经入库/手动放好的目录只补 NFO、海报、fanart、每集 NFO/thumb,不移动视频
panbox scrape-folder "/影视剧/Variety/开始推理吧 (2022)" \
  --cloud 115 \
  --tmdb-id 203003 \
  --season 1 \
  --type tv \
  --dry-run \
  --json
```

**URL 格式与密码参数**：

| 云盘 | URL | 密码参数 |
|------|-----|---------|
| 夸克 | `pan.quark.cn/s/XXX` | `?pwd=XXXX` |
| 阿里云盘 | `alipan.com/s/XXX` 或 `aliyundrive.com/s/XXX` | 无密码 |
| 115 | `115.com/s/XXX` 或 `115cdn.com/s/XXX` | `?password=XXXX` |
| 百度网盘 | `pan.baidu.com/s/XXX` | `?pwd=XXXX` |

### 批量重命名计划

遇到文件名只有日期、日期缺年份、期名不规范等情况，可以先让 agent 根据用户要求生成 JSON 重命名计划。`--rename-plan` 会在正式刮削前把文件改成 panbox 能识别的标准名；`--dry-run` 时只模拟改名并在 JSON 的 `renamed` 字段里展示。

TV 季度标题中的年份通常是该季年份,不是 TMDB 剧集首播年;例如 `黑袍纠察队 第五季(2026)` 应识别到首播年为 2019 的 TV 条目,不应用 2026 限制 TV 搜索。

### 媒体标签保留

自动落库命名会从源文件名里保留高置信度媒体标签,避免把画质、动态范围、音频和编码信息全丢掉。例如:

```text
Scary.Movie.6.2026.2160p.iT.WEB-DL.DDP5.1.Atmos.DV.HDR.H.265.mkv
→ 惊声尖笑6 (2026) - 2160p WEB-DL DDP5.1 Atmos DV HDR H.265.mkv
```

目前保留的主要是:分辨率/4K, WEB-DL/WEBRip/BluRay/REMUX 等来源, DDP/TrueHD/DTS/AAC/FLAC/Atmos 等音频, DV/HDR/HDR10+/SDR/HLG, H.265/H.264/AV1, 以及 10bit/12bit。发行组、无关站点名和片名残片不会保留。

支持两种格式:

```json
{
  "0505.mp4": "Show - S01E03.mp4",
  "第3期下.mp4": "Show - S01E04.mp4"
}
```

或:

```json
[
  {"source": "0505.mp4", "target": "Show - S01E03.mp4"},
  {"source": "第3期下.mp4", "target": "Show - S01E04.mp4"}
]
```

如果同一文件夹里有重名文件,计划项可以用 `fid` 精确指定。`target` 只能是文件名,不能带路径。

### 可恢复工作流

panbox 不再只支持“从分享链接一路成功到底”的单一路径。遇到限流、转存已完成、用户手动移动、或已入库但缺元数据时,按当前状态接着做:

| 当前状态 | 用法 |
|---|---|
| 用户只说要更新/收录,没有给链接 | `panbox search "<片名或剧名>" --json` |
| 还在分享链接里,未转存 | `panbox ingest <URL> ...` |
| 已转存到待刮削/临时目录,还没归库 | `panbox ingest-folder "<目录>" --cloud <云盘> ...` |
| 文件名太乱,需要先改名再处理 | 给 `ingest` / `ingest-folder` / `scrape-folder` 加 `--rename-plan rename-plan.json` |
| 已经在媒体库或用户手动放好,只缺 NFO/海报/缩略图 | `panbox scrape-folder "<目录>" --cloud <云盘> ...` |
| 只想验证 TMDB 识别 | `panbox identify --name/--file ...` |

`scrape-folder` 是元数据补救命令:它会原地扫描目录中的视频,写 `tvshow.nfo` 或电影 NFO、`poster.jpg`、`fanart.jpg`,并给 TV 每集写同名 `.nfo` 和 `-thumb.jpg`。默认只补缺失文件;加 `--force` 才会覆盖已经存在的 NFO/图片。

JSON 结果里的 `skipped` 会保留文件名列表,同时 `skipped_details` 会给出结构化跳过原因。Agent 集成应以 `skipped_details.reason` 为准,例如 `existing_episode` 表示库里已有对应集数,`unparsed_episode` 才表示无法解析集数。

### 综艺严格模式

综艺分享经常混入正片、加更、会员版、花絮、彩蛋、纯享、直播、训练室、发布会等内容。`--variety` 会先读取指定 TMDB season 的 episode 列表，再按 `S01E01`、日期、期数/集数、上中下、标题关键词反向匹配网盘文件，只入库匹配到 TMDB 正集的文件。若文件日期与 TMDB 播出日期只差 1 天，则必须同时匹配期数/上下，避免上传日期偏移漏集。

`--variety` 不要求整季完整。缺少 `E01` 不会阻止后续正片入库;dry-run 的 `planned` 有哪些匹配就入库哪些,缺失集数只在结果里报告。

综艺会落入独立库目录:优先使用云盘配置里的 `library_variety`,未配置时使用 `library_tv` 的同级 `Variety` 目录,例如 `/影视剧/TV` → `/影视剧/Variety`。TMDB 返回 `type=Reality` 或 genre `Reality/真人秀` 时,即使没有显式 `--variety`,也会使用综艺目录;显式 `--variety` 仍用于严格筛正片。

典型场景:

- `奔跑吧`: TMDB season 号可能是 `S14`, season 名却叫“第10季”,网盘文件常写日期和“第几期”。请使用 `--tmdb-id 98031 --season 14 --type tv --variety`。
- `乘风/浪姐`: 可能既在 `乘风破浪的姐姐` 下作为 S07，也可能有单独 `乘风2026` 条目作为 S01。以用户提供的 TMDB URL 为准,分别传对应的 `--tmdb-id` 和 `--season`。

### 其他命令

```bash
# 检查配置和各云盘连通性
panbox doctor

# 只查 TMDB 不入库（验证 hint 是否识别正确）
panbox identify --name "凡人修仙传 第二季"
panbox identify --file "FanRen.XiuXian.Zhuan.S02E01.mkv"

# 打印配置文件路径
panbox config path
```

---

## Agent 集成

一键安装脚本会自动检测并安装 Skill。手动安装请参考下表：

| Agent | Skill 目录 |
|-------|-----------|
| [Claude Code](https://claude.ai/code) | `~/.claude/skills/panbox/` |
| [OpenClaw](https://openclaw.ai) | `~/.openclaw/skills/panbox/` |
| Hermes | `~/.hermes/skills/panbox/` |

```bash
# 示例（Claude Code）
mkdir -p ~/.claude/skills/panbox
cp -R skills/panbox/. ~/.claude/skills/panbox/
```

安装后，在任意支持的 Agent 里直接丢链接即可：

```
https://pan.quark.cn/s/abc 凡人修仙传 第二季 4K
```

Agent 会自动走 dry-run → 展示识别结果 → 确认后入库的完整流程。

请复制完整的 [Panbox skill](skills/panbox/SKILL.md) 目录。以实际安装的 `panbox --help` 为准，基础入库不依赖 MoviePilot。独立验盘脚本需要提供 `panbox.final115` 和 `panbox.outbox` 的扩展版，安装 skill 不会为 CLI 添加这些模块。

---

## 目录布局

panbox 生成的目录结构与 Plex / Emby / Jellyfin 兼容：

```
媒体库/TV/
└── 凡人修仙传 (2023)/
    ├── tvshow.nfo
    ├── poster.jpg
    ├── fanart.jpg
    └── Season 01/
        ├── 凡人修仙传 - S01E01.mkv
        ├── 凡人修仙传 - S01E01.nfo
        ├── 凡人修仙传 - S01E01-thumb.jpg
        └── ...

媒体库/Variety/
└── 奔跑吧 (2014)/
    └── Season 14/
        ├── 奔跑吧 - S14E01.mp4
        └── 奔跑吧 - S14E02.mp4

媒体库/Movies/
└── 流浪地球 (2019)/
    ├── 流浪地球 (2019).mkv
    ├── 流浪地球 (2019).nfo
    ├── poster.jpg
    └── fanart.jpg
```

TMDB TV 条目的 `type=Reality` 或 genre `Reality/真人秀` 会被视为综艺；显式使用 `--variety` 时也会进入综艺库。若未配置 `library_variety`，默认落到 `library_tv` 的同级 `Variety` 目录。

---

## 扩展新云盘

1. 在 `panbox/clouds/` 新建模块，实现 `Cloud` Protocol（参考 `clouds/base.py`）
2. 在 `panbox/clouds/__init__.py` 的 `REGISTRY` 注册 URL 正则和工厂函数
3. 在 `panbox/config.py` 新增对应 Config dataclass
4. 在 `panbox/cli.py` 的 `EXAMPLE_CONFIG` 和凭据校验里补充

---

## License

MIT
