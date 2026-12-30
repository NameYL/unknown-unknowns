# 本机 Dashboard 内部契约

所有接口同源 /api/，读取使用 GET，写使用 POST JSON，除下载和订阅外，成功返回 JSON，错误 HTTP 非 2xx 和 {"error":"说明"}。无静态假数据。日期 YYYY-MM-DD。

GET /api/state 返回的主要字段如下

- today 为 {kind:'daily'|'weekly'|'monthly',day,title,body:纯文本或简单Markdown,cards:[],strategy,created} 未生成时为 null。周/月报正文在 body。cards 无内容时为空数组。
- reports 为历史日报周报月报摘要数组 [{kind,day,title,created}]。GET /api/report?kind=daily&day=2026-12-30 返回完整单篇，支持 GET /api/export?kind=daily&day=...&format=md 或 json。GET /api/export?kind=knowledge&format=json 或 md 下载知识库。
- nodes 为知识节点 [{id,zh,en,aliases:[字符串],domain,description,prereqs:[id],related:[id],projects:[字符串],url,published,seed:bool,level:0-5,interest:0-5,confidence:0-1,evidence:字符串,first_seen,last_seen,applications:字符串}]；无记录 level=0 不代表不会。edges 为 [{source:id,target:id,reason,type}]。
- sources 为 [{id,name,kind,url,enabled:bool,description,last_ok,last_error,count:总入库数}]。
- items 为最新的 60 条实时流 [{id,source:源id,source_name,title,url,note,published,kind:project|paper|foundation|explore|news|counter,domain,signal,metric,extra:关联链接,via:来源链接,growth:互动增量,seen:入库时间}]。GET /api/items?q=&source=&offset=0 另返回 {items:[],total}。默认每页 60 条，可用 limit 指定 1 到 100 条。
- settings 为 {weights:{direct:25,foundation:20,frontier:15,transfer:15,explore:15,counter:10},strategy:'balanced'|'wide',focus:用户项目描述,tz:'Asia/Shanghai',interval:2(小时整型),daily:'08:00',weekly:'20:00',weekday:6(周一0),monthday:1,monthly:'08:30',budget_day:0,budget_month:0,models:{embed:{provider:'off'|'ollama'|'compatible',model:'',url:'',input_price:0,output_price:0},classify:同上,deep:同上}}。单价美元/百万token。密钥和云端授权只在本机环境配置。模型编辑可以只读显示，核心保证权重、策略、项目描述和调度可编辑。
- feedback 为 [{action,card_id,node_id,lane,domain,day,note}]；saved 为加了 later/study/star 的 card 数组，card.actions 为该卡已记录动作编码的数组。同一收藏动作再次点击取消。
- status 为 {running:bool,now,timezone,last_collect,next_collect,total_items,total_nodes,logs:[{at,task,message,ok:bool}]}；usage 为 {today_usd,month_usd,tokens_in,tokens_out,calls,cache_hits,cloud_enabled:bool}；metrics 为 {rated,novel,valuable_novel,impact,repeat,domains,sources,studied,effective_cost,strategies:[{name,count,valuable}]}，整数为数量，repeat 为0-1，effective_cost美元或null。
- card 字段 {id,title:中文,en,kind:concept|project|paper|foundation|transfer|explore|counter,lane:6路key,domain,node_id,summary:一句话,problem,why,gap,connection,decision,example,cost:学习成本,depth,url,published,confidence:0-1,source_name,scores:object,score:float,extra:关联链接可空,actions:[编码],analysis:选配模型分析字符串}
- POST /api/feedback {card_id,action,note?:str,level?:0-5(用于correct)}，返回 {ok:true,actions:[编码]}。编码 read 已读/expected 符合预期/unexpected 出乎意料/first 第一次听说/heard 以前听说/understand 已了解/master 已掌握/valuable 非常有价值/not_now 暂时没价值/later 待读/study 深入研究/dislike 不感兴趣/more 更多类似/farther 更远领域/correct 纠正认知/impact 影响决策/valid_link 关联有效/invalid_link 关联无效/star 收藏。
- POST /api/node {id,level,interest,evidence,applications,zh,en,domain,description} 除id外字段可选。允许新建 id 留空，加 url、aliases、related、prereqs、projects。POST /api/settings {weights,...} 部分更新。 POST /api/source {id,enabled:bool} 开关。
- POST /api/run {task:'collect'|'daily'|'weekly'|'monthly'|'backup'} 返回 {ok:true} 后台执行，轮询 /api/state。POST /api/audit {query:字符串} 返回 {items:[{title,url,note}]} 查询同类方案。
- GET /api/rss 输出本地RSS。静态文件路径 /style.css /app.js。禁止内联脚本及 onclick 等，所有外部文本需安全展示，不访问外部图片。服务端默认监听 http://127.0.0.1:8765。

## 检索、订阅与复习

| 方法与路径 | 用途 |
| --- | --- |
| GET `/api/item?id=...` | 查询一份资料的来源、引用及历史观察 |
| GET `/api/signals?days=7` | 查看跨站线索 |
| GET `/api/insights?days=30` | 查看发现统计 |
| GET `/api/detour` | 从不同学科抽取资料 |
| POST `/api/library` | 提交资料 id 和布尔值 saved，更新原始资料收藏 |
| POST `/api/review` | 提交 card_id 和 result，值为 again、recalled 或 apply，更新深入研究卡片的复习日期 |
| POST `/api/subscription/preview` | 提交公开 HTTPS 地址 url，返回预览、样例和一次性 token |
| POST `/api/subscription/confirm` | 在 15 分钟内提交预览的 token，导入并启用该来源 |
| GET `/api/subscriptions.opml` | 下载已启用的 RSS 和 Atom 订阅 |
