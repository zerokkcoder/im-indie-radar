import json
import os
import time
from openai import OpenAI
from src.prompts import AGENT_A_BATCH_SYSTEM, AGENT_B_ANALYST_SYSTEM

def get_client() -> OpenAI:
    api_key = (os.getenv("LLM_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("未检测到 LLM_API_KEY！请检查 GitHub Repository Secrets 配置。")
    default_url = "https://" + "generativelanguage" + "." + "googleapis" + "." + "com" + "/v1beta/openai/"
    base_url = (os.getenv("LLM_BASE_URL") or default_url).strip()
    return OpenAI(api_key=api_key, base_url=base_url, timeout=45.0, max_retries=2)

def get_model_name() -> str:
    return (os.getenv("LLM_MODEL") or "gemini-2.5-flash").strip()

def evaluate_items_batch(items: list[dict]) -> dict[str, dict]:
    """Agent A: 一次性批量对所有候选项目打分，仅消耗 1 次 API 请求"""
    if not items:
        return {}
    client = get_client()
    payload = [
        {"id": it["id"], "title": it["title"], "description": it["description"][:400]}
        for it in items
    ]
    resp = client.chat.completions.create(
        model=get_model_name(),
        messages=[
            {"role": "system", "content": AGENT_A_BATCH_SYSTEM},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
    )
    data = json.loads(resp.choices[0].message.content)
    return {row["id"]: row for row in data.get("results", []) if "id" in row}

def generate_deep_dive(title: str, url: str, full_context: str) -> str:
    """Agent B: 对高分项目深度拆解（带 429/503 自动等待重试）"""
    client = get_client()
    user_content = f"名称: {title}\n链接: {url}\n详细资料:\n{full_context[:5000]}"
    for attempt in range(3):
        try:
            resp = client.chat.completions.create(
                model=get_model_name(),
                messages=[
                    {"role": "system", "content": AGENT_B_ANALYST_SYSTEM},
                    {"role": "user", "content": user_content},
                ],
                temperature=0.5,
            )
            return resp.choices[0].message.content
        except Exception as e:
            if attempt < 2:
                print(f"  [Retry] 遇到限流或超时({e})，等待 15 秒后重试...")
                time.sleep(15)
            else:
                raise
