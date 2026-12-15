# AI 开源与独立开发情报雷达

## 简介
整套方案基于 Python + SQLite + 免费 LLM API（支持任何 OpenAI 兼容接口，如 Groq、SiliconFlow、Google AI Studio 兼容端点或 DeepSeek 极低价接口）+ GitHub Actions，无需买服务器、无需本地显卡，每天全自动运行并提交简报回仓库。

## 目录结构
```
ai-indie-radar/
├── .github/
│   └── workflows/
│       └── daily_radar.yml      # GitHub Actions 定时调度与自动提交配置
├── data/
│   └── radar.db                 # SQLite 数据库（自动生成，用于去重与存储）
├── output/
│   └── 2026-12-16.md            # 每日自动生成的结构化情报简报
├── src/
│   ├── __init__.py
│   ├── config.py                # 环境变量与模型配置
│   ├── db.py                    # SQLite 初始化与 URL/Repo 去重逻辑
│   ├── fetcher.py               # 数据源抓取（GitHub Trending / Hacker News）
│   ├── prompts.py               # Agent A（筛选）与 Agent B（深度拆解）Prompt
│   ├── agents.py                # LLM 调用与结构化解析逻辑
│   └── notifier.py              # 生成 Markdown 文件 + 可选飞书/Webhook 推送
├── main.py                      # 主流程编排入口
├── requirements.txt             # 极简依赖列表
└── README.md                    # 开源项目说明文档
```
