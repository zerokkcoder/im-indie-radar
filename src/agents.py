import json
import os
import re
import time
from typing import Annotated, ClassVar, Literal

from openai import APIConnectionError, APIStatusError, OpenAI
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from src.config import options
from src.prompts import AGENT_A_BATCH_SYSTEM, AGENT_B_ANALYST_SYSTEM, AGENT_C_SOCIAL_SYSTEM

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Rating = Annotated[int, Field(strict=True, ge=1, le=10)]


class Evaluation(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(strict=True)
    id: Text
    business: Rating
    innovation: Rating
    feasibility: Rating
    reach: Rating
    demand: Rating
    category: Literal["AI 工具", "开发工具", "独立产品", "需求线索", "其他"]
    topic: Text
    reason: Text
    worth: bool


class Analysis(BaseModel):
    quote: Annotated[Text, Field(min_length=8, max_length=180)]
    summary: Text
    approach: Text
    need: Text
    experiment: Text
    difficulty: Literal["低", "中", "高"]
    angle: Text


class Headline(BaseModel):
    title: Annotated[Text, Field(max_length=22)]
    reason: Text


class Idea(BaseModel):
    id: Text
    tip: Text


class Editorial(BaseModel):
    titles: list[Headline] = Field(min_length=3, max_length=3)
    ideas: list[Idea]


def get_candidate_models():
    primary = (os.getenv("LLM_MODEL") or "gemini-2.5-flash").strip()
    fallbacks = options("LLM_FALLBACK_MODELS")
    if not fallbacks and primary.startswith("gemini-") and (
        not os.getenv("LLM_BASE_URL") or "generativelanguage.googleapis.com" in os.environ["LLM_BASE_URL"]
    ):
        fallbacks = ["gemini-2.5-flash-lite", "gemini-2.5-flash"]
    return list(dict.fromkeys([primary, *fallbacks]))


def _backoff_seconds(attempt: int) -> float:
    """Exponential backoff: 2s, 4s, 8s for attempts 0, 1, 2."""
    return (2.0, 4.0, 8.0)[attempt]


def request_json(system: str, payload: object, temperature: float):
    key = os.getenv("LLM_API_KEY", "").strip()
    if not key:
        raise ValueError("缺少 LLM_API_KEY")
    base = os.getenv("LLM_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/openai/"
    models = get_candidate_models()
    with OpenAI(api_key=key, base_url=base, timeout=40, max_retries=0) as client:
        for index, model in enumerate(models):
            for attempt in range(3):
                start = time.monotonic()
                try:
                    result = client.chat.completions.create(
                        model=model, temperature=temperature, response_format={"type": "json_object"},
                        messages=[{"role": "system", "content": system},
                                  {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}])
                    tokens = getattr(result.usage, "total_tokens", None)
                    print(f"[LLM] {model} {time.monotonic()-start:.1f}s tokens={tokens}")
                    return json.loads(result.choices[0].message.content or "")
                except (APIConnectionError, APIStatusError) as exc:
                    code = getattr(exc, "status_code", None)
                    print(f"[LLM] {model} {time.monotonic()-start:.1f}s {code or type(exc).__name__}")
                    if code is not None and code not in (408, 429) and code < 500:
                        raise
                    if attempt < 2:
                        time.sleep(_backoff_seconds(attempt))
                    elif index == len(models) - 1:
                        raise
                except json.JSONDecodeError:
                    print(f"[LLM] {model} {time.monotonic()-start:.1f}s 响应不是合法 JSON，重试")
                    if attempt < 2:
                        time.sleep(_backoff_seconds(attempt))
                    elif index == len(models) - 1:
                        raise
    raise RuntimeError("没有可用的 LLM 模型")


def evaluate_items_batch(items):
    payload = [dict(id=i["id"], title=i["title"], description=i["description"][:400]) for i in items]
    raw = request_json(AGENT_A_BATCH_SYSTEM, payload, 0.2)
    allowed = {i["id"] for i in items}
    results = {}
    for row in raw["results"]:
        try:
            evaluation = Evaluation.model_validate(row)
        except ValueError:
            continue
        if evaluation.id in allowed:
            results[evaluation.id] = evaluation.model_dump()
    return results


def generate_deep_dive(item, grade, text):
    raw = request_json(AGENT_B_ANALYST_SYSTEM, dict(title=item["title"], grade=grade, text=text), 0.3)
    analysis = Analysis.model_validate(raw)
    if " ".join(analysis.quote.split()) not in " ".join(text.split()):
        raise ValueError("引用与原文不匹配")
    if grade != "C":
        numbers = r"\d+(?:\.\d+)?%?"
        supported = set(re.findall(numbers, text + " " + item["title"]))
        if set(re.findall(numbers, analysis.summary)) - supported:
            raise ValueError("摘要出现来源未提到的数字")
    return analysis.model_dump()


def generate_social_posts(cards):
    editorial = Editorial.model_validate(request_json(AGENT_C_SOCIAL_SYSTEM, cards, 0.5))
    if {i.id for i in editorial.ideas} != {c["id"] for c in cards}:
        raise ValueError("编辑建议缺少项目")
    return editorial.model_dump()
