# 重命名、多版本与补元数据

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

1. 列出源文件与目标名；明确的标准化改名在入库授权内，涉及改集号、改季数、改变内容身份时才请求确认。
2. 写 `rename-plan.json`。
3. 先 dry-run,检查 JSON 里的 `renamed`、`added/planned` 或 `metadata`。
4. 计划与用户已授权的意图一致时，同一命令去掉 `--dry-run` 执行。

使用正式 CLI，避免旧包装脚本绕过综艺分类和目标目录判断。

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
- 本地仓库修复不代表远程 OpenClaw/Hermes 的 CLI 已升级。远程仍输出按数量添加 part 时,核对其实际使用的安装路径和提交版本,更新 CLI 和 skill 后重新 dry-run。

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

核对 JSON 的 `metadata` 与用户要求后，去掉 `--dry-run` 执行。默认只补缺失文件;如果用户明确要重刷,才加 `--force` 覆盖已存在的 NFO/图片。电影必须加 `--type movie` 或提供足够明确的 hint,否则 `--tmdb-id` 默认按 TV 处理。


## 已入库重试与同名文件

不要对正式库重复运行 `ingest-folder` 来触发复制。旧版可能按 rejected 策略移动重复文件。重复接收若不能确认新文件来源则停止，不能认领同名旧暂存。115 优先模式不自动替换或移走冲突版本。季号冲突需要明确逐文件映射，不自动重写暂存目录季名。

## 剧集洗版

用户指定新版分享链接或已转存目录，并说明要替换的剧和集数时，使用 `panbox wash`。用 `--tmdb-id` 锁定作品。默认只读预演，`--apply` 执行相同选择。三个常用范围如下。

```bash
# 只洗第一季第 2、5、6、7、8 集
panbox wash "/新版/剧名" --cloud quark --tmdb-id 12345 --season 1 --episodes 2,5-8

# 用分享洗整季
panbox wash "SHARE_URL" --tmdb-id 12345 --season 1 --all

# 完结后跨季洗全剧
panbox wash "/新版/剧名" --cloud baidu --tmdb-id 12345 --all
```

默认同时替换源盘媒体库和 115 正式库。源盘为 115 时只处理一次。用户明确只洗 115 时加 `--target 115`。核对计划里的新版、旧版、季集和目标位置后，执行时加 `--apply`。整季、整剧按 TMDB 正片逐集核对，跳过第 0 季和花絮。所选集数在新版或正式库缺失、同集多版本、合并文件新旧覆盖不同，都会在切换前停止。新版由用户指定，片内水印需看样片确认。

新版先暂存并验盘，整批到齐后逐文件切换。沿用旧视频的主文件名和新版实际扩展名，保留字幕、NFO 和图片。旧视频留在相应云盘的 `staging_tv/_panbox-wash/任务编号/previous/` 下，各文件的 `backup_dir` 在 JSON 回执里。备份保留到用户另行清理。CD2 客户端和网盘挂载使用 Panbox 配置 `wash.cd2_command` 和 `wash.mounts`，客户端从自己的配置读取凭据。

`verified` 表示正式目录、文件 ID、大小及双方提供的 SHA1 已核对。批量切换中断时，先查看各行状态。使用 `panbox wash-resume 任务编号` 从原任务继续。默认最多等待 900 秒验暂存，`--wait 0` 可立即取回当前进度。返回 `staging` 时继续查同一任务。确认上一笔复制已经失败后，可用 `wash-resume 任务编号 --retry-copy` 重提空暂存目录，受保护分享可同时加 `--passcode`。
