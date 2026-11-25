"""응답 제공자(Provider) 선택.

RESPONSE_MODE 환경변수로 선택합니다. (기본값: sample)

- sample : 화면 확인용 샘플 응답. 외부 호출 없음, 비용 없음.
- openai : 아직 구현되지 않았습니다. 나중에 OpenAIProvider 클래스를 만들어
           get_provider()에 연결하면 화면·API는 수정하지 않고 응답만 교체할 수 있습니다.
"""
import os
from typing import Optional, Protocol

from .schemas import Answer, AppConfig


class Provider(Protocol):
    name: str

    def config(self) -> AppConfig: ...

    def answer(self, message: str, scenario_id: Optional[str]) -> Answer: ...


def get_provider() -> Provider:
    mode = os.getenv("RESPONSE_MODE", "sample").strip().lower() or "sample"
    if mode == "sample":
        from .sample_provider import SampleProvider

        return SampleProvider()
    raise RuntimeError(
        f"RESPONSE_MODE='{mode}'는 지원하지 않습니다. "
        "현재는 'sample'만 구현되어 있습니다. (OpenAI 연결은 아직 구현되지 않았습니다.)"
    )
