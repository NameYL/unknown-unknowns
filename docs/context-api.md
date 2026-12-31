# 个人上下文接口

适用于在本人电脑运行的客户端。浏览器操作见[导入指南](context.md)。解析、检索和比对均不依赖模型或外部网络。

## 传输

- 默认根地址为 `http://127.0.0.1:8765/api/context/`。开发时使用独立数据目录和 8876 端口。所有请求都用 POST，携带 `X-UU-Context: local-v1` 和单个有效的 `Content-Length`。不支持分块传输。这个标头用于区分请求，没有账户认证能力。
- 除 `preview` 外均使用 `Content-Type: application/json` 和 UTF-8 编码的对象，空请求传 `{}`，最大 160,000 字节。成功返回 JSON，失败返回非 2xx 和 `{"error":"说明"}`。响应带 `Cache-Control: no-store`。不把令牌、发言、查询词和文件路径放进网址或日志。
- `preview?format=chatgpt&suffix=zip` 使用 `application/octet-stream`，正文为原始文件字节。后续文件携带 `X-UU-Draft: <token>`。首个文件可直接上传，也可以先用 `begin` 获取一个令牌，便于取消正在解析的文件。
- `format` 可选 `auto`、`chatgpt`、`browser`、`wechat`、`qq`、`claude`、`deepseek`、`codex`、`telegram`、`chatlab`、`notes`、`generic`。`suffix` 是不带点的小写扩展名。无扩展名 Chromium History 用 `format=browser&suffix=sqlite`。SQLite 副本须显式选择浏览历史。
- 同源限制只保护浏览器中的跨站访问。不要把端口暴露到不受信任的网络，不要将预览、私密检索结果或 `context.db` 提交到版本库。

## 先预览，再确认

| 相对路径 | 请求 | 返回与行为 |
| --- | --- | --- |
| `status` | `{}` | `busy` 表示是否有尚未释放的预览 |
| `begin` | `{"format":"chatgpt"}` | `token` 和以分钟为单位的 `ttl`。预览闲置 30 分钟过期，同时最多 3 份 |
| `preview` | 单个文件和上述请求头 | `token`、`platform`、`counts`、`actors`、`actor_count`、`duplicates`、`browser_skips`、`ignored_files`、`missing_dates`、`truncated` 等。每次追加后要重新核对 |
| `actors` | `token`，可选 `q` | 最多返回 150 个匹配的发言人。可按昵称、编号末四位筛选。`owner` 只标示文件所称导出者 |
| `review` | `token` 及下表的筛选参数 | `review` 为本次范围专用凭据。`counts` 给出新增、补充、已重复、未匹配、手动排除和敏感跳过数量。另有 `topics`、`items`、`threads`、`total` |
| `page` | `token`、`offset` | 上一次核对的会话或站点，每页 25 个 |
| `samples` | `token`，可选 `thread`、`offset` | 不传会话返回最近最多 6 个摘录。指定已选会话或站点后每页 10 条，含 `mid` 与 `reason`，供逐条排除 |
| `confirm` | `token`、当前的 `review`、`confirm: true` | 按批次原子写入。返回 `id`、`added`、`upgraded`、`duplicates`、`threads`、`masked`。全部重复时没有新批次。确认成功后令牌失效 |
| `discard` | `token` | 取消上传或预览，释放临时数据。已确认的批次需要用 `undo` |

`review` 每次按传入的完整选择重新计算。修改范围后，旧凭据无法再确认。没有待保存内容时 `review` 可能为空。只确认用户明确核对过的范围。

| 参数 | 含义 |
| --- | --- |
| `mode` | 默认 `topics`，只保留匹配主题和最少元数据。`text` 保留脱敏文字，浏览记录则保留脱敏标题和站点名 |
| `sender` | 有参与者时必填，传本人对应的 `actors[].who`。请勿自动选第一位或按昵称猜测 |
| `replies` | 默认 `false`。仅 AI 对话的 `text` 模式可设为 `true`，不影响主题统计 |
| `after`、`before` | 本地日期 `YYYY-MM-DD`，两端都包含。设置任一端后排除无日期的记录 |
| `query` | 最多 150 字。匹配本人文字或会话标题后选中日期范围内的整段会话。浏览记录仅保留站点或标题直接匹配的行 |
| `selection`、`ids` | `exclude` 排除列出的 `thread`，默认全部选中。`include` 仅选列出的 `thread`。这些 ID 来自预览结果 |
| `omit` | 从所选范围排除列出的 `mid`。`ids`、`omit` 分别最多 2,000 个，合计最多 3,400 个 |
| `skip_masked` | 跳过标题或文字被遮盖的记录。接口默认 `false`，浏览历史页面默认勾选 |
| `offset` | 当前会话列表的起始下标，默认零 |

