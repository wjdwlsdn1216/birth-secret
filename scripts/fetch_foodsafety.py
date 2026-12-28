"""식품안전나라 공개 API에서 등록 기록 전체 파일을 받아 data/foodsafety/raw/에 둔다.

받는 것 (서비스마다 CSV 한 파일, gzip)
- C005 바코드연계제품정보: 바코드, 품목보고번호, 제품명, 제조사명, 식품 유형
- I2570 유통바코드: 바코드, 품목보고번호, 제품명, 회사명
- I1250 식품(첨가물)품목제조보고: 품목보고번호, 인허가번호(11자리), 제품명, 업소명

쓰는 법
  python scripts/fetch_foodsafety.py            # C005, I2570
  python scripts/fetch_foodsafety.py I1250

쓰는 경로: http://openapi.foodsafetykorea.go.kr/api/{인증키}/{서비스}/file
쪽 단위 호출(…/json/1/1000)은 한 시간에 100번까지만 되어 전체를 받는 데 맞지 않는다.
키는 환경 변수 FOODSAFETY_KEY, 없으면 저장소 밖 .private/foodsafety_key.txt에서 읽는다. 화면이나 기록에 찍지 않는다.
받은 원본은 저장소에 올리지 않는다(.gitignore).
"""
import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "foodsafety" / "raw"
HOST = "http://openapi.foodsafetykorea.go.kr/api"


def read_key():
    key = os.environ.get("FOODSAFETY_KEY", "").strip()
    if key:
        return key
    for up in (ROOT.parent.parent, ROOT.parent, ROOT):
        f = up / ".private" / "foodsafety_key.txt"
        if f.exists():
            return f.read_text(encoding="utf-8").strip()
    sys.exit("키가 없습니다. FOODSAFETY_KEY 또는 .private/foodsafety_key.txt")


def fetch(service, key):
    RAW.mkdir(parents=True, exist_ok=True)
    out = RAW / f"{service}.csv.gz"
    tmp = RAW / f"{service}.csv.gz.tmp"
    try:
        with urllib.request.urlopen(f"{HOST}/{key}/{service}/file", timeout=120) as r:
            kind = r.headers.get("Content-Type", "")
            if "gzip" not in kind:
                raise RuntimeError(f"파일이 아닌 응답({kind}): {r.read(200).decode('utf-8', 'replace')}")
            modified = r.headers.get("Last-Modified", "")
            sha, size = hashlib.sha256(), 0
            with open(tmp, "wb") as w:
                while True:
                    part = r.read(1 << 20)
                    if not part:
                        break
                    w.write(part)
                    sha.update(part)
                    size += len(part)
    except Exception as e:
        sys.exit(f"{service} 받지 못함: {str(e).replace(key, '***')}")
    tmp.replace(out)
    meta = {"service": service, "bytes": size, "sha256": sha.hexdigest(), "last_modified": modified, "fetched": time.strftime("%Y-%m-%d %H:%M:%S")}
    (RAW / f"{service}.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{service}: {size:,}바이트, 기관이 고친 날 {modified}", flush=True)


if __name__ == "__main__":
    k = read_key()
    for s in sys.argv[1:] or ["C005", "I2570"]:
        fetch(s, k)
