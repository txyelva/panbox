# 可选的 MoviePilot 订阅接管

接管把已核实的单季 TV 或综艺入库结果交给 Net115Helper。单独订阅不要求安装 Panbox。仓库公开版（基线 `85b0503`）没有 `mp` 命令，本页的命令和配置仅适用于已实现联动的版本。

## 使用前核对

1. 从 `panbox --help` 确认存在 `mp`，再从 `panbox mp handoff --help` 核对编号、`--decision` 和 `--resume`。缺少某项就不要运行依赖它的操作。
2. 通过已授权的适配器查询 Net115Helper 的 `library_state`，核对路由和接管接口。检查 HTTP 状态、业务 `success` 及 `data`。若无法确定服务能力，只读核对现有订阅和正式目录，说明缺少的条件。
3. 对使用 `moviepilot` 配置的版本，核对 `enabled`、`base_url` 与 `route_clouds`。服务地址不含凭据或查询参数。按部署使用 `api_key_env` 或受保护的 `api_key_file`，不要输出其值。独立模式沿用原目录，不因一次订阅更改路由。

## 从入库结果准备接管

启用本体路由时，在写入前用 `library_resolve` 核对类型、TMDB ID、季号、`profile` 和唯一作品目录。若预演返回 `routing`，执行前复核该落点。目录变化、多个正式目录或路由不可读时暂停，不回退到其他目录。综艺仍用 TV 身份，仅在支持时指定 `variety`。跨盘复制是否完成要看目标正式库的实际文件。

- 已返回 `handoff_id` 时，复用原编号。确认只适用于该作品、季和目录，不能把一次答复用于多个待处理项。
- 缺少 `handoff` 时，先查 `status`、原接管记录和在途请求。若订阅已存在，核对目录并复用。状态不明、已有拒绝或同季异目录时停止新增。
- 如需准备接管，须满足用户指定的入库验收条件，且接口支持 `handoff_prepare`。只使用已核实的 `tmdb_id`、`media_type`（`tv`）、`season`、`profile`（`standard` 或 `variety`）、`source_cloud` 和 `source_path`。跨盘保留原入库回执中的源路径，115 直入核对正式作品目录。核对返回的身份、`show_path` 和进度，不编造编号。

## 查询、决定和恢复

先查询原编号，按[订阅技能的状态表](../SKILL.md#用持久编号接管-panbox-入库结果)处理。只有 `awaiting_confirmation` 才提交决定。排播状态为 `unknown` 时不能断言完结。仅在 `progress_verified` 及实盘证据支持时采信 `existing_episodes`。

```bash
panbox mp handoff HANDOFF_ID
```

用真实编号替换占位符。用户明确同意后执行下方命令。若用户明确拒绝，将 `subscribe` 换成 `decline`，两种决定只能选一种。

```bash
panbox mp handoff HANDOFF_ID --decision subscribe
panbox mp handoff HANDOFF_ID
```

决定提交超时先查原编号、订阅及在途请求。只有已确认未写入、无在途且服务端明确支持幂等重试时，才按原编号重试。不要同时调用旧式添加接口。

如果失败发生在准备接管阶段，且回执提供 `handoff.resume`，核对无重复风险后将该对象单独存为私有 JSON 文件。以下命令会重新准备接管，不能用于只读查询，也不能与编号或决定一起传入。

```bash
panbox mp handoff --resume /path/to/resume.json
```

回读目标订阅，分别报告保存、目标季巡检和正式盘到账情况。不要用 `check_all` 验证保存，也不要因接管失败重新入库。
