import os
import time
from datetime import datetime, timezone, timedelta
from src.db import init_db, is_processed, mark_processed
from src.fetcher import fetch_all_sources, fetch_page_context
from src.agents import evaluate_items_batch, generate_deep_dive, generate_social_posts
from src.wechat_formatter import convert_md_to_wechat_html
from src.notifier import send_feishu_notify
from src.site_builder import build_site_index
from src.rss_builder import build_rss_feed

def get_beijing_date_str() -> str:
    tz_bj = timezone(timedelta(hours=8))
    return datetime.now(tz_bj).strftime("%Y-%m-%d")

def run_social_step(date_str: str):
    """读取当天已有的技术简报，生成公众号 MD/HTML 工作台、中文 X Thread，并推送飞书"""
    output_file = os.path.join("output", f"{date_str}.md")
    if not os.path.exists(output_file):
        print("📭 今日暂无主简报文件，跳过 Agent C。")
        return

    with open(output_file, "r", encoding="utf-8") as f:
        daily_report_content = f.read()

    print("✍️ Agent C 正在生成公众号工作台与中文 X Thread...")
    try:
        social_res = generate_social_posts(daily_report_content)
        social_dir = os.path.join("output", "social")
        os.makedirs(social_dir, exist_ok=True)

        # 1. 保存公众号 Markdown 备份
        wechat_md_file = os.path.join(social_dir, f"{date_str}_wechat.md")
        titles_md = "\n".join([f"- {t}" for t in social_res.get("titles", [])])
        with open(wechat_md_file, "w", encoding="utf-8") as f:
            f.write(f"### 备选标题\n{titles_md}\n\n---\n\n{social_res['wechat']}")

        # 2. 生成带【标题单独复制 + 正文一键复制】的莫奈黄 HTML 工作台
        wechat_html = convert_md_to_wechat_html(social_res["wechat"], social_res.get("titles", []))
        wechat_html_file = os.path.join(social_dir, f"{date_str}_wechat.html")
        with open(wechat_html_file, "w", encoding="utf-8") as f:
            f.write(wechat_html)

        # 3. 保存中文 X Thread
        if social_res["x_thread"]:
            x_file = os.path.join(social_dir, f"{date_str}_x_thread.md")
            with open(x_file, "w", encoding="utf-8") as f:
                f.write(social_res["x_thread"])

        print(f"🎉 自媒体分发稿已就绪: {social_dir}/")

        # 4. 推送交互式卡片到飞书
        send_feishu_notify(
            date_str=date_str,
            titles=social_res.get("titles", []),
            x_thread=social_res.get("x_thread", ""),
        )

        # 5. 更新站点主页 index.html（聚合所有历史日期简报）
        build_site_index()
        build_rss_feed()
    except Exception as e:
        print(f"[Warn] Agent C 或推送步骤异常: {e}")

def run():
    print("🚀 启动 AI 开源与独立开发情报雷达...")
    init_db()
    date_str = get_beijing_date_str()

    # 1. 聚合 GitHub 日榜/周榜 + Product Hunt + Hacker News
    raw_items = fetch_all_sources()
    unprocessed = [it for it in raw_items if not is_processed(it["id"])]
    print(f"📡 初筛获取 {len(raw_items)} 条候选，其中新增未处理 {len(unprocessed)} 条")

    if not unprocessed:
        print("📭 暂无新增项目需要抓取，检查是否需要运行 Agent C 与飞书推送...")
        run_social_step(date_str)
        return

    # 2. Agent A 批量一次打分
    print("🧠 Agent A 正在批量评估候选价值...")
    eval_map = evaluate_items_batch(unprocessed)

    candidates = []
    for item in unprocessed:
        eval_res = eval_map.get(item["id"])
        if not eval_res:
            continue
        score = int(eval_res.get("score", 0))
        mark_processed(item["id"], item["title"], item["url"], score)
        print(f"  - [{score}分] {item['title']} -> {eval_res.get('one_line_reason', '')}")
        if eval_res.get("is_worth_deep_dive") and score >= 7:
            item["eval"] = eval_res
            candidates.append(item)

    candidates.sort(key=lambda x: x["eval"]["score"], reverse=True)
    top_items = candidates[:5]

    if not top_items:
        print("📭 今日暂无达到 7 分以上的新增高价值项目，检查是否需要运行 Agent C 与飞书推送...")
        run_social_step(date_str)
        return

    # 3. Agent B 逐个深度拆解
    report_lines = [
        f"# 🛰️ AI 开源与独立开发情报雷达 ({date_str})",
        f"> 今日扫描 {len(raw_items)} 条动态，精选出 **{len(top_items)}** 个高价值项目进行工程与商业拆解。\n",
    ]

    for idx, item in enumerate(top_items, 1):
        print(f"🔍 Agent B 正在深度拆解 ({idx}/{len(top_items)}): {item['title']}...")
        page_text = fetch_page_context(item["url"])
        full_context = f"来源: {item['source']}\n简介: {item['description']}\n网页/README正文: {page_text}"
        try:
            deep_card = generate_deep_dive(item["title"], item["url"], full_context)
            report_lines.append(deep_card)
            report_lines.append("\n---\n")
            if idx < len(top_items):
                time.sleep(3.0)
        except Exception as e:
            print(f"[Warn] Agent B 拆解失败 {item['title']}: {e}")

    os.makedirs("output", exist_ok=True)
    output_file = os.path.join("output", f"{date_str}.md")
    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    print(f"✅ 今日情报简报已生成: {output_file}")

    # 4. 生成分发稿并推送到飞书
    time.sleep(2.0)
    run_social_step(date_str)

if __name__ == "__main__":
    run()