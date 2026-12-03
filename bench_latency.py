"""응답 시간 측정 스크립트: 추론 강도(reasoning effort)별로 페르소나 답변 속도를 비교합니다.

실행 (저장소 루트에서, .env에 OPENAI_API_KEY / OPENAI_MODEL 이 있어야 합니다):
    python bench_latency.py
    python bench_latency.py --efforts default,none,low,medium --questions 6 --repeat 2
    python bench_latency.py --with-search          # 웹 검색 단계까지 포함해서 측정

동작
- 서버와 같은 코드(OpenAIProvider.answer)를 직접 호출하므로 서버 없이 실행됩니다.
- 질문마다 모든 설정을 번갈아 호출해(라운드 로빈) 시간대별 서버 부하 차이가 한쪽에 몰리지 않게 합니다.
- 기본은 웹 검색을 끈 상태(ENABLE_WEB_SEARCH=false)로 '페르소나 답변 호출'만 측정합니다.
  --with-search 를 주면 실제 서버와 같이 검색 → 답변 순서로 실행되어 총 시간이 측정됩니다.
- 'default' 는 추론 강도를 보내지 않는 모델 기본값(OPENAI_REASONING_EFFORT=default, gpt-6-luna 는 medium)입니다. 코드 기본값은 low 이므로 'low' 와 구분됩니다.
- 호출 횟수 = 설정 수 × 질문 수 × 반복 수. 실제 API 비용이 발생합니다. (Luna 기준 매우 적음)
- 키 값은 출력하지 않습니다. 결과는 bench_results/ 폴더에 JSON으로 저장됩니다(답변 본문 포함: 품질 비교용).

주의: 이 스크립트는 '속도'를 재는 도구입니다. 답변 품질·규칙 준수는 저장된 JSON의 답변을 사람이 읽고 판단해야 합니다.
"""
import argparse
import json
import os
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

# 서버 내부 질문 목록을 쓰되, 없으면 아래 기본 질문을 씁니다.
FALLBACK_QUESTIONS = [
    "노트북을 주로 어디에서 사용하고, 언제 다른 장소로 옮기나요?",
    "노트북의 휴대성을 판단할 때 어떤 점을 살펴보나요?",
    "게이밍 노트북을 살 때 가격은 어느 정도까지 괜찮다고 보나요?",
    "발열이나 팬 소음이 심하면 어떻게 하나요?",
    "새 게이밍 노트북을 살 때 제일 망설여지는 점은 뭔가요?",
    "무게가 1.5kg대인 게이밍 노트북이 나오면 어떻게 느껴질 것 같아요?",
]


def load_questions(n: int) -> list:
    qs = []
    try:
        data = json.loads((ROOT / "app" / "knowledge" / "questions.json").read_text(encoding="utf-8"))
        fs = data.get("first_scenario", {})
        qs += list(fs.get("questions", []))
        for sc in data.get("scenarios", []):
            qs += list(sc.get("questions", [])[:1])
    except Exception:
        pass
    qs = [q for q in qs if isinstance(q, str) and q.strip()]
    return (qs or FALLBACK_QUESTIONS)[:n]


def make_provider(effort):
    """effort=None 이면 추론 강도를 보내지 않는 모델 기본값(OPENAI_REASONING_EFFORT=default). 코드 기본값은 low 이므로 반드시 명시해야 합니다."""
    from app.openai_provider import OpenAIProvider

    os.environ["OPENAI_REASONING_EFFORT"] = "default" if effort is None else effort
    os.environ.pop("OPENAI_SEARCH_REASONING_EFFORT", None)  # 검색 값은 위 설정을 따르게 둔다
    return OpenAIProvider()


def collect_labels(ans) -> dict:
    d = ans.model_dump()
    labels = {}

    def walk(x):
        if isinstance(x, dict):
            if "label" in x and "text" in x:
                labels[x["label"]] = labels.get(x["label"], 0) + 1
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    for key in ("conclusion", "reasons", "purchase_conditions"):
        walk(d.get(key))
    return labels


