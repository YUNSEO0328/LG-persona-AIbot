"""샘플 응답 제공자 — 화면·흐름 확인 전용.

중요: 이 파일의 문장은 모두 '화면 확인용 자리표시자'입니다.
실제 조사 결과, 인터뷰 응답, 페르소나 발언이 아닙니다.
페르소나 정의서 v2는 초안이며, 지식베이스 반영 승인 전이므로 실제 내용을 넣지 않았습니다.
"""
import uuid
import os
from typing import Optional

from .schemas import (
    Analysis,
    Answer,
    AppConfig,
    CardSummary,
    EvidenceMix,
    CompareRequest,
    CompareResponse,
    ConceptEval,
    Gaps,
    IdentifyRequest,
    IdentifyResponse,
    ReportInsight,
    ReportRequest,
    ReportResponse,
    ResearchGuide,
    ReviewItem,
    ReviewPrevStatus,
    ReviewRequest,
    ReviewResponse,
    SpecField,
    SpecRequest,
    SpecResponse,
    Scenario,
    Sentence,
    Source,
)

PERSONA_NAME = os.getenv("PERSONA_NAME", "").strip() or "Mark"  # 확정본 페르소나 이름(가칭)
SAMPLE_NOTICE = "샘플 모드: 이 내용은 화면 확인용 예시이며 실제 조사 결과나 페르소나 발언이 아닙니다."
FIXED_NOTICE = (
    "이 분석은 조사 근거를 바탕으로 구성한 가상 반응의 근거 표시입니다. "
    "실제 고객 조사나 시장 검증을 대체하지 않습니다."
)
DISCLAIMER = "AI가 생성한 가상 고객 반응입니다. 실제 고객의 발언이 아닙니다."

SCENARIOS = [
    Scenario(
        id="target",
        label="타겟 검증",
        questions=[
            "[샘플 질문] 이 제품을 검토할 때 어떤 정보를 살펴보겠어요?",
        ],
    ),
    Scenario(
        id="concept",
        label="컨셉 검토",
        questions=[
            "[샘플 질문] 무게가 1.5kg인 제품을 검토한다면 어떤 점을 확인하고 싶나요?",
            "[샘플 질문] 노트북의 외관과 디자인은 구매 판단에 어떤 영향을 주나요?",
        ],
    ),
    Scenario(
        id="price",
        label="가격 확인",
        questions=[
            "[샘플 질문] 가격이 1,700달러인 제품을 검토한다면 어떤 정보가 더 필요한가요?",
            "[샘플 질문] 구매 여부를 판단할 때 어떤 기준을 살펴보나요?",
        ],
    ),
    Scenario(
        id="understanding",
        label="고객 이해",
        questions=[
            "[샘플 질문] 업무용 기기와 게임용 기기를 어떻게 구성해서 사용하나요?",
            "[샘플 질문] 사용 경험이 확인되지 않은 지역의 보증 조건은 어떤 점을 더 확인해야 할까요?",
        ],
    ),
]

# 샘플 모드에서 '근거 부족' 흐름을 보여주기 위한 데모용 키워드
UNKNOWN_KEYWORDS = ("캐나다", "보증", "수리", "AS", "구독")


def _sample_source(sid: str, quote: str, group: str, grade: str) -> Source:
    return Source(
        id=sid,
        title="샘플 자료 (실제 조사 아님)",
        kind="샘플",
        nature="화면 확인용 자리표시자",
        quote=quote,
        source_meta="샘플 · 조사 기간 없음 · 표본 없음",
        summary="이 항목은 근거 표시 화면의 구성을 확인하기 위한 예시입니다. 실제 자료가 연결되면 원문 요약이 표시됩니다.",
        original_url=None,
        customer_group=group,
        grade=grade,
    )


