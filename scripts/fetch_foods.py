"""국물 같은 일반식품의 번호를 식품안전나라 Open API로 맞대는 틀. 키(FOODSAFETY_KEY)가 없으면 까닭을 적고 건너뛴다.

쓰려면 https://www.foodsafetykorea.go.kr/api/ 에서 I1250(식품 품목제조보고)을 신청한다. 아직 실제 키로 돌려 보지 못했다.
주소 꼴: http://openapi.foodsafetykorea.go.kr/api/키/I1250/json/1/100/PRDLST_NM=제품이름
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "http://openapi.foodsafetykorea.go.kr/api"


def compare(reg, rows):
    """등록 이름과 번호가 같은 줄이 있으면 '같음', 이름은 같은데 앞 11자리가 다르면 '번호 다름', 없으면 '못 찾음'."""
    squash = lambda x: re.sub(r"\W", "", x or "")
    same = [r for r in rows if squash(r.get("PRDLST_NM")) == squash(reg["reg_name"])]
    if any(str(r.get("PRDLST_REPORT_NO", "")).startswith(reg["no"]) for r in same):
        return "같음"
    return "번호 다름" if same else "못 찾음"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    key = os.environ.get("FOODSAFETY_KEY", "").strip()
    if not key:
        print("FOODSAFETY_KEY가 없어 일반식품 번호 대조를 건너뜁니다. 지금 번호는 2026-12-24에 조회 화면과 실물 포장에서 확인한 것입니다.")
        return 0
    makers, out = json.loads((ROOT / "data" / "makers.json").read_text(encoding="utf-8")), []
    for m in makers["members"]:
        for r in m["regs"] if m["field"] == "coin" else []:
            try:
                with urllib.request.urlopen(f"{API}/{urllib.parse.quote(key)}/I1250/json/1/100/PRDLST_NM={urllib.parse.quote(r['reg_name'])}", timeout=40) as res:
                    rows = (json.load(res).get("I1250") or {}).get("row") or []
                state = compare(r, rows)
            except (OSError, ValueError) as err:
                state = f"받지 못함 ({type(err).__name__})"
            print(f"{state}: {r['label']} {r['no']}{r['tail']}")
            out.append({"label": r["label"], "no": r["no"] + r["tail"], "state": state})
            time.sleep(.3)
    (ROOT / "data" / "foods").mkdir(exist_ok=True)
    (ROOT / "data" / "foods" / "compare.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return 3 if any(x["state"] == "번호 다름" for x in out) else 0


if __name__ == "__main__":
    sys.exit(main())
