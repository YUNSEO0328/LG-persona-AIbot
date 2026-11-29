"""응답 제공자(Provider) 선택.

RESPONSE_MODE 환경변수로 선택합니다. (기본값: sample)

- sample : 화면 확인용 샘플 응답. 외부 호출 없음, 비용 없음.
- openai : OpenAI API를 실제로 호출합니다(크레딧 사용). .env에 OPENAI_API_KEY, OPENAI_MODEL 필요.
"""
import os
from typing import Optional, Protocol

from .schemas import Answer, AppConfig, CompareRequest, CompareResponse, IdentifyRequest, IdentifyResponse, ReportRequest, ReportResponse, ReviewRequest, ReviewResponse, SpecRequest, SpecResponse


class Provider(Protocol):
    name: str

    def config(self) -> AppConfig: ...

    def answer(self, message: str, scenario_id: Optional[str], history: Optional[list] = None, attachment=None) -> Answer: ...

    def report(self, req: ReportRequest) -> ReportResponse: ...

    def compare(self, req: CompareRequest) -> CompareResponse: ...

    def identify(self, req: IdentifyRequest) -> IdentifyResponse: ...

    def review(self, req: ReviewRequest) -> ReviewResponse: ...

    def specs(self, req: SpecRequest) -> SpecResponse: ...


def get_provider() -> Provider:
    mode = os.getenv("RESPONSE_MODE", "sample").strip().lower() or "sample"
    if mode == "sample":
        from .sample_provider import SampleProvider

        return SampleProvider()
    if mode == "openai":
        from .openai_provider import OpenAIProvider

        return OpenAIProvider()
    raise RuntimeError(f"RESPONSE_MODE='{mode}'는 지원하지 않습니다. 'sample' 또는 'openai'만 사용할 수 있습니다.")
