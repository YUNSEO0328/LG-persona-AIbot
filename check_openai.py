"""OpenAI API 연결 확인 스크립트.

실행: python check_openai.py

.env 파일의 OPENAI_API_KEY, OPENAI_MODEL을 읽어 짧은 요청 1건을 보냅니다.
키 값은 화면에 출력하지 않습니다.
"""
import os
import sys

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    AuthenticationError,
    NotFoundError,
    OpenAI,
    RateLimitError,
)

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY", "").strip()
model = os.getenv("OPENAI_MODEL", "").strip()

if not api_key or api_key.startswith("여기에"):
    sys.exit(
        "[오류] .env 파일에 OPENAI_API_KEY가 없습니다.\n"
        "       .env.example을 복사해 .env 파일을 만들고 본인 키를 넣어 주세요."
    )
if not model:
    sys.exit("[오류] .env 파일에 OPENAI_MODEL이 없습니다. .env.example을 참고해 추가해 주세요.")

client = OpenAI(api_key=api_key)

try:
    response = client.responses.create(
        model=model,
        input="'연결 테스트'라고 한 문장으로만 답해 주세요.",
    )
except AuthenticationError:
    sys.exit(
        "[오류] 키 인증에 실패했습니다. 키를 잘못 복사했거나(앞뒤 공백, 따옴표 포함 여부),\n"
        "       폐기·만료된 키일 수 있습니다. OpenAI 플랫폼에서 새 키를 만들어 .env를 고쳐 주세요."
    )
except RateLimitError:
    sys.exit(
        "[오류] 요청이 거절되었습니다(429). 가장 흔한 원인은 크레딧 미충전 또는 잔액 부족입니다.\n"
        "       OpenAI 플랫폼의 Billing에서 잔액을 확인하고, 프로젝트 지출 한도를 걸었다면 한도도 확인하세요."
    )
except NotFoundError:
    sys.exit(
        f"[오류] 모델 '{model}'을(를) 찾을 수 없습니다. .env의 OPENAI_MODEL 값을 확인하세요.\n"
        "       (모델 이름이 틀렸거나, 이 프로젝트에 접근 권한이 없는 모델일 수 있습니다.)"
    )
except APIConnectionError:
    sys.exit("[오류] OpenAI 서버에 연결하지 못했습니다. 인터넷 연결(또는 회사 네트워크 설정)을 확인하세요.")

usage = getattr(response, "usage", None)

print("[성공] OpenAI API 연결 확인 완료")
print(f"모델: {model}")
print(f"응답: {response.output_text}")
if usage is not None:
    print(
        f"토큰 사용량: 입력 {getattr(usage, 'input_tokens', '?')} / 출력 {getattr(usage, 'output_tokens', '?')}"
    )
