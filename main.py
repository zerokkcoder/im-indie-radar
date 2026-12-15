import os
import time
from datetime import datetime, timezone, timedelta
from src.db import init_db, is_processed, mark_processed
from src.fetcher import fetch_hn_top_ai_stories, fetch_github_trending, fetch_page_context
from src.agents import evaluate_items_batch, generate_deep_dive, generate_social_posts

def get_beijing_date_str() -> str:
    tz_bj = timezone(timedelta(hours=8))
    return datetime.now(tz_bj).strftime("%Y-%m-%d")

def run():
    print("🚀 启动 AI 开源与独立开发情报雷达...")
    init_db()

    raw_items = fetch_github_trending() + fetch_hn_top_ai_stories(limit=40)
    unprocessed = [it for it in raw_items if not is_processed(it["id"])]
    print(f"📡 初筛获取 {len(raw_items)} 条候选，其中新增未处理 {len(unprocessed)} 条")

    if not unprocessed:
        print("📭 暂无新增项目需要处理。")
        return

    # 1. Agent A 批量一次打分（仅 1 次 API 调用，彻底避免 429）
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
        print("📭 今日暂无达到 7 分以上的新增高价值项目。")
        return

    # 2. Agent B 逐个深度拆解（每次间隔 6 秒，严格遵守免费层 RPM 限制）
    date_str = get_beijing_date_str()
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
                time.sleep(6.0)
        except Exception as e:
            print(f"[Warn] Agent B 拆解失败 {item['title']}: {e}")

    os.makedirs("output", exist_ok=True)
    output_file = os.path.join("output", f"{date_str}.md")
    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    print(f"✅ 今日情报简报已生成: {output_file}")

    # 3. Agent C 自动生成公众号与 X 分发成品
    print("✍️ Agent C 正在生成公众号长文与 X Thread 推文串...")
    time.sleep(3.0)
    try:
        social_res = generate_social_posts(daily_report_content)
        social_dir = os.path.join("output", "social")
        os.makedirs(social_dir, exist_ok=True)

        wechat_file = os.path.join(social_dir, f"{date_str}_wechat.md")
        with open(wechat_file, "w", encoding="utf-8") as f:
            f.write(social_res["wechat"])

        if social_res["x_thread"]:
            x_file = os.path.join(social_dir, f"{date_str}_x_thread.md")
            with open(x_file, "w", encoding="utf-8") as f:
                f.write(social_res["x_thread"])

        print(f"🎉 自媒体分发稿已就绪: {social_dir}/")
    except Exception as e:
        print(f"[Warn] Agent C 生成分发稿失败: {e}")

if __name__ == "__main__":
    run()