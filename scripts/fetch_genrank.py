"""GenRank.com API v2에서 data/makers.json에 적힌 질문의 답 원문을 받아 data/genrank/results/{질문}/{주}.json에 둔다.

키는 환경 변수 GENRANK_API_KEY, 또는 --key-file로 준 파일에서만 읽는다. 이미 받은 (질문, 주)는 다시 받지 않는다.
쓰는 경로: GET /api/v2/runs, GET /api/v2/questions/{slug}/results?week=… (모두 language=ko)
종료 코드: 0 모두 받음 / 1 시작하지 못함(키 없음, 키 거절) / 2 일부만 받음(받은 것은 남고, 다시 실행하면 이어서 받음)
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.genrank.com/api/v2"
OUT = ROOT / "data" / "genrank"
KST = timezone(timedelta(hours=9))
MAX_WAIT = 300  # 이보다 오래 기다리라고 하면 하루 한도를 다 쓴 것으로 본다
TRIES = 4
KEY = ""


class FetchError(RuntimeError):
    """이 요청 하나를 받지 못했다."""


class Stop(FetchError):
    """키 거절이나 한도 초과. 더 불러도 소용없다."""


def redact(text):
    return str(text).replace(KEY, "***") if KEY else str(text)


def pause_seconds(now=None):
    """등록 키는 분당 30건, 일요일(KST)은 분당 10건."""
    return 6.5 if (now or datetime.now(KST)).astimezone(KST).weekday() == 6 else 2.5


def retry_after(headers, body):
    """429가 알려 준 대기 시간(초). 본문, 머리글 차례로 찾고 없으면 60."""
    for pick in (lambda: json.loads(body)["retry_after_seconds"], lambda: headers.get("Retry-After")):
        try:
            return max(0.0, float(pick()))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return 60.0


def get(path, **params):
    """JSON을 돌려준다. 404는 None."""
    params["language"] = "ko"
    req = urllib.request.Request(f"{BASE}{path}?{urllib.parse.urlencode(params)}", headers={"Authorization": f"Bearer {KEY}", "User-Agent": "siblings/0.1"})
    last = ""
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
            time.sleep(pause_seconds())
            return data
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", "replace")
            last = f"HTTP {err.code} {redact(body[:200])}"
            if err.code == 404:
                time.sleep(pause_seconds())
                return None
            if err.code in (401, 403):
                raise Stop(f"키가 거절됐습니다. {path}: {last}") from None
            if err.code == 429:
                wait = retry_after(err.headers, body)
                if wait > MAX_WAIT:
                    raise Stop(f"한도를 다 썼습니다. {wait:.0f}초 뒤에 다시 받을 수 있습니다.") from None
                print(f"분당 한도에 걸려 {wait:.0f}초 기다립니다.", flush=True)
                time.sleep(wait + 1)
                continue
            if err.code < 500:
                break
        except (OSError, ValueError) as err:
            last = f"{type(err).__name__}: {redact(err)}"
        if attempt < TRIES - 1:
            time.sleep(5 * (attempt + 1))
    raise FetchError(f"{path}: {last}")


def save(path, obj):
    """다 쓴 뒤 이름을 바꾼다. 중간에 끊겨도 반쪽 파일이 남지 않는다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def week_span(first, last):
    """첫 주부터 마지막 주까지 7일 간격. /runs는 최근 주만 알려 주므로 지난 주는 직접 센다."""
    day, out = date.fromisoformat(first), []
    while day.isoformat() <= last:
        out.append(day.isoformat())
        day += timedelta(days=7)
    return out


def ai_count(path):
    """받아 둔 파일에 든 AI가 몇 종인지. 없거나 깨졌으면 0."""
    try:
        return len({r["model_id"] for r in json.loads(path.read_text(encoding="utf-8"))["responses"]})
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def main(argv=None):
    global KEY
    ap = argparse.ArgumentParser()
    ap.add_argument("--key-file")
    a = ap.parse_args(argv)
    KEY = (Path(a.key_file).read_text(encoding="utf-8-sig") if a.key_file else os.environ.get("GENRANK_API_KEY", "")).strip()
    if not KEY:
        print("GENRANK_API_KEY 환경 변수가 없습니다.", file=sys.stderr)
        return 1
    fields = json.loads((ROOT / "data" / "makers.json").read_text(encoding="utf-8"))["fields"]
    try:
        runs = get("/runs")
        weeks = sorted({r["week_start"] for r in runs["runs"] if r["status"] == "completed" and r["scope"] == "national"})
        save(OUT / "runs.json", runs)
        failed = []
        for f in fields:
            for q in f["questions"]:
                for w in week_span(f["since"], weeks[-1]):
                    p = OUT / "results" / q / f"{w}.json"
                    if ai_count(p):
                        continue
                    try:
                        d = get(f"/questions/{q}/results", week=w)
                    except Stop:
                        raise
                    except FetchError as err:
                        failed.append(f"{q} {w}")
                        print(f"받지 못함: {err}", file=sys.stderr)
                        continue
                    if (d or {}).get("responses"):
                        save(p, d)
                        print(f"받음: {q} {w}", flush=True)
                    elif w == weeks[-1]:
                        failed.append(f"{q} {w} (아직 답이 없음)")
    except Stop as err:
        print(err, file=sys.stderr)
        return 1 if "거절" in str(err) else 2
    except (FetchError, KeyError, TypeError) as err:
        print(f"목록을 받지 못해 멈춥니다. 전에 받은 자료는 그대로입니다. {redact(err)}", file=sys.stderr)
        return 2
    if failed:
        print("덜 받은 것: " + ", ".join(failed), file=sys.stderr)
        return 2
    print(f"가장 최근 주 {weeks[-1]}까지 모두 받아 두었습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
