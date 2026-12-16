<div align="center">

# 🛰️ IM Indie Radar — AI 开源与海外独立开发情报雷达

**零服务器成本 · 多 Agent 漏斗架构 · 自动聚合 · 一键生成自媒体排版工作台**

[![Python 3.11+](https://shields.io)](https://python.org)
[![GitHub Actions](https://shields.io)](https://github.com)
[![Zero Cost](https://shields.io)](https://github.com)
[![License: MIT](https://shields.io)](LICENSE)

*每天全自动扫描 GitHub Trending、Hacker News 与 Product Hunt，用多 Agent 剔除套壳噪声、拆解技术与独立开发变现思路，并自动渲染莫奈黄公众号排版工作台与 X 推文串，直推飞书。*

</div>

---

## 💡 为什么做这个项目？

每天海外社区都会涌现大量 AI 开源仓库与微型 SaaS，但真正值得关注的不到 5%：
- **信息噪声极大**：充斥着简单的 API 套壳与营销软文，人工刷榜单极其耗时。
- **只有“新闻”没有“洞察”**：只看 README 很难快速判断“零显卡/低预算的个人开发者怎么借鉴它的架构或商业切入点”。
- **内容生产链路割裂**：从发现好项目，到整理成适合微信公众号或 X (Twitter) 发布的排版成品，往往还要手动改写和调格式。

**IM Indie Radar** 用一套**完全无需本地显卡、无需购买云服务器**的自动化流水线，把“情报采集 -> 价值过滤 -> 深度拆解 -> 多平台发布排版 -> 飞书推送”全部打通。

---

## 📱 实际运行效果（飞书直推 + 莫奈黄公众号工作台）

<table align="center">
  <tr>
    <td align="center" width="50%">
      <img src="docs/feishu_demo.png" alt="飞书每日情报卡片实拍" width="280" style="border-radius: 12px;" />
      <br />
      <sub><b>1. 飞书交互式卡片直达推送</b><br />备选标题 + X 推文串 + 工作台跳转按钮</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/wechat_workbench.png" alt="莫奈黄公众号排版工作台" width="280" style="border-radius: 12px;" />
      <br />
      <sub><b>2. 莫奈黄公众号发布工作台</b><br />标题单点复制 + 适配深色模式富文本一键复制</sub>
    </td>
  </tr>
</table>

---

## 🏗️ 多 Agent 漏斗系统架构

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                       1. 四源并发采集 & 单词边界正则初筛                   │
│   GitHub Trending (日榜/周榜)  +  Hacker News  +  Product Hunt RSS      │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼  SQLite 增量持久化去重 (radar.db)
┌─────────────────────────────────────────────────────────────────────────┐
│               2. Agent A（批量价值评估器 · 单次调用防限流）                │
│     一次性批量打分 (1-10分) · 剔除纯套壳 · 筛选高含金量 Top 5 项目        │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼  自动抓取目标网页 / README 正文上下文
┌─────────────────────────────────────────────────────────────────────────┐
│               3. Agent B（硬核架构与独立开发商业分析师）                   │
│     提炼核心痛点 · 工程实现亮点 · 零显卡/低成本变现切入点 · 上手门槛       │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼  输出每日结构化简报 (output/YYYY-MM-DD.md)
┌─────────────────────────────────────────────────────────────────────────┐
│               4. Agent C（多平台分发改写 & 莫奈黄工作台渲染）              │
│   • 微信公众号：爆款标题池 + 去 AI 味真人随笔 + 适配深色模式 HTML 工作台    │
│   • X (Twitter)：高网感中文 Thread 推文串（严格控字数，开箱即发）          │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼  GitHub Pages 静态托管
┌─────────────────────────────────────────────────────────────────────────┐
│                         5. 飞书交互式卡片直达推送                         │
│     每日定时发送备选标题、X 推文与工作台直达按钮，手机端一键复制发布       │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## ✨ 核心特性

- **💰 极致零成本工程设计**：依托 **GitHub Actions** 定时调度 + 仓库自带 **SQLite** 持久化去重，无需购买 VPS 或云数据库；支持任何 OpenAI 兼容接口（DeepSeek、Google AI Studio 免费层、Groq、SiliconFlow 等），单日运行成本趋近于零。
- **🧠 漏斗式批量评分 + 多模型自动降级**：Agent A 采用单次 JSON 批量打分大幅降低 API 请求频率；内置指数退避重试与多模型 Fallback 机制，彻底解决免费/低价 API 高峰期 `429` 限流与 `503` 拥堵。
- **🎨 莫奈黄公众号发布工作台**：自动生成符合微信深色模式检测规范（无渐变警告）的内联样式 HTML 页面，支持**备选标题单点复制**与**富文本正文一键复制**，直接粘贴进公众号后台即可发布。
- **📲 飞书卡片闭环触达**：运行完毕自动向飞书群发送交互式卡片，手机端点击按钮即可打开工作台复制发布，实现每天 3 分钟无人值守运营。

---

## 🚀 3 分钟一键部署指南

### 第一步：Fork 本仓库
点击页面右上角的 **`Fork`** 按钮，将 `im-indie-radar` 复制到你自己的 GitHub 账号下。

### 第二步：配置 GitHub Secrets
进入你 Fork 后的仓库，点击 **`Settings` -> `Secrets and variables` -> `Actions` -> `New repository secret`**，添加以下环境变量：

| Secret 名称 | 必填 | 示例值 / 说明 |
| :--- | :---: | :--- |
| `LLM_API_KEY` | ✅ | 你的大模型 API Key（推荐 DeepSeek / Google AI Studio / Groq） |
| `LLM_BASE_URL` | ✅ | OpenAI 兼容端点，例如 `https://deepseek.com` 或 `https://groq.com` |
| `LLM_MODEL` | ✅ | 模型名称，例如 `deepseek-chat` 或 `gemini-2.5-flash` |
| `FEISHU_WEBHOOK_URL` | ⬜ | 飞书自定义机器人 Webhook 地址（不填则自动跳过推送） |

### 第三步：开启 GitHub Pages（用于在线打开排版工作台）
1. 进入仓库 **`Settings` -> `Pages`**。
2. 在 `Build and deployment` 下，将 **Source** 设为 `Deploy from a branch`。
3. **Branch** 选择 **`main`**，目录保持 **`/ (root)`**，点击 **Save**。

### 第四步：手动触发第一次运行
1. 点击仓库顶部的 **`Actions`** 标签页（首次 Fork 需点击绿色按钮启用 Workflows）。
2. 在左侧选择 **`Daily AI Indie Radar`** -> 点击右侧 **`Run workflow`**。
3. 等待约 1 分钟，即可在 `output/` 目录查看今日技术简报，并在 `output/social/` 目录下获取渲染好的公众号 HTML 工作台与 X 推文串！

---

## 📂 项目目录结构

```text
im-indie-radar/
├── .github/workflows/
│   └── daily_radar.yml          # GitHub Actions 定时任务与自动提交配置
├── data/
│   └── radar.db                 # SQLite 历史去重数据库（自动维护）
├── output/
│   ├── YYYY-MM-DD.md            # 每日原始技术与商业拆解简报
│   └── social/
│       ├── YYYY-MM-DD_wechat.html  # 莫奈黄公众号发布工作台（支持一键复制）
│       ├── YYYY-MM-DD_wechat.md    # 公众号成稿 Markdown 备份
│       └── YYYY-MM-DD_x_thread.md  # 中文 X (Twitter) Thread 推文串
├── src/
│   ├── fetcher.py               # 四源并发采集与单词边界正则初筛
│   ├── prompts.py               # Agent A / B / C 核心提示词工程
│   ├── agents.py                # 批量打分、深度拆解与多模型 Fallback 调度
│   ├── wechat_formatter.py      # 莫奈黄内联 CSS 渲染与剪贴板工作台生成
│   ├── notifier.py              # 飞书交互式卡片推送模块
│   └── db.py                    # SQLite 初始化与去重持久化
├── main.py                      # 主流程编排入口
└── requirements.txt             # 轻量级依赖清单
```

---

## 🛠️ 本地运行与二次开发

如果你想在本地调试 Prompt 或扩展新的情报源（如 Reddit、ArXiv 等）：

```bash
# 1. 克隆仓库
git clone https://github.com
cd im-indie-radar

# 2. 安装依赖
pip install -r requirements.txt

# 3. 设置环境变量并运行
export LLM_API_KEY="your_api_key"
export LLM_BASE_URL="https://deepseek.com"
export LLM_MODEL="deepseek-chat"
python -u main.py
```

---

## 🤝 参与贡献与反馈

欢迎提交 Issue 推荐更多高质量海外信息源，或通过 Pull Request 分享更好用的排版主题样式。如果这个项目帮你省下了每天刷信息流的时间，欢迎点右上角一个 **Star ⭐** 支持！