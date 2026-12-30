# 超越认知 · Unknown Unknowns

每天用不超过 10 张卡片，读到项目需要的知识，也留出位置给没想过要搜索的内容。每张卡片附原文、推荐理由和练习建议。你可以分别标记「第一次听说」和「有价值」，回看哪些发现真正影响了决策。

[下载最新版本](https://github.com/NameYL/unknown-unknowns/releases/latest) · [版本记录](CHANGELOG.md) · [运行、隐私与备份](docs/operations.md)

## 第一次运行

推荐 macOS，使用 Python 3.11 或更高版本，需 SQLite FTS5、JSON 函数和 IANA 时区数据。只用 Python 标准库，前端无需构建。默认关闭模型，无需 API 密钥。

下载 Release 压缩包并解压，在包含 `app.py` 的目录中运行以下命令。首次试用会从内置课程生成日报，暂不联网采集。

```sh
python3 app.py daily
python3 app.py serve --no-schedule
```

打开 [今日发现](http://127.0.0.1:8765/)。按 Ctrl+C 停止服务。若这台机器已经运行常驻服务，请直接打开工作台，或按下文的隔离方式试用。

| 想做什么 | 在工作台中操作 |
| --- | --- |
| 获取新项目和论文 | 在「信息来源」选好来源，点击「立即采集」。完成后在「历史报告」点击「生成日报」 |
| 调整推荐 | 在「推荐与设置」填写当前问题，调整项目相关、基础、前沿、跨学科、独立探索和纠偏的比例 |
| 查找知识缺口 | 在「知识图谱」展开前置关系，在「知识档案」更正熟悉程度和证据。初始兴趣仅为示例 |
| 追溯一条线索 | 在「跨站线索」查看多次出现的材料，再到「信息流」检索来源和原文 |
| 回顾与导出 | 在「历史报告」查看日报、周报和月报，下载 Markdown 或 JSON，也可以订阅[本机 RSS](http://127.0.0.1:8765/api/rss) |

系统只根据明确反馈更新熟悉程度。独立探索不使用个人偏好和阅读历史。站点热度、作者声称的性能和文本匹配出的联系都需要自行核实。

## 定时运行

停止手动试用进程后，运行 `python3 app.py serve` 开启调度。默认每两小时检查到期的来源，按上海时间每天 08:00 生成日报，周日 20:00 生成周报，每月 1 日 08:30 生成月报。

macOS 用户也可以用 `python3 service.py install` 安装登录后自动启动的服务。它运行独立的程序副本。升级前请确认任务空闲并备份，详见[常驻进程与恢复步骤](docs/operations.md)。

工作台仅监听本机回环地址。默认数据目录为 `~/Library/Application Support/UnknownUnknowns/data`，可通过 `UU_DATA` 为命令行进程指定其他目录。采集会访问已启用的公开站点。请将个人档案、订阅清单、导出报告、日志和备份保存在仓库之外。

## 隔离试用与开发

下面的命令在临时目录中运行测试并生成一份新日报。访问 [隔离工作台](http://127.0.0.1:8876/)，按 Ctrl+C 退出。

```sh
(
  set -e
  export UU_DATA="$(mktemp -d)"
  python3 -m unittest discover -v
  python3 app.py daily
  python3 app.py serve --no-schedule --port 8876
)
```

## 文档与代码

- [系统架构](docs/architecture.md) 和 [本机 API](docs/API.md) 介绍数据流、存储和前端接口。
- [来源目录](docs/sources.md) 说明采集范围、更新条件和 RSS 订阅流程。
- [产品研究](docs/product.md) 和 [推荐方法](docs/recommendation.md) 记录设计依据与局限。
- [历史回放实验](experiments/hn_replay/README.md) 可单独运行，不参与正式采集和推荐。
- [开发交接](AGENTS.md) 列出模块分工和本地维护约定。原始需求与个人验收记录仅在本地保留。
