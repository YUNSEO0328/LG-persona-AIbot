"""API 요청·응답 형식.

답변은 '문장 단위'로 라벨(조사 / AI 추정 / 근거 부족)과 연결 자료 ID를 가집니다.
나중에 OpenAI 호출을 붙일 때도 이 형식으로 결과를 받아 화면에 그대로 그립니다.
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

# 문장 라벨: research = 조사, ai_estimate = AI 추정, insufficient = 근거 부족
Label = Literal["research", "ai_estimate", "insufficient"]

# 고객군: lg_buyer = LG 구매자, other_brand_buyer = 타사 구매자, general = 제품 무관·일반
CustomerGroup = Literal["lg_buyer", "other_brand_buyer", "general"]

# 근거 등급: A 원문 직접 확인 / B 원문 미재확인 / C 참고(스니펫·2차 인용)
Grade = Literal["A", "B", "C"]


class HistoryTurn(BaseModel):
    """이전 대화 한 턴(질문과 페르소나 답변 텍스트). 이어지는 질문의 맥락으로만 씁니다."""

    question: str = Field(max_length=2000)
    answer: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(max_length=2000)
    scenario_id: Optional[str] = None
    history: list[HistoryTurn] = Field(default_factory=list, max_length=6)

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("질문을 입력해 주세요.")
        return value


class Sentence(BaseModel):
    id: str
    text: str
    label: Label
    source_ids: list[str] = []


class Source(BaseModel):
    id: str
    title: str
    kind: str  # 조사 / 후기 등 자료 종류 표시
    nature: str  # 자료 성격
    quote: str  # 이 자료와 연결된 문장(인용문)
    quote_label: str = ""  # 인용문 종류 표시 (예: 인터뷰 원문, 팀 정리 요약)
    source_meta: str  # 출처 유형 · 조사 기간 · 표본
    summary: str  # 원문 요약
    original_url: Optional[str] = None  # 원문 열기 링크(없으면 '링크 미등록')
    customer_group: CustomerGroup
    grade: Grade


class EvidenceMix(BaseModel):
    lg_buyer: int = 0
    other_brand_buyer: int = 0
    general: int = 0


class Gaps(BaseModel):
    unconfirmed: str  # 확인되지 않은 부분
    mix: EvidenceMix
    bias_notice: Optional[str] = None  # 특정 고객군 편중 안내


class CardSummary(BaseModel):
    source_count: int
    answered_topics: list[str]
    unanswered_topics: list[str]
    minority_opinion: Optional[str] = None


class Analysis(BaseModel):
    question: str
    reading_guide: str
    why_reaction: str
    sources: list[Source]
    gaps: Gaps
    card_summary: CardSummary
    followups: list[str]  # 후속 조사 질문 후보 (AI 추정, 담당자 확인 필요)
    fixed_notice: str


class ResearchGuide(BaseModel):
    """근거가 없을 때 '조사 방법 안내' 창에 표시하는 내용. 페르소나 발언이 아닌 Bot 안내."""

    topic: str
    why_no_evidence: str
    supplements: list[str]
    interview_questions: list[str]
    survey_questions: list[str]
    existing_materials: list[str]


class ExternalSource(BaseModel):
    """웹 검색으로 찾은 외부 자료. 지식베이스(조사 근거)가 아니며 원문 확인 전 상태입니다."""

    id: str  # E-1, E-2 ...
    title: str
    url: str
    domain: str
    snippet: str  # 이 출처가 뒷받침하는 AI 요약 문장 (원문 인용이 아님)


class ExternalSearch(BaseModel):
    status: Literal["ok", "failed"]
    summary: str = ""  # AI가 웹 검색 결과를 요약한 내용 (원문 확인 전)
    queries: list[str] = []
    sources: list[ExternalSource] = []
    error: Optional[str] = None


class Answer(BaseModel):
    id: str
    kind: Literal["answered", "unknown"]
    is_sample: bool
    persona_name: str
    tags: list[str]
    conclusion: Sentence
    reasons: list[Sentence]
    purchase_conditions: list[Sentence]
    analysis: Analysis
    guide: Optional[ResearchGuide] = None
    external: Optional[ExternalSearch] = None
    disclaimer: str


class ReportSentence(BaseModel):
    text: str = Field(max_length=2000)
    label: Label
    source_ids: list[str] = Field(default_factory=list, max_length=20)


class ReportTurn(BaseModel):
    question: str = Field(max_length=2000)
    sentences: list[ReportSentence] = Field(max_length=12)


class ReportRequest(BaseModel):
    """대화 기록을 목표에 맞춰 인사이트 문서로 정리해 달라는 요청."""

    goal: str = Field(max_length=500)
    turns: list[ReportTurn] = Field(min_length=1, max_length=30)

    @field_validator("goal")
    @classmethod
    def goal_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("분석 목표를 입력해 주세요.")
        return value


class ReportInsight(BaseModel):
    title: str
    body: str
    label: Label
    source_ids: list[str] = []
    turn_refs: list[int] = []  # 근거가 된 대화 번호(1부터)


class ReportResponse(BaseModel):
    goal: str
    headline: str
    insights: list[ReportInsight]
    unconfirmed: list[str]
    followups: list[str]
    sources: list[Source]
    turn_count: int
    downgraded: int = 0
    is_sample: bool = False
    notice: str


IntentLabel = Literal["살 것 같다", "고민된다", "안 살 것 같다"]


class ConceptInput(BaseModel):
    """비교할 제품 컨셉 하나. 이름 외에 최소 한 항목은 있어야 한다."""

    name: str = Field(max_length=30)
    weight_kg: Optional[float] = Field(default=None, ge=0.5, le=6)
    price_usd: Optional[int] = Field(default=None, ge=200, le=8000)
    gpu: str = Field(default="", max_length=40)
    screen: str = Field(default="", max_length=40)
    battery: str = Field(default="", max_length=40)
    notes: str = Field(default="", max_length=200)

    @field_validator("name", "gpu", "screen", "battery", "notes")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value:
            raise ValueError("컨셉 이름을 입력해 주세요.")
        return value

    def has_spec(self) -> bool:
        return any([self.weight_kg, self.price_usd, self.gpu, self.screen, self.battery, self.notes])

    def describe(self) -> str:
        parts = []
        if self.weight_kg:
            parts.append(f"무게 {self.weight_kg:g}kg")
        if self.price_usd:
            parts.append(f"가격 {self.price_usd:,}달러")
        for k, v in (("그래픽", self.gpu), ("화면", self.screen), ("배터리", self.battery)):
            if v:
                parts.append(f"{k} {v}")
        if self.notes:
            parts.append(f"특징: {self.notes}")
        return " / ".join(parts)


class CompareRequest(BaseModel):
    concepts: list[ConceptInput] = Field(min_length=2, max_length=3)

    @field_validator("concepts")
    @classmethod
    def check_concepts(cls, value: list) -> list:
        names = [c.name for c in value]
        if len(set(names)) != len(names):
            raise ValueError("컨셉 이름이 서로 달라야 합니다.")
        for c in value:
            if not c.has_spec():
                raise ValueError(f"'{c.name}'에 무게·가격·사양·특징 중 하나 이상을 입력해 주세요.")
        return value


class ConceptEval(BaseModel):
    name: str
    summary: str  # 입력한 사양 요약
    first_reaction: Sentence
    likes: list[Sentence]
    concerns: list[Sentence]
    intent: IntentLabel
    conditions: list[Sentence]


class CompareResponse(BaseModel):
    evals: list[ConceptEval]
    choice: Optional[int] = None  # 고른 컨셉 번호(0부터). 고르지 않으면 None
    choice_reason: list[Sentence]
    unknowns: list[str]
    sources: list[Source]
    downgraded: int = 0
    is_sample: bool = False
    notice: str


class ProfileResponse(BaseModel):
    """페르소나 프로필 상세 화면용. profile은 knowledge/profile.json 그대로, sources는 프로필이 참조하는 근거 자료."""

    available: bool
    profile: Optional[dict] = None
    sources: dict[str, Source] = {}
    evidence_mix: dict[str, int] = {}  # 카드 종류별 개수 (인터뷰, 공개 조사 등)


class Scenario(BaseModel):
    id: str
    label: str
    questions: list[str]


class AppConfig(BaseModel):
    mode: str
    external_search: bool = False
    persona_name: str
    mode_label: str
    banner_strong: str
    banner_rest: str
    demo_note_title: str
    demo_note_body: str
    persona_caption: str
    persona_badge: str = "타깃 페르소나 · 초안"
    persona_quote: str = ""  # 헤더에 표시할 실제 인터뷰 발언(없으면 기본 자리표시 문구)
    scenario_caption: str
    default_questions: list[str]
    scenarios: list[Scenario]
