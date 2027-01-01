"""뒷면 번호로 찾는 쪽(/scan/)과 가족 쪽(/family/)이 같은 업소를 두고 같은 말을 하게, 두 자료에서 'AI가 권한 제품'을 한 목록으로 모은다.

- 이름으로 맞춘 자료: data/scan/items.json (build_scan.py). 먹을거리 질문 전체, 가장 최근 주
- 가족 자료: data/siblings.json (build_data.py). 번호를 손으로 확인한 제품, 여러 주
같은 등록 제품(업소번호와 뒷번호)에 이어진 이름들은 한 제품으로 센다. 화면의 "AI가 권한 제품 N개"는 모두 여기서 나온 목록의 길이다.
"""
import html
import json
import re

from build_scan import ROOT, brand_names, bundles, core

DATA = ROOT / "data" / "scan"
read = lambda name: json.loads((DATA / name).read_text(encoding="utf-8"))
plain0 = lambda t: t.lstrip("0") or "0"
_kept = {}


def once(name, make):
    if name not in _kept:
        _kept[name] = make()
    return _kept[name]


def homes():
    """업소번호 → data/scan/homes의 줄. 번호 차례."""
    return once("homes", lambda: dict(sorted((h, v) for d in "0123456789" for h, v in read(f"homes/{d}.json").items())))


def items():
    return once("items", lambda: read("items.json"))


def siblings():
    return once("siblings", lambda: json.loads((ROOT / "data" / "siblings.json").read_text(encoding="utf-8")))


def tidy(say, cut=""):
    """답에서 자른 말을 화면에 옮길 꼴로. 낱말은 그대로 두고, 웹 표시(&amp;), 출처 꼬리([mt.co.kr]), 표의 칸 줄(|)과 목록 별표만 읽는 글로 바꾼다. 잘린 쪽에는 …을 붙인다."""
    say = re.sub(r"\s*\(\[[^\]]*\]\)", "", html.unescape(say)).replace("*", " ")
    say = re.sub(r"\s*\|\s*", " / ", say)
    say = re.sub(r"\s+", " ", say).strip(" /")
    return ("…" if "<" in cut else "") + say + ("…" if ">" in cut else "") if say else ""


def by_name(h):
    """이름으로 맞춘 자료에서 이 업소의 AI가 권한 제품. 답은 인용이 있는 것부터."""
    book, out = items()["items"], []
    for slugs in bundles(book, homes().get(h, {}).get("ai", []), h):
        asks = sorted((a for s in slugs for a in book[s]["asks"]), key=lambda a: (["문장", "제목", "표", "링크", "없음"].index(a[4]), a[0], a[1]))
        q, seen = [], set()
        for a in asks:
            text = tidy(a[3], a[5] if len(a) > 5 else "")
            if tuple(a[:3]) not in seen:  # 한 답이 맛 이름 둘을 말해도 한 번만 싣는다
                seen.add(tuple(a[:3]))
                q.append([a[0], a[1], text, a[2]])
        regs = {r[1][11:]: r[0] for s in slugs for r in book[s]["regs"] if r[2] == h}
        out.append({"names": [[s, book[s]["name"]] for s in slugs], "regs": regs, "named": set(regs), "q": q, "kin": None})
    return out


def by_family(h):
    """가족 자료에서 이 번호의 AI가 권한 제품. 상표만 말하고 제품을 말한 답이 없는 것은 넣지 않는다."""
    d, out = siblings(), []
    fam = d["families"].get(h)
    if not fam or not fam["number"]:
        return out
    for m in fam["members"]:
        if not m["n"]:
            continue
        who = d["members"][m["id"]]
        weeks = d["fields"][who["field"]]["weeks"]
        said = sorted((s for s in d["says"] if s["member"] == m["id"] and h in s["on"]), key=lambda s: len(s["text"]))
        longest = {(s["q"], s["ai"], s["week"]): s for s in said}  # 한 답에서 두 줄을 딴 것은 긴 것 하나만
        q = [[s["q"], s["ai"], s["text"], s["week"]] for s in d["says"] if longest.get((s["q"], s["ai"], s["week"])) is s]
        out.append({"names": [[m["gr"], m["name"]]], "regs": {r["tail"]: r["reg_name"] for r in who["regs"] if r["no"] == h}, "named": set(), "q": q, "kin": [m["n"], weeks[0], weeks[-1]]})
    return out


