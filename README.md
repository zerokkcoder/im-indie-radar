# 🛰️ IM Indie Radar · AI 开源与独立开发情报雷达

每天从 GitHub Trending、Hacker News、Product Hunt 和可选的 GitHub Issues 发现项目与需求。站点提供全文搜索、选题工作台、七日趋势、周报和 RSS。Python 3.11+、SQLite、GitHub Actions 和 GitHub Pages 即可运行，模型费用取决于所选服务和调用量。

[打开本站首页](index.html) · [RSS](feed.xml) · [MIT 许可证](LICENSE)

## 本地查看与测试

在仓库根目录运行以下命令。查看现成的首页可以直接打开 `index.html`，通过本地 HTTP 服务还可查看七期以前的简报。

```bash
python -m venv .venv
# Windows PowerShell 激活方式为 .\.venv\Scripts\Activate.ps1
# macOS 或 Linux 使用 source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python main.py --build
python -m http.server 8000 --bind 127.0.0.1
```

浏览器访问 [本地首页](http://127.0.0.1:8000/)。`--build` 从已有稿件重建首页、历史片段和 RSS。`python main.py --weekly` 还会生成截至北京时间当天的七日周报。这两个命令和测试均不调用模型、采集网络或发送飞书。

## 部署和升级

1. Fork 仓库并启用 GitHub Actions。使用已有仓库时保留 `data/radar.db`、`output/` 和原来的 Secrets。
2. **在 Settings → Pages → Build and deployment 选择 GitHub Actions。** 旧版从 main 分支根目录部署的仓库也需要切换。工作流会上传首页、RSS、历史片段和平台稿件。自定义域名可用 `SITE_URL` 指定。
3. 在 Settings → Secrets and variables → Actions 中设置下表的 Secrets 和 Variables。工作流需要能向默认分支提交数据，并有部署 Pages 的权限。
4. 在默认分支手动运行 **Daily AI Indie Radar**。也可等每天北京时间 08:00 的定时任务。首次测试前请检查当天是否已有简报，同一天的完整稿件会复用。

仅更新已提交的首页或历史工作台时，在手动运行页面勾选 `deploy_only`。该模式运行测试并部署现成文件，跳过采集、模型生成和飞书通知。

| 配置 | 存放位置 | 用途 |
| --- | --- | --- |
| `LLM_API_KEY` | Secret | 在线生成必填。本地执行 `python main.py` 时从环境变量读取 |
| `LLM_BASE_URL` | Secret | OpenAI 兼容 API 的根地址，默认使用 Google Gemini 兼容接口。DeepSeek 示例为 `https://api.deepseek.com` |
| `LLM_MODEL` | Secret | 默认 `gemini-2.5-flash`，更换服务时同步指定该服务支持的模型 |
| `FEISHU_WEBHOOK_URL` | Secret | 可选。成功部署后向飞书群发送标题、工作台链接和 X 稿预览 |
| `LLM_FALLBACK_MODELS` | Variable | 同一端点的备用模型，按优先级用英文逗号分隔 |
| `RADAR_INTERESTS` | Variable | 全站排序偏好，例如 `MCP,自动化,个人效率` |
| `RADAR_ISSUES` | Variable | 可选。以英文逗号分隔的公开 `owner/repo`，最多五个仓库，每个读取前十条开放记录并跳过 PR |
| `SITE_URL` | Variable | 自定义公共站点根地址，默认按 GitHub 仓库名推导 |

模型需要支持 Chat Completions 和 JSON 对象输出。每批最多评估 40 个项目。网络异常、408、429 和 5xx 会指数退避重试，每个模型最多尝试三次。Google 官方接口默认允许使用 Gemini 备用模型。运行日志包含用时、模型名及服务返回的 Token 用量。

本地运行 `python main.py` 会采集公开来源、向所配置的模型发送候选资料并更新 SQLite 和稿件。飞书发送由 Actions 在 Pages 部署成功后单独执行。公众号、X、小红书与即刻生成的是待审核稿，不会自动发布到个人账号。

## 阅读和选题

- **项目发现** 支持搜索历史全文、日期、标题、来源和主题，按类别和阅读状态筛选。浏览器本地保存收藏、稍后读、已发布和个人排序关键词。它们不会同步到其他设备。
- **每日简报** 可以用 `?date=YYYY-MM-DD` 直达。旧稿保留原文并标注未分级。历史内容不会自动追溯核验。
- **公众号工作台** 复用每日简报的项目正文，逐项展示定位、技术分析、商业建议、门槛和完整原址。复制正文会保留分项标题与资料说明。微信编辑器可能限制站外跳转，网址同时以可复制的文本显示。
- **选题工作台** 支持技术拆解、商业验证、体验计划三种角度，可切换切入点、编辑复制提纲和封面提示词。切换前请先复制修改。这里使用本地模板，不在浏览器中调用私有模型。新一期包含三个标题及推荐理由，公众号工作台支持复制排版正文。
- **需求与趋势** 展示近七天的需求线索、热词和跨平台提及，网址相同的项目只计一次。尚无新版观测时，仅从历史入选项目统计热词。GitHub 仓库入选后的第 1、7、30 天会尝试回访。缺少对应日期快照时不推算增长，回访不计作榜单推荐。
- **周报** 每周日按北京时间汇总最近七天的已有简报，展示最多十个去重项目和需求线索。RSS 保留最近二十期日报。

## 内容质量与重跑

评分权重为变现潜力 25%、技术创新 20%、个人复刻可行性 20%、传播潜力 15%、需求明确度 10%、资料可信度 10%。模型给出前五项，程序根据实际取得的资料调整最后一项。最终至少 7 分并通过价值判断才有机会入选，每日最多五项。排序优先覆盖不同来源，同来源优先匹配偏好。关键词加分只影响排序。

| 资料等级 | 依据 | 发布规则 |
| --- | --- | --- |
| A | GitHub README 正文 | 保留原文引用，工程设计标为推演 |
| B | 普通网页正文 | 标明网页来源，区分定位与验证建议 |
| C | 仅有简介 | 使用简介原文片段，标注待核实 |
| D | 无有效资料 | 跳过，尝试候补 |

程序核对引用是否出现在输入资料中，并检查摘要数字。引用匹配无法证明整段分析正确，发布前仍需查看原始链接。模型生成的需求假设、难度估计和商业实验供读者判断。

SQLite 保留旧版 `processed_items`，通过规范化网址识别旧 Product Hunt 数字 ID。候选、评分、待重试和未入选候补保存在 `queue`，逐日数据保存在 `observations`。旧库中已处理的记录不会再自动评估。新版只有成功写入简报的项目才计为已处理。

- 拆解失败会保留候选，成功数为零时不生成空简报。生成分发稿失败会保留卡片，重跑可从卡片恢复。
- 当天已有完整简报时，重复运行不再消耗模型额度。当天旧版简报如果同时保留了公众号 Markdown、HTML 和 X 稿，且没有当日成功回执，工作流也会安排一次飞书推送。缺少新版卡片 JSON 时从公众号稿读取标题。
- 工作流串行执行，先保存队列和稿件，再部署页面。最新一期的待通知状态保存在 `data/notification.json`。部署或飞书失败后可重跑，下一期成功生成时将取代未发的旧通知。没有配置 Webhook 时保留待发送状态，配置后可重新运行工作流。若飞书已接收但回执提交失败，重跑可能重复通知。

## 目录

| 路径 | 内容 |
| --- | --- |
| `main.py`、`src/config.py` | 每日任务、命令行、配置 |
| `src/fetcher.py`、`src/db.py` | 并发采集、去重、回访与队列 |
| `src/agents.py`、`src/prompts.py`、`src/ranking.py` | 模型请求、结构校验、评分和候补 |
| `src/reports.py`、`src/trends.py` | 技术简报、分发稿、趋势与周报 |
| `src/web/`、`src/site_builder.py`、`src/rss_builder.py` | 前端源文件和静态构建，修改后执行 `python main.py --build` |
| `output/cards/`、`output/social/`、`output/weekly/` | 结构化稿件、各平台文稿、周报 |
| `tests/` | 本地模拟数据源和模型响应的离线测试 |

<details>
<summary>飞书卡片和公众号工作台示例</summary>
<img src="docs/feishu_demo.png" width="280" alt="飞书简报卡片">
<img src="docs/wechat_workbench.png" width="280" alt="公众号编辑工作台">
</details>
