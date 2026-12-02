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


class LLMAnswerSentence(BaseModel):
    """페르소나 답변 문장. 'none'은 카드가 없는 프로필 항목(이름·나이·거주 국가·LG 미사용·성격) 전용이다. 'external'은 외부 탐색 자료가 주어졌을 때만 쓰며, 서버가 E-번호를 검증한다."""

    text: str
    label: Literal["research", "ai_estimate", "insufficient", "external", "none"]
    source_ids: list[str]


class LLMGuide(BaseModel):
    topic: str
    why_no_evidence: str
    supplements: list[str]
    interview_questions: list[str]
    survey_questions: list[str]
    existing_materials: list[str]


class LLMIdentify(BaseModel):
    is_product: bool
    guess: str
    confidence: Literal["높음", "중간", "낮음"]
    evidence: str  # 이렇게 판독한 근거(보이는 로고·글자·디자인)
    visible: list[str]
    alternatives: list[str]
    note: str
    # 이미지에 글자로 적혀 있는 사양만 (없으면 빈 문자열)
    spec_weight: str
    spec_price: str
    spec_gpu: str
    spec_screen: str
    spec_battery: str


SpecKey = Literal["weight", "price", "gpu", "screen", "battery"]


class LLMSpecField(BaseModel):
    key: SpecKey
    value: str
    source_ids: list[str]  # 이 값을 뒷받침하는 E-번호


class LLMSpecs(BaseModel):
    match_status: Literal["matched", "ambiguous", "not_found"]
    matched_product: str  # 검색으로 확인한 정확한 제품명(연식·모델 번호)
    fields: list[LLMSpecField]
    note: str  # 구성·지역·시점에 따라 달라지는 점


class LLMConceptEval(BaseModel):
    concept_no: int  # 1부터
    first_reaction: LLMSentence
    likes: list[LLMSentence]
    concerns: list[LLMSentence]
    intent: Literal["살 것 같다", "고민된다", "안 살 것 같다"]
    conditions: list[LLMSentence]


class LLMCompare(BaseModel):
    evaluations: list[LLMConceptEval]
    choice_no: int  # 고른 컨셉 번호(1부터). 어느 것도 고르지 않으면 0
    choice_reason: list[LLMSentence]
    unknowns: list[str]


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


class LLMReviewItem(BaseModel):
    quote: str  # 기획안 원문 그대로
    assumption: str
    verdict: Literal["match", "conflict", "no_evidence", "out_of_scope"]
    view: list[LLMSentence]
    todo: str
    ask: str
    prev_no: int  # 재검토 때 같은 가정인 이전 항목 번호, 새 항목이면 0


class LLMPrevStatus(BaseModel):
    no: int
    status: Literal["resolved", "unresolved", "dropped"]
    note: str


class LLMReview(BaseModel):
    target_fit: Literal["fit", "partial", "mismatch", "unclear"]
    target_note: LLMSentence
    summary: str
    items: list[LLMReviewItem]
    missing_info: list[str]
    prev_status: list[LLMPrevStatus]


class LLMOutput(BaseModel):
    kind: Literal["answered", "unknown"]
    conclusion: LLMAnswerSentence
    reasons: list[LLMAnswerSentence]
    purchase_conditions: list[LLMAnswerSentence]
    why_reaction: str
    unconfirmed: str
    followups: list[str]
    guide: Optional[LLMGuide]
