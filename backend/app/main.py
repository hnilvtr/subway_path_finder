from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.geocode import router as geocode_router
from app.api.reports import router as reports_router
from app.api.route import router as route_router


app = FastAPI(
    title="Barrier-Free Navigation API",
    description="교통약자 맞춤형 경로 추천 서비스 백엔드",
    version="0.1.0",
)


# Flutter Web이 FastAPI에 요청할 수 있도록 허용
app.add_middleware(
    CORSMiddleware,

    # 개발 단계에서는 모든 주소의 요청을 허용
    allow_origins=["*"],

    # allow_origins=["*"]일 때는 False로 설정
    allow_credentials=False,

    # GET, POST 등 모든 HTTP 요청 방식 허용
    allow_methods=["*"],

    # 모든 요청 헤더 허용
    allow_headers=["*"],
)


# 사진 제보 업로드 이미지 정적 파일 서빙 (backend/static/uploads)
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)

app.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static",
)


# API 라우터 연결
app.include_router(route_router)
app.include_router(geocode_router)

# 사진 제보 + AI 검증 기능 (MySQL DB 필요, .env의 DB_*/GEMINI_API_KEY 설정 후 사용)
app.include_router(reports_router, prefix="/api/v2")


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "message": "Barrier-Free Navigation API is running!"
    }


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "ok"
    }
