import json
import os
from openai import OpenAI
from src.prompts import AGENT_A_FILTER_SYSTEM, AGENT_B_ANALYST_SYSTEM

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL", "https://groq.com"),
)
MODEL_NAME = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")


def evaluate_item(title: str, description: str, readme_snippet: str) -> dict:
    """Agent A: 低成本快速打分过滤"""
    user_content = f"标题: {title}\n简介: {description}\n内容摘录: {readme_snippet[:1500]}"
    resp = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": AGENT_A_FILTER_SYSTEM},
            {"role": "user", "content": user_content},
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
    )
    return json.loads(resp.choices[0].message.content)


def generate_deep_dive(title: str, url: str, full_context: str) -> str:
    """Agent B: 对高分项目进行技术与独立开发商业拆解"""
    user_content = f"名称: {title}\n链接: {url}\n详细资料:\n{full_context[:6000]}"
    resp = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": AGENT_B_ANALYST_SYSTEM},
            {"role": "user", "content": user_content},
        ],
        temperature=0.5,
    )
    return resp.choices[0].message.content
