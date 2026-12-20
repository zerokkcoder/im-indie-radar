import json
import os
import re
import time
from typing import Annotated, ClassVar, Literal

from openai import APIConnectionError, APIStatusError, OpenAI
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from src.config import options
from src.prompts import AGENT_A_BATCH_SYSTEM, AGENT_B_ANALYST_SYSTEM, AGENT_B_GRADE_RULES

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Rating = Annotated[int, Field(strict=True, ge=1, le=10)]
NUMBERS = re.compile(r"\d+(?:\.\d+)?%?")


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


class Evidence(BaseModel):
    """Fields every evidence tier can support, however thin the source is."""
    model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid")
    quote: Annotated[Text, Field(min_length=8, max_length=180)]
    summary: Text
    headline: Annotated[Text, Field(max_length=22)]
    angle: Text


class AnalysisA(Evidence):
    approach: Text
    need: Text
    experiment: Text
    difficulty: Literal["低", "中", "高"]


class AnalysisB(Evidence):
    observation: Text


class AnalysisC(Evidence):
    pass


ANALYSIS_MODELS = {"A": AnalysisA, "B": AnalysisB, "C": AnalysisC}
Analysis = Evidence  # 兼容旧调用方；新版按 grade 从 ANALYSIS_MODELS 取具体类型。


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


def _signal_text(value: object) -> str:
    if isinstance(value, dict):
        return " ".join(_signal_text(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return " ".join(_signal_text(v) for v in value)
    return "" if value is None else str(value)


def generate_deep_dive(item, grade, text, signals=None):
    rules = AGENT_B_GRADE_RULES.get(grade)
    if not rules:
        raise ValueError(f"未知资料等级: {grade}")
    raw = request_json(
        AGENT_B_ANALYST_SYSTEM + rules,
        dict(title=item["title"], grade=grade, text=text, signals=signals or {}),
        0.3,
    )
    analysis = ANALYSIS_MODELS[grade].model_validate(raw)
    if " ".join(analysis.quote.split()) not in " ".join(text.split()):
        raise ValueError("引用与原文不匹配")
    supported = set(NUMBERS.findall(f"{text} {item['title']} {_signal_text(signals)}"))
    for value in analysis.model_dump().values():
        if isinstance(value, str) and set(NUMBERS.findall(value)) - supported:
            raise ValueError("输出出现来源未提到的数字")
    return analysis.model_dump()
