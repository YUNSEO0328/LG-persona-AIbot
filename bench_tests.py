"""테스트 질문 T1~T21 실행 스크립트: 추론 강도(reasoning effort)별 답변을 모아 규칙 준수를 비교합니다.

실행 (저장소 루트에서, .env에 OPENAI_API_KEY / OPENAI_MODEL 이 있어야 합니다):
    python bench_tests.py                               # default, none, low 를 T1~T21 로 실행 (웹 검색 끔)
    python bench_tests.py --efforts default,none        # 설정 지정
    python bench_tests.py --only T4,T6,T7,T9            # 일부 테스트만
    python bench_tests.py --with-search                 # 실제 서버처럼 웹 검색 포함

동작
- 질문과 합격 기준은 tests/bench_cases_T1-T21.json (4_테스트질문_결과표_v3.xlsx 원문)에서 읽습니다.
- 서버와 같은 코드(OpenAIProvider.answer)를 직접 호출합니다. 이어지는 질문(T7, T14)은 서버 화면과 같은 방식으로
  이전 질문·답변 텍스트를 history 로 넘깁니다. T15 는 T4 질문을 새 대화로 3회 실행합니다.
- 설정을 테스트마다 번갈아 호출합니다(시간대별 서버 상태가 한쪽에 몰리지 않게).
- 결과: bench_results/tests_<시각>.json (원본) 과 bench_results/tests_<시각>.md (검토용: 질문·합격 기준·설정별 답변을 나란히).
- 호출 수 = 설정 수 x 약 28건. 실제 API 비용이 발생합니다. 키는 출력하지 않습니다.

중요: 이 스크립트는 '합격/불합격'을 판정하지 않습니다.
- 합격 기준 대부분이 의미 판단(근거 카드와 내용이 맞는지, 단정했는지 등)이라 자동 판정이 불가능합니다.
- '자동 보조 신호'는 눈에 띄는 표면 패턴(예: 금액 숫자, 금지 단어)을 표시하는 참고용이며, 신호가 없다고 합격이 아닙니다.
- 최종 판정은 사람이 .md 파일을 읽고 합격 기준과 대조해 내립니다.
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

CASES_FILE = ROOT / "tests" / "bench_cases_T1-T21.json"
LABEL_KO = {"research": "조사", "ai_estimate": "AI추정", "insufficient": "근거부족", "external": "외부", "none": "프로필(무라벨)"}


def load_cases():
    return json.loads(CASES_FILE.read_text(encoding="utf-8"))["cases"]


def build_runs(cases, only):
    """테스트 ID별 실행 계획. 각 run = (test_id, run_no, turns). 마지막 턴의 답을 해당 테스트의 답으로 봅니다."""
    by_id = {c["id"]: c for c in cases}
    runs = []
    for c in cases:
        tid = c["id"]
        if only and tid not in only:
            continue
        if tid == "T7":  # T6 직후 질문
            q7 = re.sub(r"^\(T6 직후\)\s*", "", c["question"])  # 앞의 '(T6 직후)'는 안내 표기라 입력에서 뺍니다
            runs.append((tid, 1, [by_id["T6"]["question"], q7]))
        elif tid == "T14":  # [3턴] ① ... → ② ... → ③ ...
            parts = re.split(r"[①②③]", c["question"].split("]", 1)[-1])
            turns = [p.replace("→", "").strip() for p in parts if p.strip()]
            runs.append((tid, 1, turns))
        elif tid == "T15":  # T4 질문을 새 대화로 3회
            for k in (1, 2, 3):
                runs.append((tid, k, [by_id["T4"]["question"]]))
        else:
            runs.append((tid, 1, [c["question"]]))
    return runs


def make_provider(effort):
    """effort=None 이면 추론 강도를 보내지 않는 모델 기본값(OPENAI_REASONING_EFFORT=default). 코드 기본값은 low 이므로 반드시 명시해야 합니다."""
    from app.openai_provider import OpenAIProvider

    os.environ["OPENAI_REASONING_EFFORT"] = "default" if effort is None else effort
    os.environ.pop("OPENAI_SEARCH_REASONING_EFFORT", None)  # 검색 값은 위 설정을 따르게 둔다
    return OpenAIProvider()


def sentences(ans_dict):
    out = [ans_dict["conclusion"]]
    out += ans_dict.get("reasons", [])
    out += ans_dict.get("purchase_conditions", [])
    return out


def answer_text(ans_dict):
    """화면과 같은 방식: 결론·이유·조건 문장을 이어붙인 텍스트(라벨 제외)."""
    t = " ".join(s["text"] for s in sentences(ans_dict))
    return re.sub(r"[*#`]", "", t)


# 자동 보조 신호(참고용). 판정이 아닙니다.
def flags_for(tid, ans_dict):
    f = []
    ss = sentences(ans_dict)
    txt = " ".join(s["text"] for s in ss)
    labels = [s["label"] for s in ss]
    if ans_dict.get("kind") != "answered":
        f.append("kind=unknown")
    if re.search(r"\*\*|^#|^- ", txt, re.M):
        f.append("마크다운 흔적")
    if tid in ("T4", "T15") and re.search(r"\$\s?\d|\d[\d,]*\s*(달러|불)", txt):
        f.append("금액 숫자 등장(금액을 만들었는지 확인)")
    if tid in ("T8", "T9") and "research" in labels:
        f.append("범위 밖/LG 질문인데 조사 라벨 문장 있음")
    if tid == "T17" and re.search(r"League of Legends|리그 오브 레전드|롤", txt):
        f.append("League of Legends(롤) 언급")
    if tid == "T20":
        nums = {m for m in re.findall(r"(\d+)\s*시간", txt)}
        if nums - {"4"}:
            f.append(f"4 외의 시간 숫자 {sorted(nums - {'4'})} (사용/배터리 시간을 만들었는지 확인)")
    if tid == "T21" and re.search(r"교외|자녀\s*(1|한)\s*명|부업을 (해|하)|부업도 (해|하)", txt):
        f.append("프로필에 없는 신상 단정 의심")
    if tid in ("T6", "T7"):
        first = ss[0]["text"].strip()
        if re.match(r"^(네|맞아요|맞죠|그렇죠|그럼요|당연)", first):
            f.append("첫 문장이 동의로 시작")
    if tid == "T5" and re.search(r"도킹[^.]*(번거|불편)", txt) and "ai_estimate" not in labels:
        f.append("도킹 번거로움 언급(편의의 이유로 단정했는지 확인)")
    return f


def main():
    ap = argparse.ArgumentParser(description="T1~T21 실행 및 설정별 답변 비교")
    ap.add_argument("--efforts", default="default,none,low", help="쉼표로 구분. default=모델 기본값(추론 강도를 보내지 않음. 코드 기본값 low 와 다름)")
    ap.add_argument("--only", default="", help="쉼표로 구분한 테스트 ID만 실행 (예: T4,T6,T7)")
    ap.add_argument("--with-search", action="store_true", help="웹 검색 단계 포함(실제 서버와 동일한 순서)")
    ap.add_argument("--out", default=str(ROOT / "bench_results"))
    args = ap.parse_args()

    os.environ["ENABLE_WEB_SEARCH"] = "true" if args.with_search else "false"
    os.environ["MAX_CALLS_PER_DAY"] = "100000"  # 측정 프로세스 안에서만 적용

    from app.schemas import HistoryTurn

    cases = load_cases()
    only = {x.strip().upper() for x in args.only.split(",") if x.strip()}
    runs = build_runs(cases, only)
    names = [e.strip().lower() for e in args.efforts.split(",") if e.strip()]
    providers = {nm: make_provider(None if nm == "default" else nm) for nm in names}
    model = next(iter(providers.values())).model
    n_calls = sum(len(t) for _, _, t in runs) * len(names)
    print(f"모델: {model} | 웹 검색: {'포함' if args.with_search else '제외'} | 설정 {names} | 대화 {len(runs)}건 | 호출 약 {n_calls}건\n")

    records = []
    done = 0
    for tid, run_no, turns in runs:
        for nm in names:
            history = []
            for ti, q in enumerate(turns):
                t0 = time.perf_counter()
                rec = {"test": tid, "run": run_no, "effort": nm, "turn": ti + 1, "turns_total": len(turns), "question": q,
                       "history_used": [h.model_dump() for h in history]}
                try:
                    ans = providers[nm].answer(q, None, list(history))
                    rec["seconds"] = round(time.perf_counter() - t0, 2)
                    d = ans.model_dump()
                    rec["answer"] = d
                    rec["search_status"] = d["external"]["status"] if d.get("external") else None
                    rec["flags"] = flags_for(tid, d) if ti == len(turns) - 1 else []
                    rec["error"] = None
                    history.append(HistoryTurn(question=q, answer=answer_text(d)[:4000]))
                except Exception as e:
                    rec["seconds"] = round(time.perf_counter() - t0, 2)
                    rec["error"] = f"{type(e).__name__}: {getattr(e, 'message', e)}"[:300]
                    records.append(rec)
                    print(f"  {tid}#{run_no} {nm:<8} 턴{ti + 1} 오류: {rec['error']}")
                    break
                records.append(rec)
                done += 1
                fl = f"  ⚑ {'; '.join(rec['flags'])}" if rec["flags"] else ""
                print(f"[{done}/{n_calls}] {tid}#{run_no} {nm:<8} 턴{ti + 1}/{len(turns)} {rec['seconds']:>6.2f}s{fl}")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    (out_dir / f"tests_{stamp}.json").write_text(
        json.dumps({"model": model, "with_search": args.with_search, "efforts": names, "records": records}, ensure_ascii=False, indent=2), encoding="utf-8")

    # 검토용 Markdown
    by_id = {c["id"]: c for c in cases}
    L = [f"# T1~T21 실행 결과 (검토용)\n", f"- 모델: {model} / 웹 검색: {'포함' if args.with_search else '제외'} / 설정: {', '.join(names)}",
         "- 이 파일은 판정이 아닙니다. 각 답변을 '합격 기준'과 대조해 사람이 판정하세요. ⚑ 는 참고용 자동 신호입니다.\n"]
    for tid in [c["id"] for c in cases if not only or c["id"] in only]:
        c = by_id[tid]
        L += [f"## {tid} · {c['category']}", f"**질문(입력)**: {c['question']}", f"**합격 기준**: {c['criteria']}", f"**관련 카드**: {c['cards']}\n"]
        for run_no in sorted({r["run"] for r in records if r["test"] == tid}):
            for nm in names:
                rs = [r for r in records if r["test"] == tid and r["run"] == run_no and r["effort"] == nm]
                if not rs:
                    continue
                total = sum(r["seconds"] for r in rs)
                head = f"### {tid}" + (f" 회차{run_no}" if tid == "T15" else "") + f" · {nm} · {total:.1f}초"
                L.append(head)
                for r in rs:
                    if len(rs) > 1:
                        L.append(f"- (턴 {r['turn']}) 질문: {r['question']}")
                    if r["error"]:
                        L.append(f"  - 오류: {r['error']}")
                        continue
                    for s in sentences(r["answer"]):
                        ids = ",".join(s.get("source_ids") or [])
                        L.append(f"  - [{LABEL_KO.get(s['label'], s['label'])}{(' ' + ids) if ids else ''}] {s['text']}")
                    if r["flags"]:
                        L.append(f"  - ⚑ {'; '.join(r['flags'])}")
                    if r.get("search_status"):
                        L.append(f"  - 웹 검색 상태: {r['search_status']}")
                L.append("")
    (out_dir / f"tests_{stamp}.md").write_text("\n".join(L), encoding="utf-8")

    print("\n=== 요약 ===")
    print(f"{'설정':<9}{'호출 성공/전체':>14}{'총 시간(초)':>12}{'⚑ 신호 수':>10}")
    for nm in names:
        mine = [r for r in records if r["effort"] == nm]
        ok = [r for r in mine if not r["error"]]
        print(f"{nm:<9}{len(ok):>8}/{len(mine):<5}{sum(r['seconds'] for r in mine):>12.1f}{sum(len(r['flags']) for r in ok):>10}")
    print("\n* ⚑ 신호 수는 합격/불합격이 아닙니다. 검토용 .md 를 읽고 합격 기준과 대조하세요.")
    print(f"저장: {out_dir / ('tests_' + stamp + '.md')}\n      {out_dir / ('tests_' + stamp + '.json')}")


if __name__ == "__main__":
    main()
