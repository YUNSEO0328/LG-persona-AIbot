# 페르소나 롤플레잉 Bot — v0 (화면 + 서버 뼈대, 샘플 응답 모드)

## 현재 상태 (사실)
- 구현됨: 화면, FastAPI 서버, 샘플 응답 모드, OpenAI 연결 뼈대(코드 작성, 가짜 응답으로 로직 테스트).
- 확인 안 됨: 실제 OpenAI 호출(API 키 없이 개발 환경에서 테스트함. 사용자 PC에서 처음 실행할 때 확인 필요).
- 구현 안 됨: 실제 페르소나 지식베이스, 실제 근거 자료 연결, 배포(Render).
- 기본값은 샘플 모드이며, 샘플 모드의 답변·근거 자료는 고정된 자리표시자입니다.

## 화면 구성 (index.html)
- 좌측 사이드바(로고, 대화, 활용 시나리오 4개, 최근 대화 자리, 이 Bot 소개), 상단 바, 페르소나 헤더, 닫을 수 있는 안내 배너
- 대화: 답변 말풍선(결론/이유/구매 조건, 문장 라벨, 라벨 칩), 복사·근거 보기·이어서 질문 버튼, '이렇게 질문해 보세요' 추천 질문
- 우측 '근거·분석' 패널: 탭(전체 / 조사 / AI 추정 / 근거 부족 / 분석). 근거 카드에 고객군·근거 등급·인용문·출처 요약 표시, LG 편중 안내
- 근거 등급 문구는 프로젝트 문서 기준: A 원문 확인 / B 원문 미재확인 / C 참고(원문 미확인)
- 준비 중(동작 없음): 뒤로 가기, 검색, 사용자 메뉴, 파일 첨부, 최근 대화 저장·전체 보기 (누르면 '준비 중' 안내)
- 로고·페르소나 이미지: app/static/assets/ 폴더의 README.txt 참고

## 폴더 구조
    app/main.py            서버 (API 3개: /api/health, /api/config, /api/chat)
    app/schemas.py         답변·근거 데이터 형식 (OpenAI 연결 후에도 이 형식 유지)
    app/providers.py       응답 제공자 선택 (RESPONSE_MODE, 기본 sample)
    app/sample_provider.py 샘플 응답
    app/openai_provider.py OpenAI 응답 + 검증(guard) + 호출 한도 + 오류 처리
    app/llm_schema.py      모델이 반환해야 하는 JSON 형식
    app/prompts.py         롤플레잉 시스템 프롬프트 (프로젝트 지침 §6 기준)
    app/knowledge_base.py  페르소나 설정·근거 자료 불러오기
    app/knowledge/persona.md    페르소나 설정 (현재 자리표시자 = 미연결)
    app/knowledge/sources.json  근거 자료 목록 (현재 빈 목록)
    app/errors.py          오류 형식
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

## OpenAI 모드 (선택, 호출할 때마다 크레딧이 소모됩니다)
`.env`에 아래 한 줄을 추가하면 켜집니다. (OPENAI_API_KEY, OPENAI_MODEL은 기존 값 그대로)

    RESPONSE_MODE=openai

그 줄을 지우거나 `RESPONSE_MODE=sample`로 바꾸면 샘플 모드로 돌아갑니다. 서버를 다시 시작해야 반영됩니다.

선택 설정 (없으면 기본값):
- `MAX_CALLS_PER_DAY` 하루 호출 한도, 기본 200 (서버를 다시 켜면 초기화됨)
- `OPENAI_MAX_OUTPUT_TOKENS` 답변 길이 상한, 기본 2000
- `OPENAI_TIMEOUT_SECONDS` 응답 대기 시간, 기본 60

현재 동작 방식:
- 페르소나 지식베이스가 미연결(persona.md 첫 줄이 PLACEHOLDER)이면 모델에게 구체적 경험·수치를 만들지 말라고 지시하고,
  모든 답변에 '지식베이스 미연결' 표시가 붙습니다.
- 모델이 '조사' 라벨을 붙여도 sources.json에 있는 자료 id를 인용하지 않으면 서버가 'AI 추정'으로 낮춥니다.
  자료 목록이 비어 있으면 '조사' 문장은 나올 수 없습니다.
- 답변 분석 패널의 '답한 주제 / 다루지 못한 주제'는 아직 채우지 않습니다. (미구현)
- 질문은 OpenAI에 저장하지 않도록(store=False) 호출합니다.
