"""AI 답에 나온 건강기능식품 상표의 등록 제품을 공공데이터포털에서 받아 data/htfs/products.json에 둔다. 손으로 적은 번호(makers.json)와도 맞댄다.

python scripts/fetch_htfs.py --key-file 키파일경로        또는 환경 변수 DATAGOKR_KEY
자료: 식품의약품안전처 건강기능식품정보 https://www.data.go.kr/data/15056760/openapi.do (이용허락범위 제한 없음, 하루 10,000건)

종료 코드: 0 받음, 또는 키가 없어 건너뜀 / 2 받지 못함(전에 받은 파일은 그대로) / 3 받았지만 손으로 적은 번호와 다른 것이 있음
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import htfs  # noqa: E402

API = "https://apis.data.go.kr/1471000/HtfsInfoService03/getHtfsList01"
PAGE = 100
KEY = ""


class FetchError(RuntimeError):
    """받지 못했다. 까닭을 그대로 보여 준다."""


def read_key(path):
    """키는 파일이나 환경 변수에서만 읽는다. 파일에 이름=값 꼴로 적혀 있어도 된다."""
    raw = Path(path).read_text(encoding="utf-8-sig") if path else os.environ.get("DATAGOKR_KEY", "")
    line = next((x.strip() for x in raw.splitlines() if x.strip()), "")
    m = re.match(r"[A-Za-z_]+\s*[=:]\s*(\S.*)$", line)
    return (m.group(1) if m else line).strip("\"' ")


def redact(text):
    """오류 글에서 키를 가린다. 주소에 들어간 꼴(%2B 따위)도 함께 가린다."""
    text = str(text)
    for k in {KEY, urllib.parse.quote(KEY, safe=""), urllib.parse.unquote(KEY)} - {""}:
        text = text.replace(k, "***")
    return re.sub(r"(serviceKey=)[^&\s\"']+", r"\1***", text)


def items_of(data):
    """응답에서 (제품들, 전체 수). items가 [{item: {...}}], {item: [...]}, 빈 글자 어느 꼴이어도 읽는다."""
    top = data.get("response", data)
    head, body = top.get("header") or {}, top.get("body") or {}
    if str(head.get("resultCode", "00")) not in ("00", "0"):
        raise FetchError(f"{head.get('resultCode')} {head.get('resultMsg')}")
    raw = body.get("items") or []
    if isinstance(raw, dict):
        raw = raw.get("item") or []
    if isinstance(raw, dict):
        raw = [raw]
    return [x.get("item", x) for x in raw], int(body.get("totalCount") or 0)


def get(word, page):
    key = KEY if "%" in KEY else urllib.parse.quote(KEY, safe="")
    query = urllib.parse.urlencode({"Prduct": word, "type": "json", "numOfRows": PAGE, "pageNo": page})
    last = ""
    for attempt in range(3):
        try:
            with urllib.request.urlopen(f"{API}?serviceKey={key}&{query}", timeout=40) as r:
                text = r.read().decode("utf-8", "replace")
            try:
                return items_of(json.loads(text))
            except ValueError:  # 키가 틀리면 JSON이 아니라 XML로 까닭이 온다
                why = re.search(r"<(?:returnAuthMsg|errMsg|resultMsg)>([^<]+)", text)
                raise FetchError(f"JSON이 아닌 답: {why.group(1) if why else text[:120]}") from None
        except urllib.error.HTTPError as err:
            last = f"HTTP {err.code} {err.read().decode('utf-8', 'replace')[:160]}"
            if err.code in (401, 403):
                break
        except OSError as err:
            last = f"{type(err).__name__}: {err}"
        time.sleep(3 * (attempt + 1))
    raise FetchError(f"“{word}” {page}쪽: {last}")


def fetch(brands):
    """상표마다 찾는 말로 끝 쪽까지 받는다. 이름이 상표와 맞는 제품만 남긴다."""
    out, seen = {}, {}
    for b in brands:
        for word in b["search"]:
            page, got = 1, 0
            while True:
                rows, total = get(word, page)
                got += len(rows)
                for r in rows:
                    no, name = re.sub(r"\D", "", str(r.get("STTEMNT_NO") or "")), (r.get("PRDUCT") or "").strip()
                    if len(no) > 11 and re.search(b["names"], name):
                        out[no] = {"no": no[:11], "tail": no[11:], "name": name, "maker": (r.get("ENTRPS") or "").strip(), "date": str(r.get("REGIST_DT") or ""), "brand": b["brand"]}
                if got >= total or not rows:
                    break
                page += 1
                time.sleep(.2)
            seen[word] = total
            print(f"“{word}” {total}건", flush=True)
            time.sleep(.2)
    return [out[k] for k in sorted(out)], seen


def compare(makers, products):
    """손으로 적은 건강기능식품 번호를 받은 자료와 맞댄다."""
    by = {p["no"] + p["tail"]: p for p in products}
    names = {}
    for p in products:
        names.setdefault(htfs.norm(p["name"]), []).append(p)
    fields = {f["id"] for f in makers["fields"] if f["shape"] in ("stick", "capsule")}
    rows = []
    for m in makers["members"]:
        for r in m["regs"] if m["field"] in fields else []:
            p = by.get(r["no"] + r["tail"])
            other = [x for x in names.get(htfs.norm(r["reg_name"]), []) if x["no"] != r["no"]]
            state = "같음" if p and htfs.norm(p["name"]) == htfs.norm(r["reg_name"]) else "이름 다름" if p else "번호 다름" if other else "못 찾음"
            rows.append({"member": m["id"], "label": r["label"], "no": r["no"] + r["tail"], "state": state, "found": [f"{x['name']} {x['maker']} {x['no']}{x['tail']}" for x in ([p] if p else other)]})
    return rows


def save(name, obj):
    p = htfs.DIR / name
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    os.replace(tmp, p)


def main(argv=None):
    global KEY
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="건강기능식품 등록 제품 받기")
    ap.add_argument("--key-file", help="키가 적힌 파일. 없으면 환경 변수 DATAGOKR_KEY")
    try:
        KEY = read_key(ap.parse_args(argv).key_file)
    except OSError as err:
        print(f"키 파일을 읽지 못했습니다: {type(err).__name__}", file=sys.stderr)
        return 2
    if not KEY:
        print("DATAGOKR_KEY가 없어 건강기능식품 등록 제품 받기를 건너뜁니다. 전에 받은 data/htfs/products.json을 그대로 씁니다.")
        return 0
    makers = json.loads((htfs.DIR.parent / "makers.json").read_text(encoding="utf-8"))
    old = htfs.read("products.json", {"products": []})
    try:
        products, seen = fetch(htfs.read("queries.json", {})["brands"])
        if len(products) < len(old["products"]) * .8 or not products:
            raise FetchError(f"제품이 {len(old['products'])}개에서 {len(products)}개로 크게 줄었음")
    except FetchError as err:
        print(f"받지 못해 전에 받은 자료를 그대로 둡니다. {redact(err)}", file=sys.stderr)
        return 2
    rows = compare(makers, products)
    save("products.json", {"source": "https://www.data.go.kr/data/15056760/openapi.do", "fetched": date.today().isoformat(), "totals": seen, "products": products})
    save("compare.json", {"checked": date.today().isoformat(), "rows": rows})
    print(f"제품 {len(products)}개를 data/htfs/products.json에 두었습니다. 손으로 적은 번호와 맞댄 결과:")
    for r in rows:
        print(f"- {r['state']}: {r['label']} {r['no']}" + (f" / 받은 자료: {'; '.join(r['found'][:3])}" if r["state"] != "같음" else ""))
    return 3 if any(r["state"] in ("이름 다름", "번호 다름") for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