class SampleProvider:
    name = "sample"

    def config(self) -> AppConfig:
        return AppConfig(
            mode=self.name,
            persona_name=PERSONA_NAME,
            mode_label="샘플 응답 모드",
            banner_strong="AI가 만든 가상 고객 반응입니다.",
            banner_rest=" 실제 고객의 발언이 아니며, 실제 조사와 시장 검증을 대체하지 않습니다.",
            demo_note_title="샘플 응답 모드",
            demo_note_body=(
                "현재 화면과 서버 뼈대 확인용입니다. 답변은 고정된 예시 문장이며 "
                "실제 조사 근거나 AI 생성 결과가 아닙니다. "
                "'캐나다·보증·수리·AS·구독'이 들어간 질문은 '근거 부족' 흐름을 보여줍니다."
            ),
            persona_caption="샘플 모드 · 페르소나 지식베이스 미연결",
            scenario_caption="업무 상황을 고르면 질문 예시가 나타납니다.",
            default_questions=[q for s in SCENARIOS[:2] for q in s.questions][:3],
            scenarios=SCENARIOS,
        )

    def answer(self, message: str, scenario_id: Optional[str], history: Optional[list] = None, attachment=None) -> Answer:
        if attachment is not None and attachment.purpose == "competitor":
            return self._competitor_sample(message, attachment)
        if any(k in message for k in UNKNOWN_KEYWORDS):
            return self._unknown(message)
        return self._answered(message)

    def _competitor_sample(self, message: str, attachment) -> Answer:
        """파일을 분석하지 않고 자료 반응 흐름만 확인하는 샘플."""
        s = lambda sid, text: Sentence(id=sid, text="[샘플] " + text, label="ai_estimate", source_ids=[])
        name = attachment.product_name if attachment.product_status == "confirmed" else "제품명 미확인"
        return Answer(
            id=uuid.uuid4().hex[:8], kind="answered", is_sample=True, persona_name=PERSONA_NAME,
            tags=["샘플 모드", "경쟁사 자료 반응"],
            conclusion=s("c1", f"'{attachment.name}' 자료를 받았어요. 실제 모드에서 이 자료에 대한 반응이 표시됩니다."),
            reasons=[s("r1", "전달된 제품 정보: " + name), s("r2", "이 예시는 파일 내용을 분석한 결과가 아닙니다.")],
            purchase_conditions=[s("p1", "실제 자료 분석과 페르소나 반응은 OpenAI 모드에서 확인해 주세요.")],
            analysis=Analysis(
                question=message, reading_guide="첨부 자료는 근거 카드가 아닙니다.",
                why_reaction="샘플 모드의 자료 전달·제품 확인 흐름을 보여 주는 예시입니다.", sources=[],
                gaps=Gaps(unconfirmed="파일 내용과 실제 제품 성능은 분석하지 않았습니다.", mix=EvidenceMix(), bias_notice=None),
                card_summary=CardSummary(source_count=0, answered_topics=[], unanswered_topics=["실제 첨부 자료 분석"], minority_opinion=None),
                followups=[], fixed_notice=FIXED_NOTICE,
            ),
            disclaimer=DISCLAIMER + " " + SAMPLE_NOTICE,
        )

    def identify(self, req: IdentifyRequest) -> IdentifyResponse:
        """샘플 모드: 판독 화면 확인용 자리표시자."""
        return IdentifyResponse(is_product=True, guess="[샘플] 게이밍 노트북", confidence="낮음", evidence="[샘플] 판독 근거가 표시됩니다.",
                                visible=["[샘플] 보이는 특징"], alternatives=[], note="샘플 모드: 실제 판독이 아닙니다.", is_sample=True)

    def specs(self, req: SpecRequest) -> SpecResponse:
        """샘플 모드: 사양 카드 확인용 자리표시자. 실제 검색이 아니다."""
        return SpecResponse(status="ok", product=req.product_name, matched_product="[샘플] " + req.product_name,
                            fields=[SpecField(key="weight", label="무게", value="[샘플] 2.5kg", source_ids=[])],
                            note="샘플 모드: 실제 웹 검색 결과가 아닙니다.", is_sample=True)

    def compare(self, req: CompareRequest) -> CompareResponse:
        """샘플 모드: 비교 화면 확인용 자리표시자. 실제 페르소나 반응이 아니다."""
        def S(i, t, lab="ai_estimate"):
            return Sentence(id=f"s{i}", text="[샘플] " + t, label=lab, source_ids=[])
        evals = [ConceptEval(name=c.name, summary=c.describe(), first_reaction=S(k, "첫 반응 문장이 이 자리에 표시됩니다."),
                             likes=[S(k + 10, "끌리는 점이 표시됩니다.")], concerns=[S(k + 20, "걸리는 점이 표시됩니다.")],
                             intent="고민된다", conditions=[S(k + 30, "구매 조건이 표시됩니다.")]) for k, c in enumerate(req.concepts)]
        return CompareResponse(evals=evals, choice=0, choice_reason=[S(99, "고른 이유가 표시됩니다.")],
                               unknowns=["[샘플] 판단할 근거가 없는 점이 표시됩니다."], sources=[], is_sample=True, notice=SAMPLE_NOTICE)

    def review(self, req: ReviewRequest) -> ReviewResponse:
        """샘플 모드: 검토표 화면 확인용 자리표시자. 실제 검토가 아니다."""
        from .prompts import REVIEW_SCOPE

        def S(i, t, lab="ai_estimate"):
            return Sentence(id=f"v{i}", text="[샘플] " + t, label=lab, source_ids=[])

        # 원문 앞부분 두 조각을 형광펜 위치 확인용으로 쓴다
        cuts, pos = [], 0
        for k in range(2):
            seg = req.draft[pos:pos + 18]
            if len(seg.strip()) < 5:
                break
            cuts.append((pos, pos + len(seg), seg))
            pos += len(seg) + 6
        verdicts = ["conflict", "no_evidence"]
        items = [ReviewItem(no=k + 1, quote=q, start=a, end=b, assumption="[샘플] 이 부분이 깔고 있는 고객 가정",
                            verdict=verdicts[k], view=[S(k, "Mark 관점의 검토 의견이 표시됩니다.", "insufficient" if k else "ai_estimate")],
                            todo="[샘플] 실무자가 확인할 일", ask="[샘플] Mark에게 이어서 물어볼 질문",
                            prev_no=(k + 1) if req.previous and k < len(req.previous) else None)
                 for k, (a, b, q) in enumerate(cuts)]
        prev = [ReviewPrevStatus(no=p.no, status="unresolved", note="[샘플] 재검토 결과가 표시됩니다.") for p in req.previous]
        return ReviewResponse(title=req.title, draft=req.draft, round=req.round, scope=REVIEW_SCOPE, target_fit="unclear",
                              target_note=S(99, "타겟이 Mark와 맞는지 한 문장으로 표시됩니다."), summary="[샘플] 검토 결과 한 줄이 표시됩니다.",
                              items=items, missing_info=["[샘플] 기획안에 빠진 정보"], prev_status=prev, sources=[],
                              is_sample=True, notice=SAMPLE_NOTICE)

    def report(self, req: ReportRequest) -> ReportResponse:
        """샘플 모드: 문서 화면 확인용 자리표시자. 실제 분석이 아니다."""
        n = len(req.turns)
        return ReportResponse(
            goal=req.goal,
            headline="[샘플] 목표에 대한 한 줄 결론이 이 자리에 표시됩니다.",
            insights=[
                ReportInsight(title="[샘플] 인사이트 제목", body="[샘플] 조사 근거로 뒷받침된 인사이트는 이렇게 표시됩니다.", label="research", source_ids=[], turn_refs=[1]),
                ReportInsight(title="[샘플] 추정 인사이트", body="[샘플] 여러 답을 해석한 내용은 AI 추정으로 표시됩니다.", label="ai_estimate", source_ids=[], turn_refs=list(range(1, min(n, 2) + 1))),
            ],
            unconfirmed=["[샘플] 대화로 확인되지 않은 점이 이 자리에 표시됩니다."],
            followups=["[샘플] 이어서 조사할 질문이 이 자리에 표시됩니다."],
            sources=[],
            turn_count=n,
            is_sample=True,
            notice=SAMPLE_NOTICE,
        )

    # ---- 근거가 있는 것처럼 보이는 샘플 ----
    def _answered(self, message: str) -> Answer:
        s1 = Sentence(
            id="c1",
            text="[샘플] 이 문장은 결론 문장의 표시 위치를 확인하기 위한 예시입니다.",
            label="research",
            source_ids=["S-1"],
        )
        r1 = Sentence(
            id="r1",
            text="[샘플] 조사 근거와 연결된 이유 문장은 이렇게 표시됩니다.",
            label="research",
            source_ids=["S-1", "S-2"],
        )
        r2 = Sentence(
            id="r2",
            text="[샘플] 조사로 확인되지 않아 AI가 추정한 문장은 다른 라벨로 구분됩니다.",
            label="ai_estimate",
            source_ids=[],
        )
        p1 = Sentence(
            id="p1",
            text="[샘플] 구매 조건 문장도 같은 방식으로 라벨과 근거를 가집니다.",
            label="ai_estimate",
            source_ids=["S-2"],
        )
        analysis = Analysis(
            question=message,
            reading_guide="문장을 누르면 연결된 근거 자료가 강조됩니다. 라벨은 '조사 / AI 추정 / 근거 부족'입니다.",
            why_reaction="[샘플] 실제 모드에서는 페르소나의 설정과 조사 근거가 이 반응으로 이어진 이유가 표시됩니다.",
            sources=[
                _sample_source("S-1", r1.text, "other_brand_buyer", "A"),
                _sample_source("S-2", p1.text, "general", "C"),
            ],
            gaps=Gaps(
                unconfirmed="[샘플] 확인되지 않은 부분이 이 영역에 표시됩니다.",
                mix=EvidenceMix(lg_buyer=0, other_brand_buyer=1, general=1),
                bias_notice=None,
            ),
            card_summary=CardSummary(
                source_count=2,
                answered_topics=["[샘플] 답변한 주제"],
                unanswered_topics=["[샘플] 답하지 못한 주제"],
                minority_opinion=None,
            ),
            followups=["[샘플] 후속 조사 질문 후보는 AI 추정이며 담당자 확인이 필요합니다."],
            fixed_notice=FIXED_NOTICE,
        )
        return Answer(
            id=uuid.uuid4().hex[:8],
            kind="answered",
            is_sample=True,
            persona_name=PERSONA_NAME,
            tags=["샘플 모드", "근거 표시 예시"],
            conclusion=s1,
            reasons=[r1, r2],
            purchase_conditions=[p1],
            analysis=analysis,
            guide=None,
            disclaimer=DISCLAIMER + " " + SAMPLE_NOTICE,
        )

    # ---- 근거 부족 샘플 ----
    def _unknown(self, message: str) -> Answer:
        s1 = Sentence(
            id="c1",
            text="[샘플] 이 주제는 제가 조사에서 확인된 내용이 없어 잘 모르겠어요.",
            label="insufficient",
            source_ids=[],
        )
        analysis = Analysis(
            question=message,
            reading_guide="이 답변은 근거 부족으로 분류되었습니다. 연결된 자료가 없습니다.",
            why_reaction="[샘플] 조사 근거가 없는 질문에는 페르소나가 아는 척하지 않고 모른다고 답합니다.",
            sources=[],
            gaps=Gaps(
                unconfirmed="[샘플] 이 질문에 대한 조사 근거가 없습니다.",
                mix=EvidenceMix(),
                bias_notice=None,
            ),
            card_summary=CardSummary(
                source_count=0,
                answered_topics=[],
                unanswered_topics=["[샘플] 답하지 못한 주제"],
                minority_opinion=None,
            ),
            followups=["[샘플] 후속 조사 질문 후보는 AI 추정이며 담당자 확인이 필요합니다."],
            fixed_notice=FIXED_NOTICE,
        )
        guide = ResearchGuide(
            topic="[샘플] 근거가 없는 주제",
            why_no_evidence="[샘플] 현재 조사 자료에서 이 주제를 다룬 내용을 찾지 못했습니다. 이 안내는 Bot의 안내이며 페르소나의 발언이 아닙니다.",
            supplements=["[샘플] 보완이 필요한 정보 1", "[샘플] 보완이 필요한 정보 2"],
            interview_questions=["[샘플] 인터뷰 질문 예시"],
            survey_questions=["[샘플] 설문 문항 예시"],
            existing_materials=["[샘플] 기존 자료 확인 후보"],
        )
        return Answer(
            id=uuid.uuid4().hex[:8],
            kind="unknown",
            is_sample=True,
            persona_name=PERSONA_NAME,
            tags=["샘플 모드", "근거 부족"],
            conclusion=s1,
            reasons=[],
            purchase_conditions=[],
            analysis=analysis,
            guide=guide,
            disclaimer=DISCLAIMER + " " + SAMPLE_NOTICE,
        )
