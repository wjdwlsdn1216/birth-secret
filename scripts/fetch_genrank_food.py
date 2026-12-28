"""GenRank.com API v2에서 식품 분야 질문 전부의 가장 최근 주 답을 받아 둔다.

쓰는 경로
- GET /api/v2/categories/{key}/questions : 분야에 딸린 질문 목록
- GET /api/v2/questions/results?slugs=… : 질문 50개까지 한 번에(질문 하나가 하루 한도 1건으로 셈)

받은 것은 data/genrank/questions_food.json(질문 목록)과 data/genrank/results/{질문}/{주}.json(답 원문)에 둔다.
이미 받은 (질문, 주)는 다시 받지 않는다. 키는 fetch_genrank.py와 같은 방식으로 읽는다.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import fetch_genrank as g

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "genrank"
CATEGORIES = ["products-food", "products-health-vitamins", "products-health-sports-nutrition", "products-baby-food"]
BULK = 50


def list_questions(key):
    out, offset = [], 0
    while True:
        d = g.get(f"/categories/{key}/questions", limit=200, offset=offset)
        qs = (d or {}).get("questions", [])
        out += [{"slug": q["slug"], "text": q["text"], "intent": q.get("intent"), "topic": q.get("topic"), "category": key} for q in qs if q.get("status") == "active" and not q.get("region_id")]
        offset += len(qs)
        if not qs or offset >= (d or {}).get("total", 0):
            return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--key-file")
    a = ap.parse_args(argv)
    g.KEY = (Path(a.key_file).read_text(encoding="utf-8-sig") if a.key_file else os.environ.get("GENRANK_API_KEY", "")).strip()
    if not g.KEY:
        print("GENRANK_API_KEY 환경 변수가 없습니다.", file=sys.stderr)
        return 1
    try:
        runs = g.get("/runs")
        week = sorted(r["week_start"] for r in runs["runs"] if r["status"] == "completed" and r["scope"] == "national")[-1]
        questions, seen = [], set()
        for key in CATEGORIES:
            for q in list_questions(key):
                if q["slug"] not in seen:
                    seen.add(q["slug"])
                    questions.append(q)
        g.save(OUT / "questions_food.json", {"week": week, "categories": CATEGORIES, "questions": questions})
        print(f"질문 {len(questions)}개, 가장 최근 주 {week}", flush=True)
        todo = [q["slug"] for q in questions if not g.ai_count(OUT / "results" / q["slug"] / f"{week}.json")]
        print(f"받을 질문 {len(todo)}개", flush=True)
        for i in range(0, len(todo), BULK):
            part = todo[i:i + BULK]
            d = g.get("/questions/results", slugs=",".join(part))
            for r in (d or {}).get("results", []):
                if r.get("responses"):
                    g.save(OUT / "results" / r["question"]["slug"] / f"{r['week_start']}.json", r)
            print(f"받음: {min(i + BULK, len(todo))}/{len(todo)} (없는 질문 {len((d or {}).get('missing', []))}개)", flush=True)
    except g.Stop as err:
        print(err, file=sys.stderr)
        return 2
    except (g.FetchError, KeyError, TypeError) as err:
        print(f"받다가 멈춥니다. 받은 것은 그대로입니다. {g.redact(err)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
