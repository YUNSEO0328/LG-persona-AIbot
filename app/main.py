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
from .providers import get_provider  # noqa: E402  (load_dotenv 이후에 불러와야 함)
from .schemas import Answer, AppConfig, ChatRequest  # noqa: E402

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
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": provider.name}


@app.get("/api/config", response_model=AppConfig)
def get_config():
    return provider.config()


@app.post("/api/chat", response_model=Answer)
def chat(req: ChatRequest):
    return provider.answer(req.message, req.scenario_id)