def together(h):
    """이 업소의 AI가 권한 제품 전부. 같은 등록 제품에 이어진 것은 하나로 합친다. 이름은 번호를 확인한 가족 자료의 것이 먼저. 답이 많은 것부터.

    줄마다 names [[slug, 이름]…], regs {뒷번호: 등록 제품명}, named(regs 가운데 번호를 확인하지 않고 이름으로만 이은 뒷번호), q [[질문, AI, 인용, 주]…], kin [답 수, 첫 주, 마지막 주] 또는 None.
    """
    out = by_family(h)
    for x in by_name(h):
        same = [y for y in out if {plain0(t) for t in x["regs"]} & {plain0(t) for t in y["regs"]}]
        if not same:
            out.append(x)
            continue
        y = same[0]
        for z in [x] + same[1:]:
            y["names"] += [n for n in z["names"] if n not in y["names"]]
            have = {plain0(t) for t in y["regs"]}
            more = {t: n for t, n in z["regs"].items() if plain0(t) not in have}
            y["regs"] |= more
            y["named"] |= z["named"] & set(more)
            told = {(a[0], a[1], a[3]): a for a in z["q"] + y["q"] if a[2]}  # 같은 질문, AI, 주의 답은 하나만. 인용이 있는 것, 그 가운데 먼저 있던 것
            y["q"] = sorted(({(a[0], a[1], a[3]): a for a in z["q"]} | {(a[0], a[1], a[3]): a for a in y["q"]} | told).values(), key=lambda a: (not a[2], [-int(n) for n in a[3].split("-")]))
            y["kin"] = y["kin"] or z["kin"]
            if z is not x:
                out.remove(z)
    return sorted(out, key=lambda x: (-(x["kin"] or [0])[0], -len(x["q"]), x["names"][0][1]))


def finding(h):
    """이 업소에서 찾은 것: 상표가 둘 이상일 때만. brands AI가 권한 제품의 상표들(brand_rule), q 그 답이 가장 많이 나온 질문, told 그 제품을 권한 답의 수, named 그 가운데 본문에 업소 이름(call)이 글자 그대로 나온 답의 수.

    답은 두 자료의 것을 (질문, AI, 주)로 겹치지 않게 합친다. 원문을 읽는 일은 build_scan.py와 build_data.py가 했다.
    """
    brands = brand_names([x["names"][0][1] for x in recommended()[h]])
    if len(brands) < 2:
        return None
    v, fam, book = homes()[h], siblings()["families"].get(h) or {}, items()["items"]
    told = {(a[0], a[1], a[2]) for s in v["ai"] for a in book[s]["asks"]} | {tuple(a) for a in fam.get("told", [])}
    named = {tuple(a) for a in v.get("found", {}).get("named", [])} | {tuple(a) for a in fam.get("named", [])}
    slugs = [a[0] for a in told]
    top = min(set(slugs), key=lambda s: (-slugs.count(s), s))  # 그 답이 가장 많이 나온 질문. 수 옆에 다는 GenRank 링크가 간다
    return {"brands": brands, "told": len(told), "named": len(named & told), "call": core(v["name"]), "q": top}


def question(slug):
    """질문 글. 두 자료 어느 쪽에 있어도 찾는다."""
    q = items()["questions"].get(slug)
    return q or siblings()["questions"][slug]["text"]


def recommended():
    """AI가 권한 제품이 있는 업소 → together의 목록."""
    def make():
        keys = {h for h, v in homes().items() if v["ai"]} | {k for k, f in siblings()["families"].items() if f["number"] and k in homes()}
        return {h: x for h in sorted(keys) if (x := together(h))}
    return once("all", make)