def pct(vals, p):
    s = sorted(vals)
    if not s:
        return float("nan")
    k = (len(s) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def main():
    ap = argparse.ArgumentParser(description="추론 강도별 응답 시간 측정")
    ap.add_argument("--efforts", default="default,none,low,medium", help="쉼표로 구분. default=모델 기본값(추론 강도를 보내지 않음. 코드 기본값 low 와 다름)")
    ap.add_argument("--questions", type=int, default=6, help="사용할 질문 수")
    ap.add_argument("--repeat", type=int, default=2, help="질문당 반복 횟수")
    ap.add_argument("--with-search", action="store_true", help="웹 검색 단계 포함(실제 서버와 동일한 순서)")
    ap.add_argument("--out", default=str(ROOT / "bench_results"))
    args = ap.parse_args()

    os.environ["ENABLE_WEB_SEARCH"] = "true" if args.with_search else "false"
    os.environ["MAX_CALLS_PER_DAY"] = "100000"  # 측정 프로세스 안에서만 적용

    names = [e.strip().lower() for e in args.efforts.split(",") if e.strip()]
    providers = {}
    for nm in names:
        providers[nm] = make_provider(None if nm == "default" else nm)
    model = next(iter(providers.values())).model
    questions = load_questions(args.questions)
    total = len(names) * len(questions) * args.repeat
    print(f"모델: {model} | 웹 검색: {'포함' if args.with_search else '제외'} | 설정 {names} | 질문 {len(questions)}개 x {args.repeat}회 = 호출 {total}건\n")

    rows = []  # 각 호출 기록
    n = 0
    for rep in range(args.repeat):
        for qi, q in enumerate(questions):
            for nm in names:
                n += 1
                t0 = time.perf_counter()
                rec = {"effort": nm, "q_index": qi, "question": q, "repeat": rep}
                try:
                    ans = providers[nm].answer(q, None)
                    rec["seconds"] = round(time.perf_counter() - t0, 2)
                    rec["kind"] = ans.kind
                    rec["search_status"] = ans.external.status if getattr(ans, "external", None) else None
                    rec["labels"] = collect_labels(ans)
                    rec["answer"] = ans.model_dump()
                    rec["error"] = None
                except Exception as e:  # 오류도 기록(시간은 실패까지 걸린 시간)
                    rec["seconds"] = round(time.perf_counter() - t0, 2)
                    rec["error"] = f"{type(e).__name__}: {getattr(e, 'message', e)}"[:300]
                rows.append(rec)
                print(f"[{n}/{total}] {nm:<8} Q{qi + 1} {rec['seconds']:>6.2f}s" + (f"  오류: {rec['error']}" if rec["error"] else ""))

    print("\n=== 요약 (초) ===")
    print(f"{'설정':<9}{'성공/전체':>9}{'중앙값':>8}{'평균':>8}{'p90':>8}{'최대':>8}   라벨 분포(합계)")
    summary = {}
    base_med = None
    for nm in names:
        mine = [r for r in rows if r["effort"] == nm]
        ok = [r for r in mine if not r["error"]]
        secs = [r["seconds"] for r in ok]
        lab = {}
        for r in ok:
            for k, v in r["labels"].items():
                lab[k] = lab.get(k, 0) + v
        if secs:
            med = statistics.median(secs)
            summary[nm] = {"ok": len(ok), "total": len(mine), "median": med, "mean": statistics.mean(secs), "p90": pct(secs, 0.9), "max": max(secs), "labels": lab}
            if base_med is None:
                base_med = med
            print(f"{nm:<9}{len(ok):>4}/{len(mine):<4}{med:>8.2f}{statistics.mean(secs):>8.2f}{pct(secs, 0.9):>8.2f}{max(secs):>8.2f}   {lab}")
        else:
            summary[nm] = {"ok": 0, "total": len(mine)}
            print(f"{nm:<9}{0:>4}/{len(mine):<4}  (성공한 호출 없음)")
    if args.with_search:
        print("\n=== 웹 검색 상태 (설정별 건수) === ※ 'ok'가 아닌 건수가 있으면 검색 단계가 실패해 답변이 검색 없이 나온 것이라, 시간이 짧아 보여도 같은 조건의 비교가 아닙니다.")
        for nm in names:
            cnt = {}
            for r in rows:
                if r["effort"] == nm and not r["error"]:
                    k = str(r.get("search_status"))
                    cnt[k] = cnt.get(k, 0) + 1
            print(f"{nm:<9}{cnt}")
    print("\n* 표본이 적으면 중앙값도 흔들립니다. 반복 횟수(--repeat)를 늘리면 더 안정적입니다.")
    print("* 라벨 분포는 규칙 준수의 대략적인 신호일 뿐입니다. 품질은 저장된 JSON의 답변을 직접 읽어 비교하세요.")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"latency_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps({"model": model, "with_search": args.with_search, "summary": summary, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {out}")


if __name__ == "__main__":
    main()
