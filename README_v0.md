# 페르소나 롤플레잉 Bot — v0 (화면 + 서버 뼈대, 샘플 응답 모드)

## 현재 상태 (사실)
- 구현됨: 화면(채팅, 답변 분석 패널, 조사 방법 안내 창), FastAPI 서버, 샘플 응답 모드.
- 구현 안 됨: OpenAI 호출, 실제 페르소나 지식베이스, 실제 근거 자료 연결, 배포(Render).
- 화면의 모든 답변·근거 자료는 고정된 자리표시자이며 실제 조사 결과가 아닙니다.

## 폴더 구조
    app/main.py            서버 (API 3개: /api/health, /api/config, /api/chat)
    app/schemas.py         답변·근거 데이터 형식 (OpenAI 연결 후에도 이 형식 유지)
    app/providers.py       응답 제공자 선택 (RESPONSE_MODE, 기본 sample)
    app/sample_provider.py 샘플 응답 (나중에 openai_provider.py를 추가해 교체)
    app/static/index.html  화면 (HTML/CSS/JS 한 파일, 빌드 불필요)
    check_openai.py        OpenAI 연결 확인용 (기존 파일)

## 실행 방법 (저장소 폴더에서, venv 활성화 상태)
    pip install -r requirements.txt
    uvicorn app.main:app --reload
    브라우저에서 http://127.0.0.1:8000 열기 (종료: 터미널에서 Ctrl+C)

## 샘플 모드에서 확인할 수 있는 것
- 추천 질문·시나리오 칩 클릭, 직접 입력 (Enter 전송 / Shift+Enter 줄바꿈)
- 답변의 문장 또는 'S1' 표시 클릭 → 오른쪽 분석 패널 열림 (Esc 또는 × 로 닫기)
- 질문에 '캐나다·보증·수리·AS·구독'이 들어가면 '근거 부족' 답변과 '조사 방법 안내' 창 확인

## 규칙
- API 키는 `.env`에만 둡니다. 화면 코드(HTML/JS)에 넣지 않고, 깃허브에 올리지 않으며, 채팅·캡처에 노출하지 않습니다.
- 키가 노출되었다면 OpenAI 사이트에서 폐기하고 새로 발급합니다.
