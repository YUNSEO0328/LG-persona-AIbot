"""모델이 반환해야 하는 JSON 형식 (OpenAI 구조화 출력용).

화면용 Answer(schemas.py)와 분리했습니다. 모델 출력은 그대로 믿지 않고,
openai_provider.py의 검증(guard)을 거친 뒤 Answer로 변환합니다.
"""
from typing import Literal, Optional

from pydantic import BaseModel

Label = Literal["research", "ai_estimate", "insufficient"]


class LLMSentence(BaseModel):
    text: str
    label: Label
    source_ids: list[str]


class LLMGuide(BaseModel):
    topic: str
    why_no_evidence: str
    supplements: list[str]
    interview_questions: list[str]
    survey_questions: list[str]
    existing_materials: list[str]


class LLMReportInsight(BaseModel):
    title: str
    body: str
    label: Label
    source_ids: list[str]
    turn_refs: list[int]


class LLMReport(BaseModel):
    headline: str
    insights: list[LLMReportInsight]
    unconfirmed: list[str]
    followups: list[str]


class LLMOutput(BaseModel):
    kind: Literal["answered", "unknown"]
    conclusion: LLMSentence
    reasons: list[LLMSentence]
    purchase_conditions: list[LLMSentence]
    why_reaction: str
    unconfirmed: str
    followups: list[str]
    guide: Optional[LLMGuide]
