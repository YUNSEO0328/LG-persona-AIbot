"""API 요청·응답 형식.

답변은 '문장 단위'로 라벨(조사 / AI 추정 / 근거 부족)과 연결 자료 ID를 가집니다.
나중에 OpenAI 호출을 붙일 때도 이 형식으로 결과를 받아 화면에 그대로 그립니다.
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

# 문장 라벨: research = 조사, ai_estimate = AI 추정, insufficient = 근거 부족
Label = Literal["research", "ai_estimate", "insufficient"]
AnswerLabel = Literal["research", "ai_estimate", "insufficient", "external", "none"]  # 답변 문장용(외부 탐색 포함, none = 카드 없는 프로필 항목이라 라벨 없음)

# 고객군: lg_buyer = LG 구매자, other_brand_buyer = 타사 구매자, general = 제품 무관·일반
CustomerGroup = Literal["lg_buyer", "other_brand_buyer", "general"]

# 근거 등급: A 원문 직접 확인 / B 원문 미재확인 / C 참고(스니펫·2차 인용)
Grade = Literal["A", "B", "C"]


class HistoryTurn(BaseModel):
    """이전 대화 한 턴(질문과 페르소나 답변 텍스트). 이어지는 질문의 맥락으로만 씁니다."""

    question: str = Field(max_length=2000)
    answer: str = Field(max_length=4000)


ATTACH_TYPES = {
    "application/pdf": "pdf",
    "image/png": "image",
    "image/jpeg": "image",
    "image/webp": "image",
    "text/plain": "text",
}
ATTACH_MAX_BYTES = 5 * 1024 * 1024


SPEC_LABELS = {"weight": "무게", "price": "가격", "gpu": "그래픽", "screen": "화면", "battery": "배터리"}


class AttachSpec(BaseModel):
    """사진 속 제품의 사양 한 항목. origin: photo = 사진에서 읽음, web = 웹 검색(원문 확인 전), manual = 질문자가 직접 입력."""

    key: Literal["weight", "price", "gpu", "screen", "battery"]
    value: str = Field(max_length=60)
    origin: Literal["photo", "web", "manual"] = "manual"

    @field_validator("value")
    @classmethod
    def strip_value(cls, value: str) -> str:
        return value.strip()


class Attachment(BaseModel):
    """질문과 함께 보여 주는 참고 자료 1개 (타사 스펙 시트·제품 이미지 등). 근거 카드가 아니다."""

    name: str = Field(max_length=120)
    mime: str
    data_b64: str = Field(max_length=7_200_000)  # base64 (원본 5MB 이하)
    purpose: Literal["reference", "competitor"] = "reference"
    material_type: Literal["spec_sheet", "product_photo", "product_page", "review", "other"] = "other"
    # 모든 첨부 형식의 제품 정보. confirmed = 질문자가 확인·입력, ai_guess = AI 추정(미확인), none = 모름
    product_name: str = Field(default="", max_length=80)
    product_status: Literal["confirmed", "ai_guess", "none"] = "none"
    product_confidence: str = Field(default="", max_length=10)
    visible: list[str] = Field(default_factory=list, max_length=8)
    specs: list[AttachSpec] = Field(default_factory=list, max_length=5)

    @field_validator("product_name")
    @classmethod
    def strip_product(cls, value: str) -> str:
        return value.strip()

    @field_validator("visible")
    @classmethod
    def clip_visible(cls, value: list) -> list:
        return [str(v).strip()[:60] for v in value if str(v).strip()][:8]

    @field_validator("mime")
    @classmethod
    def mime_allowed(cls, value: str) -> str:
        value = value.strip().lower()
        if value == "image/jpg":
            value = "image/jpeg"
        if value not in ATTACH_TYPES:
            raise ValueError("PDF, PNG, JPG, WEBP, TXT 파일만 올릴 수 있습니다.")
        return value

    def raw(self) -> bytes:
        import base64, binascii

        try:
            data = base64.b64decode(self.data_b64, validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("파일을 읽지 못했습니다. 다시 올려 주세요.")
        if not data:
            raise ValueError("빈 파일입니다.")
        if len(data) > ATTACH_MAX_BYTES:
            raise ValueError("파일은 5MB 이하만 올릴 수 있습니다.")
        kind = ATTACH_TYPES[self.mime]
        sig_ok = {
            "application/pdf": data[:5] == b"%PDF-",
            "image/png": data[:8] == b"\x89PNG\r\n\x1a\n",
            "image/jpeg": data[:3] == b"\xff\xd8\xff",
            "image/webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP",
        }.get(self.mime, True)
        if not sig_ok:
            raise ValueError("파일 형식이 확장자와 맞지 않습니다.")
        if kind == "text":
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                raise ValueError("텍스트 파일은 UTF-8 형식만 읽을 수 있습니다.")
        return data

    @property
    def kind(self) -> str:
        return ATTACH_TYPES[self.mime]


class IdentifyRequest(BaseModel):
    """사진 속 제품 식별 요청. 페르소나 답변이 아니라 Bot의 판독 단계다."""

    attachment: Attachment

    @model_validator(mode="after")
    def check_image(self):
        self.attachment.raw()
        if self.attachment.kind != "image":
            raise ValueError("제품 식별은 이미지(PNG·JPG·WEBP)만 할 수 있습니다.")
        return self


class IdentifyResponse(BaseModel):
    is_product: bool
    guess: str  # 가장 가능성 높은 제품명(확실하지 않으면 시리즈 수준)
    confidence: Literal["높음", "중간", "낮음"]
    evidence: str = ""  # 이렇게 판독한 근거
    visible: list[str]  # 사진에서 직접 보이는 특징만
    alternatives: list[str]
    note: str
    specs: dict[str, str] = {}  # 사진에 글자로 적힌 사양 (weight/price/gpu/screen/battery)
    is_sample: bool = False


class ChatRequest(BaseModel):
    message: str = Field(max_length=2000)
    scenario_id: Optional[str] = None
    history: list[HistoryTurn] = Field(default_factory=list, max_length=6)
    attachment: Optional[Attachment] = None

    @model_validator(mode="after")
    def check_attachment(self):
        if self.attachment is not None:
            self.attachment.raw()  # 크기·서명·인코딩 검증 (실패 시 422)
        return self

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
    label: AnswerLabel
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
    visual: Optional[list[dict]] = None  # 자료 본문의 수치를 그린 그래프 정의(card_visuals.json, 본문과 대조 검증됨)
    rest_text: Optional[list[str]] = None  # 그래프로 표현되지 않아 본문으로 남기는 문장
    hide_quote: bool = False  # 인용문이 그래프와 완전히 겹칠 때 숨김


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


class SpecRequest(BaseModel):
    """확인된 제품명으로 공식 사양을 웹에서 찾아 달라는 요청."""

    product_name: str = Field(max_length=80)

    @field_validator("product_name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("사양을 찾을 제품명을 입력해 주세요.")
        return value


class SpecField(BaseModel):
    key: Literal["weight", "price", "gpu", "screen", "battery"]
    label: str
    value: str
    source_ids: list[str]  # 이 값을 뒷받침하는 웹 출처(E-번호)


class SpecResponse(BaseModel):
    status: Literal["ok", "failed"]
    product: str
    matched_product: str = ""
    fields: list[SpecField] = []
    sources: list[ExternalSource] = []
    note: str = ""
    error: Optional[str] = None
    is_sample: bool = False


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
    external_used: bool = False  # 답변에 'external' 라벨 문장이 있는지
    disclaimer: str


class ReportSentence(BaseModel):
    text: str = Field(max_length=2000)
    label: AnswerLabel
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


Verdict = Literal["match", "conflict", "no_evidence", "out_of_scope"]  # 근거와 맞음 / 충돌 / 근거 없음 / Mark 범위 밖


class ReviewPrevItem(BaseModel):
    """수정본 재검토 때 함께 보내는 이전 검토 항목(담당자 결정 포함)."""

    no: int = Field(ge=1, le=30)
    quote: str = Field(default="", max_length=400)
    assumption: str = Field(default="", max_length=200)
    verdict: Verdict
    todo: str = Field(default="", max_length=300)
    decision: Literal["", "반영", "보류", "추가 조사"] = ""
    memo: str = Field(default="", max_length=300)


class ReviewRequest(BaseModel):
    """기획안(초안)을 Mark의 특성과 근거 카드에 비춰 검토해 달라는 요청."""

    title: str = Field(default="", max_length=60)
    draft: str = Field(max_length=6000)
    round: int = Field(default=1, ge=1, le=20)
    previous: list[ReviewPrevItem] = Field(default_factory=list, max_length=12)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        return value.strip()

    @field_validator("draft")
    @classmethod
    def draft_not_blank(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 15:
            raise ValueError("검토할 기획안 내용을 15자 이상 입력해 주세요.")
        return value


class ReviewItem(BaseModel):
    no: int
    quote: str  # 기획안 원문에서 그대로 가져온 부분 (원문에서 찾지 못하면 빈 문자열)
    start: int = -1  # 원문에서의 위치 (화면 형광펜용)
    end: int = -1
    assumption: str  # 그 부분이 깔고 있는 고객 가정
    verdict: Verdict
    view: list[Sentence]  # Mark 관점의 검토 (라벨·근거 포함)
    todo: str  # 실무자가 할 일
    ask: str  # Mark에게 이어서 물어볼 질문
    prev_no: Optional[int] = None  # 재검토 때 같은 가정인 이전 항목 번호


class ReviewPrevStatus(BaseModel):
    no: int
    status: Literal["resolved", "unresolved", "dropped"]
    note: str


class ReviewResponse(BaseModel):
    title: str
    draft: str
    round: int
    scope: str  # 검토 기준(어떤 고객 유형의 관점인지)
    target_fit: Literal["fit", "partial", "mismatch", "unclear"]
    target_note: Sentence
    summary: str
    items: list[ReviewItem]
    missing_info: list[str]
    prev_status: list[ReviewPrevStatus] = []
    sources: list[Source]
    downgraded: int = 0  # 근거가 확인되지 않아 낮춘 문장·판정 수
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
