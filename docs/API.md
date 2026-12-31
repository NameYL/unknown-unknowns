# 另见的本机 API

本页对应 v0.2.0。默认地址为 `http://127.0.0.1:8765`，下文的路径接在这个地址之后。浏览器请求必须同源，服务也会检查 `Host`。请将地址直接粘贴到本机浏览器，或使用本机程序访问。不要将端口转发到公开网络。

- 常规接口用 GET 读取，POST 提交 UTF-8 JSON 对象，写入请求上限为 100,000 字节。除下载、RSS 和 OPML 外，响应为 JSON。出错时请同时检查 HTTP 状态和 `error` 字段。
- 日期格式为 `YYYY-MM-DD`。报告日期和统计窗口按工作台时区计算。初装为 `Asia/Shanghai`。
- [个人上下文](context-api.md)有独立协议，读取也用 POST，需携带 `X-UU-Context: local-v1`。文件通过二进制预览请求读入。聊天正文、浏览历史、私密搜索和预览令牌不会出现在 `/api/state`。普通工作台数据仍包含个人设置与反馈，请勿公开。

## 只读示例

先启动工作台。以下脚本只打印计数，端口请与正在运行的实例保持一致。

```python
import http.client
import json

conn = http.client.HTTPConnection("127.0.0.1", 8765, timeout=10)
try:
    conn.request("GET", "/api/state")
    response = conn.getresponse()
    if response.status != 200:
        raise RuntimeError(response.status)
    state = json.load(response)
    today = state["today"]
    print("资料", state["status"]["total_items"])
    print("启用来源", sum(s["enabled"] for s in state["sources"]))
    print("今日卡片", len(today["cards"]) if today else 0)
finally:
    conn.close()
```

## 工作台状态

`GET /api/state` 返回下表中的字段。大量查询和历史报告请使用分页或单篇接口。

| 字段 | 内容 |
| --- | --- |
| `today`、`reports` | 今天的日报，未生成时为 `null`。历史摘要列表按日期排列，含 `kind`、`day`、`title`、`created` |
| `nodes`、`edges` | 节点含 `id`、`zh`、`en`、`aliases`、`domain`、`description`、`prereqs`、`related`、`projects`、`url`、`published`、`seed`、`level`、`interest`、`confidence`、`evidence`、`first_seen`、`last_seen`、`applications`。关系含 `source`、`target`、`type`、`reason` |
| `sources` | 来源的 `id`、`name`、`kind`、`domain`、`url`、`enabled`、`description`、`last_ok`、`last_error`、`count`、`check` 和 `retry_at` 等 |
| `items` | 最近最多 60 条入库资料，包括原始链接、来源、入库时间、发布日期、信号和互动增量 |
| `settings` | 正在解决的问题、六项权重、策略、时区、调度、预算和模型配置 |
| `feedback`、`saved`、`review` | 反馈记录、加过 `later` / `study` / `star` 的卡片、复习队列。单张卡的 `actions` 记录当前动作 |
| `status` | `now`、`running`、`timezone`、`last_collect`、`next_collect`、`total_items`、`total_nodes`、`folders`、`logs` |
| `usage`、`metrics` | 当天与当月估算费用、模型用量、缓存命中、云端开关，以及全期统计 |

完整报告含 `kind`、`day`、`title`、`body`、`cards`、`strategy` 和 `created`。每张卡含标识 `id`、`node_id`，归类 `kind`、`lane`、`domain`，导读 `title`、`en`、`summary`、`problem`、`why`、`gap`、`connection`、`decision`、`example`，以及 `cost`、`depth`、`url`、`published`、`source_name`、`extra`、`score`、`scores`、`confidence` 等。模型补充信息按配置提供。周报和月报的主要内容在 `body` 中。

## 查询与导出

| GET 路径 | 说明 |
| --- | --- |
| `/api/items?q=Rust&offset=0&limit=60` | 查询本机资料。返回 `items`、`total`、`hints`、`offset`。每页 1 至 100 条，`exact=1` 开启精确模式。可按 `source`、`kind`、`domain`、`lang` 筛选 |
| `/api/item?id=…` | 查看单条资料的来源、引用和历史观察 |
| `/api/detour` | 从不同学科抽取资料 |
| `/api/signals?days=7` | 跨站线索，支持 7、14、30、90 天 |
| `/api/insights?days=30` | 发现统计，支持 7、14、30、90、180、365 天 |
| `/api/metrics?start=2026-12-01&end=2026-12-31` | 指定起止日期，含两端。可省略界限 |
| `/api/report?kind=daily&day=2026-12-31` | 读取单篇。`kind` 可取 `daily`、`weekly` 或 `monthly`，日期从 `reports` 中选择。未找到返回 `null` |
| `/api/export?kind=daily&day=2026-12-31&format=md` | 报告支持 `md` 和 `json`。知识档案用 `kind=knowledge`，普通档案用 `kind=archive&format=json`，这两项都省略日期 |
| `/api/rss` | 最近入选日报的最多 60 张卡片 |
| `/api/subscriptions.opml` | 下载已启用的 RSS 和 Atom 订阅 |

