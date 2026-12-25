# 可选 MoviePilot 115 联动

以下适用于 `panbox mp --help` 提供对应命令、且已配置 MoviePilot 联动的版本。独立安装继续使用各云盘自己的目录。以 Net115Helper 实际声明的能力为准。凭据通过环境变量或私有文件读取，不能放进 skill 或命令行 URL。

```yaml
moviepilot:
  enabled: true
  base_url: http://YOUR_MOVIEPILOT:3001
  api_key_env: MOVIEPILOT_API_KEY
  api_key_file: ""  # 可选私有文件；有环境变量时优先用环境变量
  route_clouds: ["115"]
  copy_to_115: true  # 默认关闭，首次提交兼容原接口
  timeout: 45
```

## 115 验收与恢复

启用 MP、`copy_to_115` 和 `route_clouds` 中的 115 并配置 115 客户端后，分享和已有目录入库都先解析 `library_resolve`。目标取 MP 本体 u115 的正式作品目录，已有季目录按季号复用。跨季合集逐季核对路由，作品目录不一致时停止。读取失败、季目录重名、版本冲突时停止，不回退旧目录。独立安装沿用原源盘设置。

1. 预演核对 `final_115.destination`、`files` 和 `planned`。实盘匹配依赖作品路由、季集或电影版本、稳定对象、非零大小与双方可用的 SHA1。仅同名、同集、部分重叠或同作品其他版本不能认领。
2. `skip` 看具体原因。`reuse_source` 复用本次输入能够证明的正式库源文件，`add` 只处理剩余视频。`wait` 查原任务，`defer` 先解决空间问题，`review` 核对冲突。夸克按剩余转存量检查容量，保留源库全部文件。115 直接入库不再跨盘提交。
3. 首次沿用 `copy_submit`。只交本批已核实的源库正片及关联 NFO、图片、字幕。禁止猜测历史复制清单。保留源盘正片、元数据和文件夹，不按完结状态或 Helper 接单结果删除。未完结时后续可复用源库。
4. 读 `source_status`、`added`、`reused_files` 和 `copy_115`。逐份检查 `jobs` 和 `final_115.previous_jobs`。排队、提交中、已提交均待核实。回执未知时留存原记录。即使 Helper 返回 verified，也以正式目录读回为准。
5. `final_115.status=preview` 仅为计划。执行后 `verified` 表示本次清单实盘已核实，`partial` 表示仅部分视频或附件确认，`pending` 表示待验，`review` 或 `unverified` 需要核对。查看 `verified/total`、`files`、`missing_metadata`、`metadata_conflicts`、`metadata_error`、`space_shortage`。元数据策略开启时还检查作品 NFO、海报和已到集的 NFO。缺少元数据单独报告。播放、索引和订阅另行核验。

### 只读查询和受控补交

