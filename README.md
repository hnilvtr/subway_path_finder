# subway_path_finder (Barrier-Free Map)

성남시 교통약자(휠체어 이용자 등) 맞춤형 대중교통 경로 안내 서비스 백엔드입니다.

## 이 저장소의 현재 상태

이 저장소는 원래 하나로 병합되지 않은 6개의 feature 브랜치 스냅샷(zip)에서
`flutter-backend-integration` 브랜치를 기준 골격으로 삼고,
`photo-report-with-ai` 브랜치의 "사진 제보 + AI(Gemini) 검증" 기능을 이식해
**하나의 실행 가능한 프로젝트로 정리한 결과물**입니다.

정리 과정에서 처리한 문제:
- 브랜치별로 중복 존재하던 `main.py`, `config.py`, `station_path_service.py` 등
  파일을 하나로 통합
- 일부 데이터 파일명이 zip 압축 인코딩 문제로 깨져 있던 것을 원본 한글 파일명으로 복구
  (`app/data/역사별_승강기_통합(번호).json` 등 — 코드가 이 이름을 그대로 참조하므로
  깨진 채였다면 `FileNotFoundError`가 발생했을 부분)
- 폴더마다 다르던 `requirements.txt`를 하나로 통합
- 소스에 하드코딩되어 있던 API 키를 제거하고 `.env.example`로 대체
  (**아래 보안 안내 필독**)

병합하지 않고 남겨둔 것: `accessibility-integration-v2`, `backend-route-api`,
`location-search`, `flutter-ui` 브랜치의 자체 기능(별도 SQLite 스키마, 조건별
필터링 API 등)과 `photo-report-with-ai`의 `routes_v2`/`users_v2`(회원 관리)
API는 이번 통합 범위에 포함하지 않았습니다. 필요하면 추가로 이식해야 합니다.

## ⚠️ 보안: API 키 재발급 필요

통합 전 원본 zip에는 카카오/승강기/경기버스/티맵 API 키가 담긴 `.env` 파일과,
소스 코드에 하드코딩된 API 키가 포함되어 있었습니다. 이 키들은 이미 노출된
것으로 간주하고 **반드시 재발급(폐기 후 재발급)** 하시기 바랍니다. 이 저장소에는
실제 키 값을 커밋하지 않았습니다.

## 프로젝트 구조

```
backend/
  app/
    api/        # FastAPI 라우터 (route, geocode, reports)
    core/       # DB 연결, 설정 (사진 제보 기능용)
    data/       # 역/시설/그래프 데이터 (JSON)
    models/     # SQLAlchemy 모델 (사진 제보 기능용)
    schemas/    # Pydantic 스키마
    scripts/    # DB 검증 스크립트
    services/   # 경로탐색, 버스, 승강기, AI 검증 등 비즈니스 로직
  db/           # MySQL 스키마 (사진 제보 기능용)
  tests/
  requirements.txt
  .env.example
frontend/
  index.html
```

## 실행 방법

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# .env에 카카오/승강기/버스/티맵 API 키를 채워 넣으세요.
# 사진 제보 기능(/api/v2/reports)을 쓰려면 MySQL을 준비하고
# db/seongnam_nav_db_v2.sql로 스키마를 생성한 뒤 DB_* 값도 채워야 합니다.

uvicorn app.main:app --reload
```

- API 문서: http://127.0.0.1:8000/docs
- 사진 제보 기능은 DB 연결이 없으면 `/api/v2/reports` 호출 시 오류가 발생합니다.
  경로탐색(`/routes/*`)과 좌표 변환(`/geocode/*`)은 DB 없이 동작합니다.

## 테스트

```bash
cd backend
python3 -m pytest tests/ -v
```
