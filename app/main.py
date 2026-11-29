"""FastAPI 서버.

실행: uvicorn app.main:app --reload   →   http://127.0.0.1:8000
API 키는 서버(.env)에서만 읽습니다. 화면(HTML/JS)에는 키가 들어가지 않습니다.
"""
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()

from .errors import ProviderError  # noqa: E402
from .knowledge_base import load_knowledge_base  # noqa: E402
from .providers import get_provider  # noqa: E402  (load_dotenv 이후에 불러와야 함)
from .schemas import Answer, AppConfig, ChatRequest, CompareRequest, CompareResponse, IdentifyRequest, IdentifyResponse, ProfileResponse, ReportRequest, ReportResponse, ReviewRequest, ReviewResponse, SpecRequest, SpecResponse  # noqa: E402

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"

provider = get_provider()

app = FastAPI(title="페르소나 롤플레잉 Bot", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.exception_handler(ProviderError)
def provider_error_handler(request, exc: ProviderError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.get("/")
def index():
    # 화면 파일이 바뀌어도 브라우저가 옛 버전을 쓰지 않도록 매번 새로 확인하게 한다
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": provider.name}


@app.get("/api/config", response_model=AppConfig)
def get_config():
    return provider.config()


def _collect_ids(node, out: set):
    """프로필 안의 근거 ID(sources, a_source, b_source)를 모두 모은다."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "sources" and isinstance(v, list):
                out.update(x for x in v if isinstance(x, str))
            elif k in ("a_source", "b_source") and isinstance(v, str):
                out.add(v)
            else:
                _collect_ids(v, out)
    elif isinstance(node, list):
        for x in node:
            _collect_ids(x, out)


@app.get("/api/profile", response_model=ProfileResponse)
def get_profile():
    """페르소나 프로필 상세 화면. 응답 모드(sample/openai)와 무관하게 지식베이스 파일에서 읽는다."""
    kb = load_knowledge_base()
    if not kb.profile:
        return ProfileResponse(available=False)
    ids: set = set()
    _collect_ids(kb.profile, ids)
    mix: dict[str, int] = {}
    for c in kb.cards:
        mix[c["type"]] = mix.get(c["type"], 0) + 1
    return ProfileResponse(
        available=True,
        profile=kb.profile,
        sources={i: kb.sources[i] for i in sorted(ids) if i in kb.sources},
        evidence_mix=mix,
    )


@app.post("/api/chat", response_model=Answer)
def chat(req: ChatRequest):
    return provider.answer(req.message, req.scenario_id, req.history, req.attachment)


@app.post("/api/identify", response_model=IdentifyResponse)
def identify(req: IdentifyRequest):
    """첨부 사진 속 제품을 추정한다(Bot 판독 단계). 결과는 질문자가 확인한 뒤 질문에 붙는다."""
    return provider.identify(req)


@app.post("/api/compare", response_model=CompareResponse)
def compare(req: CompareRequest):
    """제품 컨셉 2~3개에 대한 페르소나의 비교 반응."""
    return provider.compare(req)


@app.post("/api/report", response_model=ReportResponse)
def report(req: ReportRequest):
    """이번 대화 기록을 분석 목표에 맞춰 인사이트 문서로 정리한다."""
    return provider.report(req)


@app.post("/api/review", response_model=ReviewResponse)
def review(req: ReviewRequest):
    """기획안을 Mark의 특성과 근거 카드에 비춰 검토표로 정리한다(수정본 재검토 포함)."""
    return provider.review(req)


@app.post("/api/specs", response_model=SpecResponse)
def specs(req: SpecRequest):
    """확인된 제품명으로 공식 사양을 웹에서 찾아 표로 정리한다(출처 포함, 원문 확인 전)."""
    return provider.specs(req)
