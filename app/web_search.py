"""웹 검색(외부 리소스 탐색).

OpenAI Responses API의 웹 검색 도구(web_search)로 질문 관련 외부 자료를 찾고,
출처(url_citation)를 화면용 ExternalSearch로 변환합니다.

중요: 이 결과는 지식베이스(조사 근거)가 아닙니다. 페르소나에게는 '방금 찾아본 정보'로만 전달되고
(prompts.build_external_block), 답변에서는 'external' 라벨로 구분합니다. 근거 구성(고객군·등급)에는 포함하지 않습니다.
"""
import re
from typing import Any, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import openai

from .schemas import ExternalSearch, ExternalSource

MAX_SOURCES = 8
SNIPPET_MAX = 220

# 본문에 끼워 넣어지는 인용 표기: ([example.com](https://...))
_CITE_PAREN = re.compile(r"\s*\(\s*\[[^\]]*\]\([^)]*\)\s*\)")
_CITE_LINK = re.compile(r"\[([^\]]*)\]\((?:https?://)[^)]*\)")


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def clean_url(url: str) -> str:
    """OpenAI가 붙이는 추적 파라미터(utm_source=openai)를 제거합니다."""
    try:
        p = urlparse(url)
        q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not (k == "utm_source" and v == "openai")]
        return urlunparse(p._replace(query=urlencode(q)))
    except Exception:
        return url


def domain_of(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def strip_citations(text: str) -> str:
    text = _CITE_PAREN.sub("", text)
    return _CITE_LINK.sub(r"\1", text).strip()


def _snippet(text: str, start: Optional[int]) -> str:
    """인용 위치 바로 앞의 문장(이 출처가 뒷받침하는 AI 요약 문장)을 잘라냅니다."""
    if start is None or start <= 0:
        return ""
    head = strip_citations(text[:start])
    seg = re.split(r"\n+", head)[-1].strip()
    seg = re.sub(r"^[\-\*•\d\.\)\s]+", "", seg)
    parts = re.split(r"(?<=[\.\!\?。])\s+", seg)
    sent = parts[-1].strip() if parts else seg
    if len(sent) < 12 and len(parts) > 1:
        sent = " ".join(parts[-2:]).strip()
    return sent[:SNIPPET_MAX] + ("…" if len(sent) > SNIPPET_MAX else "")


def parse_search_response(resp: Any, *, collect_all_snippets: bool = False) -> ExternalSearch:
    text = _get(resp, "output_text", "") or ""
    queries: list[str] = []
    sources: list[ExternalSource] = []
    by_url: dict[str, ExternalSource] = {}
    for item in _get(resp, "output", []) or []:
        itype = _get(item, "type")
        if itype == "web_search_call":
            action = _get(item, "action")
            qs = _get(action, "queries") or ([_get(action, "query")] if _get(action, "query") else [])
            for q in qs:
                if q and q not in queries:
                    queries.append(q)
        elif itype == "message":
            for part in _get(item, "content", []) or []:
                if _get(part, "type") != "output_text":
                    continue
                ptext = _get(part, "text", "") or text
                for ann in _get(part, "annotations", []) or []:
                    if _get(ann, "type") != "url_citation":
                        continue
                    url = clean_url(_get(ann, "url", "") or "")
                    if not url:
                        continue
                    existing = by_url.get(url)
                    if existing is not None:
                        if collect_all_snippets:
                            snippet = _snippet(ptext, _get(ann, "start_index"))
                            if snippet and snippet not in existing.snippet.splitlines():
                                existing.snippet = "\n".join(filter(None, (existing.snippet, snippet)))
                        continue
                    if len(sources) >= MAX_SOURCES:
                        continue
                    dom = domain_of(url)
                    source = ExternalSource(
                        id=f"E-{len(sources) + 1}",
                        title=(_get(ann, "title", "") or dom).strip(),
                        url=url,
                        domain=dom,
                        snippet=_snippet(ptext, _get(ann, "start_index")),
                    )
                    sources.append(source)
                    by_url[url] = source
    summary = strip_citations(text)
    return ExternalSearch(status="ok", summary=summary, queries=queries, sources=sources)


def failed(message: str) -> ExternalSearch:
    return ExternalSearch(status="failed", error=message)


def run_search(
    client: Any, model: str, instructions: str, question: str, max_output_tokens: int, timeout: float,
    *, collect_all_snippets: bool = False, reasoning_effort: Optional[str] = None,
) -> ExternalSearch:
    """웹 검색 호출. 실패해도 예외를 던지지 않고 failed 상태를 반환합니다(페르소나 답변은 유지).

    검색 횟수는 제한하지 않습니다(사용자 결정). 비용 통제는 하루 호출 한도(MAX_CALLS_PER_DAY)로만 합니다.
    """
    try:
        kwargs = {"reasoning": {"effort": reasoning_effort}} if reasoning_effort else {}
        resp = client.responses.create(
            model=model,
            instructions=instructions,
            input=question,
            tools=[{"type": "web_search"}],
            max_output_tokens=max_output_tokens,
            store=False,
            timeout=timeout,
            **kwargs,
        )
    except openai.AuthenticationError:
        return failed("OpenAI 인증에 실패했습니다.")
    except openai.RateLimitError:
        return failed("요청 한도 초과이거나 크레딧이 부족합니다.")
    except openai.NotFoundError:
        return failed("이 모델에서 웹 검색을 사용할 수 없거나 모델 이름을 찾을 수 없습니다.")
    except openai.BadRequestError:
        if reasoning_effort:
            return failed(f"요청이 거부됨: 이 모델이 웹 검색 도구 또는 추론 강도 {reasoning_effort} 를 지원하지 않을 수 있습니다. (OPENAI_SEARCH_REASONING_EFFORT=default 로 검색만 모델 기본값으로 둘 수 있습니다)")
        return failed("이 모델은 웹 검색 도구를 지원하지 않을 수 있습니다. (요청이 거부됨)")
    except openai.APITimeoutError:
        return failed("웹 검색 응답 시간이 초과되었습니다.")
    except openai.APIConnectionError:
        return failed("OpenAI에 연결하지 못했습니다.")
    except openai.OpenAIError:
        return failed("웹 검색 호출 중 오류가 발생했습니다.")
    except Exception:
        return failed("웹 검색 중 예기치 않은 오류가 발생했습니다.")
    try:
        result = parse_search_response(resp, collect_all_snippets=collect_all_snippets)
    except Exception:
        return failed("웹 검색 결과를 해석하지 못했습니다.")
    if not result.summary and not result.sources:
        return failed("웹 검색에서 사용할 수 있는 결과를 받지 못했습니다.")
    return result

