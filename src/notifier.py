import os
import re
import httpx

def send_feishu_notify(date_str: str, titles: list[str], x_thread: str):
    """通过飞书自定义机器人发送每日情报交互式卡片"""
    webhook_url = (os.getenv("FEISHU_WEBHOOK_URL") or "").strip()
    if not webhook_url:
        print("ℹ️ 未配置 FEISHU_WEBHOOK_URL，跳过飞书推送。")
        return

    gh_user = os.getenv("GITHUB_REPOSITORY_OWNER", "zerokkcoder")
    repo_name = os.getenv("GITHUB_REPOSITORY", "zerokkcoder/im-indie-radar").split("/")[-1]
    pages_host = f"{gh_user}.github" + "." + "io"
    workbench_url = f"https://{pages_host}/{repo_name}/output/social/{date_str}_wechat.html"

    titles_text = "\n".join([f"• {t}" for t in titles]) if titles else "• （暂无备选标题）"

    # 将推文串中的 --- 替换为清晰的视觉分隔线与双空行，防止飞书 lark_md 粘连
    if x_thread:
        x_formatted = re.sub(r"\s*-{3,}\s*", "\n\n━━━━━━━━━━\n\n", x_thread.strip())
        x_preview = x_formatted[:2200]
    else:
        x_preview = "（今日暂无 X 推文）"

    # 飞书交互式消息卡片（莫奈金黄主题色）
    card_payload = {
        "msg_type": "interactive",
        "card": {
            "header": {
                "template": "yellow",
                "title": {
                    "tag": "plain_text",
                    "content": f"🛰️ AI 开源与独立开发雷达 ({date_str})"
                }
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**📌 今日公众号备选标题**\n{titles_text}"
                    }
                },
                {"tag": "hr"},
                {
                    "tag": "action",
                    "actions": [
                        {
                            "tag": "button",
                            "text": {
                                "tag": "plain_text",
                                "content": "✨ 打开莫奈黄公众号工作台（一键复制）"
                            },
                            "type": "primary",
                            "url": workbench_url
                        }
                    ]
                },
                {"tag": "hr"},
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**🐦 今日中文 X (Twitter) 推文串**\n\n{x_preview}"
                    }
                }
            ]
        }
    }

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(webhook_url, json=card_payload).json()
            if resp.get("code") == 0 or resp.get("StatusCode") == 0:
                print("📲 飞书卡片推送成功！")
            else:
                print(f"[Warn] 飞书推送返回异常: {resp}")
    except Exception as e:
        print(f"[Warn] 飞书推送请求失败: {e}")
