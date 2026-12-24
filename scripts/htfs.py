"""건강기능식품 등록 제품(data/htfs/products.json)을 읽고, AI가 말한 이름이 그 가운데 어느 제품인지 가린다.

같은 상표라도 제품마다 만든 곳이 다르다. 그래서 형제는 상표가 아니라 제품으로 가른다.
- 등록 이름과 같으면 그 제품
- 등록 이름의 앞부분이면, 그렇게 시작하는 제품이 모두 한 곳일 때만 그 제품
- 상표만 말했거나 후보가 여러 곳이면 "제품을 특정할 수 없음"
"""
import json
import re
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "data" / "htfs"


def read(name, empty):
    p = DIR / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else empty


def norm(name, drop=""):
    """맞대기 위한 이름: 파는 회사 이름과 괄호 속, 띄어쓰기, 기호를 뺀다. 바이오틴과 비오틴은 같은 말로 본다."""
    name = re.sub(r"\([^)]*\)", "", name)
    if drop:
        name = re.sub(drop, "", name)
    return re.sub(r"[^0-9a-z가-힣+]", "", name.lower()).replace("바이오틴", "비오틴")


def resolve(name, regs, brand, drop):
    """AI가 말한 이름 하나를 제품으로. regs: [{"name", "no"}]. 돌려주는 것: ("product", 번호 앞 11자리) 또는 ("brand"|"unknown", None)"""
    n = norm(name, drop)
    if not n or n in {norm(c) for c in brand["core"]}:
        return "brand", None
    for test in (lambda r: r == n, lambda r: r.startswith(n)):
        keys = {x["no"] for x in regs if test(norm(x["name"], drop))}
        if keys:
            return ("product", keys.pop()) if len(keys) == 1 else ("brand", None)
    return "unknown", None
