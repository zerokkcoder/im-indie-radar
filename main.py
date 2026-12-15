import os
import time
from datetime import datetime, timezone, timedelta
from src.db import init_db, is_processed, mark_processed
from src.fetcher import fetch_hn_top_ai_stories, fetch_github_trending, fetch_page_context
from src.agents import evaluate_item, generate_deep_dive


def get_beijing_date_str() -> str:
    tz_bj = timezone(timedelta(hours=8))
    return datetime.now(tz_bj).strftime("%Y-%m-%d")


def run():
    print("🚀 启动 AI 开源与独立开发情报雷达...")
    init_db()

    # 1. 聚合多源情报
    raw_items = fetch_github_trending() + fetch_hn_top_ai_stories(limit=40)
    print(f"📡 初筛获取 {len(raw_items)} 条候选情报")

    candidates = []
    for item in raw_items:
        if is_processed(item["id"]):
            continue
        try:
            # 2. Agent A 快速评分过滤
            eval_res = evaluate_item(item["title"], item["description"], item["description"])
            score = int(eval_res.get("score", 0))
            mark_processed(item["id"], item["title"], item["url"], score)
            print(f"  - [{score}分] {item['title']} -> {eval_res.get('one_line_reason', '')}")

            if eval_res.get("is_worth_deep_dive") and score >= 7:
                item["eval"] = eval_res
                candidates.append(item)
            time.sleep(1.5)  # 防止触发免费 API 速率限制（RPM）
        except Exception as e:
            print(f"[Warn] Agent A 评估跳过 {item['title']}: {e}")

    # 按评分从高到低排序，每天精选最多 5 条做深度拆解（控制 Token 消耗）
    candidates.sort(key=lambda x: x["eval"]["score"], reverse=True)
    top_items = candidates[:5]

    if not top_items:
        print("📭 今日暂无达到 7 分以上的新增高价值项目。")
        return

    # 3. Agent B 深度拆解并生成 Markdown 日报
    date_str = get_beijing_date_str()
    report_lines = [
        f"# 🛰️ AI 开源与独立开发情报雷达 ({date_str})",
        f"> 今日共扫描 {len(raw_items)} 条海外动态，精选出 **{len(top_items)}** 个高价值项目进行工程与商业拆解。\n",
    ]

    for idx, item in enumerate(top_items, 1):
        print(f"🔍 Agent B 正在深度拆解 ({idx}/{len(top_items)}): {item['title']}...")
        page_text = fetch_page_context(item["url"])
        full_context = f"来源: {item['source']}\n简介: {item['description']}\n网页/README正文: {page_text}"
        try:
            deep_card = generate_deep_dive(item["title"], item["url"], full_context)
            report_lines.append(deep_card)
            report_lines.append("\n---\n")
            time.sleep(2.0)
        except Exception as e:
            print(f"[Warn] Agent B 拆解失败 {item['title']}: {e}")

    os.makedirs("output", exist_ok=True)
    output_file = os.path.join("output", f"{date_str}.md")
    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    print(f"✅ 今日情报简报已生成: {output_file}")


if __name__ == "__main__":
    run()