- 用 `panbox mp copy JOB_ID` 查询每份回执。只有 `library_state.data.copy_status_readonly` 明确为布尔真才调用 `copy_status(retry=false)`。旧端可按本机有依据的原清单只读验盘，能力缺失不主动唤醒复制。
- 本机清单位于 `$XDG_STATE_HOME/panbox/copy`，默认 `~/.local/state/panbox/copy`。`panbox mp copy --resume FILE.json` 接收原 `copy_115.resume` 请求对象，不能传整份本机日志。仅确认启用了 115 优先验收才可把此入口当只读查询。旧模式可能重新提交。旧记录缺证据时保留待核状态。
- 只有明确授权补交、原批次唯一、源文件和关联附件身份未变、正式路径不变、存在实际缺项且当前明确失败时才可用 `panbox mp copy JOB_ID --retry`。还要求 `copy_retry_missing` 和上述只读能力均为真。已在途、回执未知、被拒绝、证据不足或同轮重复请求均停止。服务端再次核对 CD2 在途任务和缺项，退避期内不重试，`checking` 仅表示开始检查。
- 预演不提交，非零退出仍须读 JSON。单独恢复夸克或百度暂存按 [夸克和百度暂存回执](cli.md#夸克和百度暂存回执) 操作，不用全量巡检替代核验。

### 回执与实盘不一致

从原回执字段区分转存批次 `cleanup.batch`、Helper 复制单 `copy_115.job_id` 或 `jobs[].job_id`、CD2 文件任务和订阅 `handoff_id`。本机 `groups[JOB_ID]` 必须唯一匹配作品、源路径与目标，不能用调度编号或目录名代替。

编号无法定位、列表权限不足或接口超时均不表示队列为空。此时只读核对，不补交。只读任务中若 `mp copy JOB_ID` 没有给出实盘结果，直接走下方独立验盘，不改用 `--resume` 或 `--retry`。

| 证据 | 处理 |
|---|---|
| `formal_library_unreadable` | 通过已授权只读入口刷新源、目标父目录后逐层读回。核对挂载路径与网盘原生路径的映射，不能直接把挂载前缀写进正式库路径。 |
| `missing_verification_manifest` | 服务端缺少验盘清单。按 `groups[JOB_ID]` 找唯一原记录，比较原请求 `payload.files`、本地 `final_115` 和服务端实际阶段。仅凭此报错不能推断复制失败或未发生。 |
| `planning_only=true`，服务端 `expected` 为空 | 如能读取，还要核对已提交数量、复制意向、CD2 当前任务与目标实盘。只有各项一致才能认定停在计划阶段。空字段不能当作 0。此状态不满足 `--retry`。 |
| 已接单、在途、暂停或写入结果未知 | 查同一批的源路径、目标、状态、文件计数和错误，暂停任务也可能恢复。核对上传完成数和实盘，不能只看队列状态。未排除重复前不另交。 |
| 旧单异常但文件已到账 | 用原始证据独立验盘。旧单状态与新复制结果并列报告，不回填旧单，不再复制已验文件。 |

确需等待，沿服务端退避和实际传输进度在原任务跟踪。宿主支持调度时绑定原任务做一次延迟复查，带上批号、作品身份、目标和未完成步骤。复查时只读对账，有实际进展才继续跟踪。验收通过就转下一步，缺清单且没有在途、明确失败、发生冲突或持续无进展时停止循环，报告具体阻塞。

### 已授权的独立缺项补交

只在用户明确授权重新建立清单、旧单无法安全恢复且无重复在途风险时执行。只读任务到核对结果为止。不要修改旧记录、更改身份来制造新编号，或拆单绕过去重。

1. 从原批证明的源盘正式目录重读文件。用源对象 ID、路径、非零大小和可用指纹核对正片及其关联附件。逐一列明分集 NFO、缩略图、字幕和剧根 NFO、海报、背景。不得把目录里的其他内容一并复制。
2. 重新确认本体正式路由、现有季目录、同剧其他落点和版本。自动解析失败时，需有可独立验证的当前本体路由、原单落点和唯一身份；无法核实时停止。预演列出源、目标、已存在、缺项和冲突。已有且相符则复用，冲突或无法读取则停止。
3. 用已授权的正式接口核对当前复制任务及未决写入。仅在没有相交任务时，通过受支持的缺项入口补交。若使用 CloudDrive2，按目标父目录分组，季内文件和剧根附件各归其位。提交前再查源、目标和在途，以 `Skip` 策略复制，每项最多提交一次。保留源盘和原单，记录本次范围、时间、回执与可追踪编号。写入不明只对账，不换入口再试。
4. 逐项读回 115 正式目录。原始清单、补交任务、实盘分别核对；只验正片未验附件仍要报告缺口。普通补交不需要用户重发分享。

### 独立验盘工具

若 `mp copy` 无法返回有效验盘结果，单季 TV 可用随附的[只读脚本](../scripts/inspect_115.py)。使用安装了该 Panbox 的 Python，从 skill 目录运行。目标传已独立核实的 115 原生作品目录，不含季目录。示例参数均为占位：

```bash
python3 scripts/inspect_115.py "$JOB_ID" --tmdb-id "$TMDB_ID" --season 1 --destination "$SHOW_PATH"
```

脚本依赖带 `panbox.final115` 与 `panbox.outbox` 的版本。它验证本地唯一记录、桥接地址、请求、作品和目标，在原范围调用 `final115.inspect`，不请求复制、订阅或清理。只验记录中的范围，不证明路由仍有效或没有在途。仅 `complete=true` 且人工核对范围一致时确认该批实盘通过。缺模块、证据不全、非单季或无法读盘时保留待核状态，另用现有只读入口对账。

## 入库后的追更决定

有关联的单季 TV/综艺验收后，若生成了 `handoff`，核对以下字段：

- `handoff_id`：本作品、季和目标的持久接管编号；TG 的确认必须绑定这个编号。
- `status=awaiting_confirmation`：尚未订阅，可问一次追更选择。`airing_status=unknown` 表示排播状态未知；不能称为已完结。
- `status=subscribed`：已有订阅，直接复用，不再问。
- `status=inactive`：原订阅已取消或归档；先重新准备接管，核对是否完结，不自动重订。
- `status=declined`：此前已拒绝，同一作品、季和目标不反复询问。
- `status=complete`：已确认系列完结，目标季集数也齐全，不打扰。
- `existing_episodes/progress_verified`：来自 115 正式库；源盘已有集数不混入这里。
- `status=unavailable`：入库结果仍有效，`resume` 是可重试的身份与源路径数据。

如果入库时复制仍为 `pending`，验收后可能没有 `handoff`。先按类型、TMDB ID、季和目标目录查 Net115Helper `status` 与本体路由。同一目录已有则复用。同季异目录或订阅状态不可读时不写入、不触发巡检，报告待核原因。若无现成接管记录且接口支持，按已验收的原始入库结果准备 `handoff_prepare`，也可用下方 `mp handoff --resume` 传入等价的 JSON 对象。只传 `tmdb_id`、`media_type`（tv）、`season`、`profile`（standard 或 variety）、`source_cloud` 和 `source_path`。跨盘用原始入库返回的源路径，115 直入用正式作品目录。不要编造编号或回执。核对返回的 `show_path`、身份及实盘进度后再决定。

“到账后订阅并首检”是有条件的授权。仅当正片及附件全齐、身份与目标唯一、已确认没有同季订阅且接管状态为 `awaiting_confirmation` 时，才新增并执行已授权的首检。

提交订阅并回读：

```bash
panbox mp handoff HANDOFF_ID --decision subscribe
panbox mp handoff HANDOFF_ID
```

用户拒绝时：

```bash
panbox mp handoff HANDOFF_ID --decision decline
```

用户已经明确“入库并订阅”，取得本次 `handoff_id` 后直接提交，不重复确认。单独的“是”必须能对应当前会话中明确的作品/季；有多个待确认任务时先消除指代歧义。

写入超时先按同一编号和目标查询订阅。结果不明时只对账。只有确认未写入、没有在途请求且接口明确支持幂等重试，才按原编号续办。插件忙时保留编号，不重做 Panbox 入库。若准备接管时 MP 离线，把回执的 `handoff.resume` 对象保存为 JSON，再运行：

```bash
panbox mp handoff --resume /path/to/resume.json
```

- `media_not_identified` 表示 MP 未识别媒体。核对剧名与季名、类型、ID、年份和 MP 的识别结果。本机 TMDB 成功不保证 MP 成功。不要因此改投电影、换 ID 或重做入库。明确未写入、确认无同季订阅且有适用的兼容入口时才考虑 `add_sub`。两个入口都依赖同一识别服务且仍失败时，回读状态并报告“入库通过、订阅未建立”，保留后续仅需续办的步骤。
- `check_all` 会触发全部订阅巡检。仅在用户明确要求时执行；“新增后首检”仅限本次确认新增，立即手动触发一次，随后回读 `status`。已有订阅、写入不明或添加失败时不触发。区分兼容入口自动首检、手动请求已接收、巡检完成和实际新增剧集。超时先查状态，不重复触发。

## 综艺与目录

Reality / Talk Show 元数据或显式 `--variety` 会启用正片匹配，仍是 TMDB TV 身份。日期、期数、上下集冲突或同分歧义时跳过；加更、花絮、会员等不能随便改成正片。目标季必须明确。

插件的 `ingest_profile=variety` 贯穿直接 115 分享、备用云盘复制前和待整理文件匹配。CD2 从 Panbox 已整理源目录接收标准季集文件，再按本体类别路由；文件名的 Variety 不能代替正片校验。

本体分类策略通过当前 API 管理，旧 `category.yaml` 不再是活动规则。复制规则使用 `destination_policy=native` 时逐作品选根目录；默认 `fixed` 保留用户自定义目标。目标变化会废弃旧目标集数/季目录缓存并验盘，源目录和通知记录保留。

既有第三套目录迁入本体正式库是独立生产迁移流程，按文件清单执行；不能把一次分享入库扩大成整库移动。