资料查询还支持 `mode` 为 `multiple`、`growth`、`saved`、`cited`、`links` 或 `active`，分别表示多来源、快速增长、已收藏、被引用、带关联链接或来自已启用来源。`order` 可取 `recent`、`published`、`growth` 或 `multiple`。未指定排序时，检索默认按匹配度，浏览默认按入库时间。

## 写入与任务

| POST 路径 | 请求和结果 |
| --- | --- |
| `/api/run` | `{"task":"daily"}`。可用 `collect`、`daily`、`weekly`、`monthly`、`backup`。采集可指定单个已启用的 `source`。返回 `{"ok":true}` 表示已接受，完成情况见 `status.running` 和 `status.logs`。已有任务时返回 409 |
| `/api/source` | 传来源 `id` 或最多 250 个 `ids`，以及布尔值 `enabled`。修改开关不会删除已入库的资料 |
| `/api/subscription/preview` | 传公开 HTTPS 地址 `url`，可选 `name`、`domain`、`lang`、`kind`。这一步会访问站点。返回 `source`、`count`、`sample` 和一次性 `token` |
| `/api/subscription/confirm` | 在预览后 15 分钟内提交 `token`，添加并启用来源 |
| `/api/audit` | 传字符串 `query`，从本地资料和知识节点中检索同类方案 |
| `/api/library` | 传原始资料 `id` 与布尔值 `saved`，更新资料收藏 |
| `/api/review` | 传已加入深入研究的 `card_id` 和复习结果 `result`。可选 `again`、`recalled`、`apply`，返回下次日期 `due` |
| `/api/feedback` | 传 `card_id`、`action` 和可选的 `note`、`selected`。`correct` 可传 `level`。返回当前 `actions` |
| `/api/node` | 传节点 `id` 和要编辑的字段。可修改中英文名称、学科、简介、证据、应用、链接和关系等。新建节点至少提供中文名称 `zh`，省略 `id`。`interest` 和 `level` 取 0 至 5 |
| `/api/settings` | 按顶层字段局部更新。提交 `weights` 时包含完整六项且合计 100，提交 `models` 时提供完整配置。保存前可从 `/api/state` 读取当前值 |

**反馈动作**　同一组内的评价互相替换。显式传 `selected: true` 或 `selected: false` 可避免重复请求意外切换收藏等状态。

| 意图 | 动作 |
| --- | --- |
| 熟悉度 | `first` 首次听说、`heard` 听说过、`understand` 已了解、`master` 已掌握，`correct` 单独纠正自评 |
| 评价 | `valuable` 有价值、`not_now` 暂时没用。`expected` 符合预期、`unexpected` 出乎意料 |
| 阅读安排 | `read` 已读、`later` 待读、`study` 深入研究、`star` 收藏 |
| 推荐与关联 | `more` 更多类似、`dislike` 不感兴趣、`farther` 更远领域、`valid_link` 关联有效、`invalid_link` 关联无效 |
| 决策 | `impact` 影响了决策，可带备注 |

策略 `strategy` 可取 `balanced` 或 `wide`。`weights` 默认是 `{"direct":25,"foundation":20,"frontier":15,"transfer":15,"explore":15,"counter":10}`。`focus` 最多 4,000 字符。`tz` 为 IANA 时区。采集间隔 `interval` 为 1 至 24 小时，`weekday` 从周一的 0 到周日的 6，`monthday` 为 1 至 28。`daily`、`weekly`、`monthly` 使用 24 小时制 `HH:MM`。`budget_day`、`budget_month` 默认 0，`embed`、`classify`、`deep` 三项模型默认关闭。外部调用要求见[运行说明](operations.md#可选推理与预算)。

## 统计口径

`/api/metrics` 和 `/api/state` 的 `metrics` 使用[同一份计算逻辑](../insights.py)。以当前入选各期日报的卡片为准。`rates` 各项含 `yes`、`n`、`rate`、`interval`。没有可用分母时，比例和区间都为 `null`。

| `rates` 字段 | 分子 | 分母 |
| --- | --- | --- |
| `coverage` | 已评价熟悉度 | 全部卡片 |
| `novel` | 第一次听说 | 已评价熟悉度 |
| `value` | 有价值 | 已评价价值 |
| `novel_value` | 首次且有价值 | 首次听说且已评价价值 |
| `discovery` | 首次且有价值 | 熟悉度和价值都已评 |
| `unexpected` | 出乎意料 | 已评价意外程度 |
| `serendipity` | 首次、有价值且出乎意料 | 熟悉度、价值和意外程度三项都已评 |
| `link` | 确认关联有效 | 已评价关联 |
| `study` | 加入深入研究 | 全部卡片 |

例如 10 张卡片中只有 4 张三项都已评，其中 1 张同时得到 `first`、`valuable`、`unexpected`，则 `rates.serendipity` 的 `yes` 为 1，`n` 为 4，`rate` 为 0.25。区间反映有限样本的不确定性，无法校正选择性评价带来的偏差。
