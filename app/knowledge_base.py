"""페르소나 설정과 근거 자료 등록부(registry) 불러오기.

- app/knowledge/persona.md : 페르소나 설정. 첫 줄에 <!-- PLACEHOLDER -->가 있으면 '미연결'로 취급합니다.
- app/knowledge/sources.json : 근거 자료 목록 (schemas.Source 형식의 배열). 비어 있으면 '조사' 라벨 문장이 나올 수 없습니다.
"""
import json
from dataclasses import dataclass
from pathlib import Path

from .schemas import Source

KB_DIR = Path(__file__).parent / "knowledge"
PLACEHOLDER_MARK = "<!-- PLACEHOLDER -->"


@dataclass
class KnowledgeBase:
    persona_text: str
    sources: dict[str, Source]

    @property
    def persona_ready(self) -> bool:
        return PLACEHOLDER_MARK not in self.persona_text and bool(self.persona_text.strip())


def load_knowledge_base(kb_dir: Path = KB_DIR) -> KnowledgeBase:
    persona_path = kb_dir / "persona.md"
    persona_text = persona_path.read_text(encoding="utf-8") if persona_path.exists() else PLACEHOLDER_MARK
    sources_path = kb_dir / "sources.json"
    raw = json.loads(sources_path.read_text(encoding="utf-8")) if sources_path.exists() else []
    sources = {s.id: s for s in (Source(**item) for item in raw)}
    return KnowledgeBase(persona_text=persona_text, sources=sources)
