"""페르소나 설정과 근거 자료 등록부(registry) 불러오기.

- app/knowledge/persona.md   : 페르소나 설정·답변 규칙. 첫 줄에 <!-- PLACEHOLDER -->가 있으면 '미연결'로 취급합니다.
                               본문의 {{EVIDENCE_CARDS}} 자리에 근거 카드 목록이 들어갑니다.
- app/knowledge/cards.json   : 근거 카드 원본(확정본 패키지의 3_근거카드.json). 수정하지 않습니다.
- app/knowledge/card_meta.json: 카드를 화면용 근거 자료로 바꿀 때 쓰는 제목·고객군·등급 등 표시 정보.
- app/knowledge/sources.json : (선택) 카드 외에 직접 등록하는 근거 자료. schemas.Source 형식의 배열.
- app/knowledge/questions.json: 업무별 추천 질문.
- app/knowledge/profile.json : 페르소나 프로필 상세 화면용 데이터(화면 표시 전용, 답변 생성에는 쓰지 않음).

근거 자료가 하나도 없으면 '조사' 라벨 문장이 나올 수 없습니다.
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .schemas import Source

KB_DIR = Path(__file__).parent / "knowledge"
PLACEHOLDER_MARK = "<!-- PLACEHOLDER -->"
CARDS_TAG = "{{EVIDENCE_CARDS}}"

GROUP_LABEL = {"lg_buyer": "LG 구매자", "other_brand_buyer": "타사 구매자", "general": "제품 무관·일반"}
# 카드 종류(type)별 기본 자료 성격
NATURE_BY_TYPE = {
    "인터뷰": "심층 인터뷰 응답 1인 사례(통계가 아님)",
    "공개 조사": "공개 조사",
    "공개 자료": "공개 자료",
    "학술": "학술 연구",
    "업계 분석": "업계 분석",
    "전문 리뷰": "전문 매체 리뷰",
}


@dataclass
class KnowledgeBase:
    persona_text: str
    sources: dict[str, Source]
    cards: list[dict] = field(default_factory=list)
    questions: Optional[dict] = None
    profile: Optional[dict] = None

    @property
    def persona_ready(self) -> bool:
        return PLACEHOLDER_MARK not in self.persona_text and bool(self.persona_text.strip())

    def cards_block(self) -> str:
        """시스템 프롬프트에 넣을 근거 카드 목록. LG 참고 카드는 페르소나 근거로 쓰지 않는다고 표시."""
        lines = []
        for c in self.cards:
            head = f"- {c['id']} | 종류: {c['type']}"
            if c.get("respondent"):
                head += f" | 응답자: {c['respondent']}"
            if c.get("brand") and c["brand"] != "-":
                head += f" | 브랜드: {c['brand']}"
            head += f" | reliability: {c['reliability']} | 시기: {c['date']}"
            if c["id"] in self.sources:
                head += f" | 고객군: {GROUP_LABEL[self.sources[c['id']].customer_group]}"
            if c["type"] == "LG 참고":
                head += " | (페르소나 경험·선호의 근거로 쓰지 않는 참고 카드. 인용 금지)"
            lines.append(head + "\n  " + c["text"])
        return "\n".join(lines)


def _card_to_source(card: dict, meta: dict) -> Optional[Source]:
    """근거 카드 → 화면용 Source. LG 참고 카드는 근거 자료로 등록하지 않는다(인용되면 AI 추정으로 낮춰짐)."""
    if card["type"] == "LG 참고":
        return None
    m = meta.get(card["id"], {})
    is_interview = card["type"] == "인터뷰"
    who = (card.get("respondent") or "").split(" ")[0] or "응답자"
    qpart = re.search(r"Q\d.*$", str(card["source"]))
    title = m.get("title") or (f"{who} 인터뷰 · {qpart.group(0)}" if is_interview and qpart else f"{who} 인터뷰" if is_interview else card["source"])
    if is_interview:
        quote, label = card.get("quote_en") or card["text"], "인터뷰 원문(영어)"
        group, grade = m.get("customer_group", "other_brand_buyer"), m.get("grade", "A")
        meta_parts = [card["source"], card["date"], f"응답자 {card.get('respondent') or who}", f"브랜드 {card.get('brand')}", f"신뢰도 {card['reliability']}"]
    else:
        quote, label = card["text"], "팀 정리 요약(원문 인용 아님)"
        group, grade = m.get("customer_group", "general"), m.get("grade", "C")
        meta_parts = [card["source"], card["date"], f"신뢰도 {card['reliability']}"]
    url = card["source"] if str(card["source"]).startswith("http") else None
    return Source(
        id=card["id"],
        title=title,
        kind=card["type"],
        nature=m.get("nature") or NATURE_BY_TYPE.get(card["type"], card["type"]),
        quote=quote,
        quote_label=label,
        source_meta=" · ".join(p for p in meta_parts if p),
        summary=card["text"],
        original_url=url,
        customer_group=group,
        grade=grade,
    )


def _visual_quotes(node, out: list) -> None:
    """그래프 정의 안의 quote 계열 문구를 모은다."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("quote", "meta_quote") and isinstance(v, str):
                out.append(v)
            elif k in ("quotes", "meta_quotes") and isinstance(v, list):
                out.extend(x for x in v if isinstance(x, str))
            else:
                _visual_quotes(v, out)
    elif isinstance(node, list):
        for x in node:
            _visual_quotes(x, out)


def _attach_visuals(sources: dict, cards: list, specs: dict) -> None:
    """card_visuals.json의 그래프를 자료에 붙인다. 수치·남길 문장이 카드 본문에 그대로 없으면 그 자료의 그래프는 쓰지 않는다."""
    text_by_id = {c["id"]: c.get("text", "") for c in cards}
    for cid, spec in specs.items():
        if cid.startswith("_") or cid not in sources or cid not in text_by_id:
            continue
        text = text_by_id[cid]
        quotes: list = []
        _visual_quotes(spec.get("visuals", []), quotes)
        quotes.extend(spec.get("keep", []))
        missing = [q for q in quotes if q not in text]
        if missing:
            print(f"[knowledge_base] {cid} 그래프 정의의 수치가 카드 본문과 달라 그래프를 쓰지 않습니다: {missing}")
            continue
        src = sources[cid]
        src.visual = spec.get("visuals") or None
        src.rest_text = list(spec.get("keep", []))
        src.hide_quote = bool(spec.get("hide_quote", False))


def _read_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def load_knowledge_base(kb_dir: Path = KB_DIR) -> KnowledgeBase:
    persona_path = kb_dir / "persona.md"
    persona_text = persona_path.read_text(encoding="utf-8") if persona_path.exists() else PLACEHOLDER_MARK
    cards = _read_json(kb_dir / "cards.json", [])
    meta = _read_json(kb_dir / "card_meta.json", {})
    sources: dict[str, Source] = {}
    for card in cards:
        s = _card_to_source(card, meta)
        if s:
            sources[s.id] = s
    for item in _read_json(kb_dir / "sources.json", []):
        s = Source(**item)
        sources[s.id] = s
    _attach_visuals(sources, cards, _read_json(kb_dir / "card_visuals.json", {}))
    questions = _read_json(kb_dir / "questions.json", None)
    profile = _read_json(kb_dir / "profile.json", None)
    return KnowledgeBase(persona_text=persona_text, sources=sources, cards=cards, questions=questions, profile=profile)
