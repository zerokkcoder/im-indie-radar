import json
import os
import time
from openai import OpenAI
from src.prompts import AGENT_A_BATCH_SYSTEM, AGENT_B_ANALYST_SYSTEM, AGENT_C_SOCIAL_SYSTEM


def get_client() -> OpenAI:
    api_key = (os.getenv("LLM_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("未检测到 LLM_API_KEY！请检查 GitHub Repository Secrets 配置。")
    default_url = "https://" + "generativelanguage" + "." + "googleapis" + "." + "com" + "/v1beta/openai/"
    base_url = (os.getenv("LLM_BASE_URL") or default_url).strip()
    return OpenAI(api_key=api_key, base_url=base_url, timeout=45.0, max_retries=0)


def get_candidate_models() -> list[str]:
    primary = (os.getenv("LLM_MODEL") or "gemini-2.5-flash").strip()
    # 主模型遇 503 拥堵时，自动降级尝试同免费池的轻量模型
    fallbacks = ["gemini-2.5-flash-lite", "gemini-2.5-flash"]
    models = [primary]
    for m in fallbacks:
        if m not in models:
            models.append(m)
    return models


def _call_with_fallback(messages: list[dict], temperature: float, json_mode: bool = False) -> str:
    """统一封装：遇 503/429 自动等待并切换备选模型，彻底解决免费层偶发拥堵"""
    client = get_client()
    models = get_candidate_models()
    last_err = None

    for model_name in models:
        for attempt in range(3):
            try:
                kwargs = {
                    "model": model_name,
                    "messages": messages,
                    "temperature": temperature,
                }
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}
                resp = client.chat.completions.create(**kwargs)
                return resp.choices[0].message.content
            except Exception as e:
                last_err = e
                wait_sec = 8 * (attempt + 1)
                print(f"  [Retry] 模型 {model_name} 第 {attempt + 1} 次请求异常({e})，等待 {wait_sec} 秒...")
                time.sleep(wait_sec)
        print(f"  [Fallback] 模型 {model_name} 连续不可用，自动切换下一个备选模型...")

    raise RuntimeError(f"所有备选模型均调用失败，最后错误: {last_err}")


def evaluate_items_batch(items: list[dict]) -> dict[str, dict]:
    """Agent A: 一次性批量对所有候选项目打分"""
    if not items:
        return {}
    payload = [
        {"id": it["id"], "title": it["title"], "description": it["description"][:400]}
        for it in items
    ]
    raw_text = _call_with_fallback(
        messages=[
            {"role": "system", "content": AGENT_A_BATCH_SYSTEM},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        temperature=0.2,
        json_mode=True,
    )
    data = json.loads(raw_text)
    return {row["id"]: row for row in data.get("results", []) if "id" in row}


def generate_deep_dive(title: str, url: str, full_context: str) -> str:
    """Agent B: 对高分项目深度拆解"""
    user_content = f"名称: {title}\n链接: {url}\n详细资料:\n{full_context[:5000]}"
    return _call_with_fallback(
        messages=[
            {"role": "system", "content": AGENT_B_ANALYST_SYSTEM},
            {"role": "user", "content": user_content},
        ],
        temperature=0.5,
        json_mode=False,
    )

def generate_social_posts(daily_report_md: str) -> dict:
    """Agent C: 将每日技术简报改写为公众号（标题+正文分离）与中文 X Thread"""
    raw_output = _call_with_fallback(
        messages=[
            {"role": "system", "content": AGENT_C_SOCIAL_SYSTEM},
            {"role": "user", "content": f"以下是今日技术简报内容：\n\n{daily_report_md}"},
        ],
        temperature=0.65,
        json_mode=False,
    )

    titles = []
    wechat_post = ""
    x_thread = ""

    if "===WECHAT_TITLES_START===" in raw_output and "===WECHAT_TITLES_END===" in raw_output:
        raw_titles = raw_output.split("===WECHAT_TITLES_START===")[1].split("===WECHAT_TITLES_END===")[0].strip()
        titles = [line.strip().lstrip("-•123.、 ") for line in raw_titles.splitlines() if line.strip()]

    if "===WECHAT_START===" in raw_output and "===WECHAT_END===" in raw_output:
        wechat_post = raw_output.split("===WECHAT_START===")[1].split("===WECHAT_END===")[0].strip()

    if "===X_THREAD_START===" in raw_output and "===X_THREAD_END===" in raw_output:
        x_thread = raw_output.split("===X_THREAD_START===")[1].split("===X_THREAD_END===")[0].strip()

    return {
        "titles": titles,
        "wechat": wechat_post or raw_output,
        "x_thread": x_thread,
    }