下面的本地客户端示例**只做预览**。存成独立 Python 文件，传入一个 ChatGPT ZIP 的路径。它打印数量，不打印摘录，退出时清理预览。如需保存，建议直接在工作台核对并确认。

```python
import http.client
import json
from pathlib import Path
import sys

def call(action, payload=None, file=None, token=None):
    headers = {"X-UU-Context": "local-v1"}
    if file is None:
        body = json.dumps(payload or {}).encode()
        headers["Content-Type"] = "application/json"
    else:
        body = file
        headers["Content-Type"] = "application/octet-stream"
        headers["Content-Length"] = str(Path(file.name).stat().st_size)
    if token:
        headers["X-UU-Draft"] = token
    conn = http.client.HTTPConnection("127.0.0.1", 8765, timeout=300)
    try:
        conn.request("POST", "/api/context/" + action, body=body, headers=headers)
        response = conn.getresponse()
        result = json.loads(response.read())
        if response.status != 200:
            raise RuntimeError(result["error"])
        return result
    finally:
        conn.close()

key = call("begin", {"format": "chatgpt"})["token"]
try:
    with Path(sys.argv[1]).open("rb") as f:
        call("preview?format=chatgpt&suffix=zip", file=f, token=key)
    result = call("review", {"token": key, "mode": "topics", "skip_masked": True})
    print(result["counts"])
finally:
    call("discard", {"token": key})
```

## 已保存记录

| 相对路径 | 请求和结果 |
| --- | --- |
| `overview` | `{}` 返回 `totals`、`topics`、`sources`、`intents`、`recent`、`batches`、`browsing`、`suggestions`、`following`。`own` 与 `threads` 不包含浏览，`visits` 和 `visit_days` 单独计数。按来源筛选的统计不改变完整的批次清单 |
| `search` | 可选 `q`、`exact`、`platform`、`role`、`intent`、`topic`、`thread`、`batch`、`after`、`before`、`offset`。每页 30 条，角色为 `me`、`assistant` 或 `visit`。仅主题记录只能通过主题或元数据定位 |
| `around` | 指定整数 `id`。返回本会话中心条目及前后各最多 3 条已保存的文字。只保存主题的条目没有原文 |
| `handoff` | 支持检索范围。仅从本人已保存文字生成带日期、平台和证据 ID 的分类摘录。浏览、AI 回复和仅主题记录不参与 |
| `discover` | 可传 `{"days":30}`，支持 7、30、90 天。`matches` 是已提及主题与本机资料的关联，`intersections` 是公开来源的重复术语和已保留个人文字的交集。它不会保存推断或触发采集 |
| `follow` | `{"id":"rust","enabled":true}`。只支持有个人证据且已建档的主题。传 `false` 取消关注，不改变自评 |
| `reindex` | `{"confirm":true}`。使用当前知识档案和别名重新匹配本人文字及浏览标题，仅主题记录只能关联已有词表项。可传 `link` 限定到一个原词表 ID |
| `undo` | `{"id":"批次ID","confirm":true}`。删除指定批次及对应全文索引，恢复可能被补充文本覆盖的主题记录，清理没有证据的关注项 |

## 容量与兼容性

- 每批一个平台，最多 100 个文件，上传合计 4 GiB。ZIP 仅打开匹配的对话、历史 JSON，不按包内路径解压。选中条目展开合计最多 1 GiB，普通分卷最多 512 份，DeepSeek 独立会话文件总数上限 50,000。历史库独立副本上限 512 MiB。
- 顶层会话数组、Chrome 或 Safari 的单个历史数组、JSONL 和表格可以分段读取。单个普通 JSON 对象上限约 32 Mi 字符。部分嵌套的 Telegram 或 ChatLab 整包受这个限制，较大的记录宜改用分组导出或 ChatLab JSONL。
- 单批最多 500,000 条可读文字、50,000 个会话和 50,000 个参与者，消息合计约 180 Mi 字符。超长单条消息只保留前 96,000 字符。历史标题最多保留 500 个字符。超限可按导出分卷、日期或平台拆批。
- 历史浏览记录按日期、站点和标准化标题去重。对话优先按平台、会话、角色或身份及消息 ID 去重，缺少 ID 时用文本、时间与批内重复序号。相同 ID 的重写内容不会覆盖先前已保存文字。个人库和普通资料库分别维护。
