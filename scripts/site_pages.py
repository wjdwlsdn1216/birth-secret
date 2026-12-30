"""쪽 본문. 첫 화면, 분야, 쌍, 질문, 번호(가족), 맞대기, 수첩, 번호 위치, 찾은 것, 방법."""
import json
import re

import scan_join
import site_home
import site_scan
from site_art import TONE, TONES, back, dot, front, ic, ring, seal, shut, where_svg
from site_core import FOOD_VIEW, HF_VIEW, HONEST, NAME, SHOT, cell, e, family_url, field_url, gr_category, gr_entity, gr_entity_url, gr_q, gr_q_url, group, home_url, josa, load, out_text, page, pair_url, photo, q_url, ro, ROOT, scan_facts, section, sources, span, url

HEALTH_EXTRA = {"20060020008"}  # AI 추천 제품은 없지만 회사를 아는 건강기능식품 업소
PACK = {"cup": "컵", "carton": "팩", "coin": "봉지"}  # 그림으로 그린 포장을 부르는 말. 나머지는 상자
LEAD = {"coffee": ("maxim", "cofftown"), "protein": ("selex", "takefit"), "coin": ("yondu", "haetong")}  # 분야마다 먼저 보일 쌍. 없으면 가장 자주 함께 나온 쌍
TITLE = {  # 맞대기 전의 제목을 따로 적은 쌍
    ("maxim", "cofftown"): "맥심 T.O.P와 서울우유 커피타운, <br>둘이 형제라고요?",
    ("selex", "takefit"): "매일 셀렉스와 남양 테이크핏 맥스, <br>둘이 형제라고요?",
}
COUNT = {5: "다섯", 6: "여섯", 7: "일곱", 8: "여덟", 9: "아홉"}
LEVEL = {"direct": "식품안전나라에서 직접 조회", "retail": "판매 페이지의 상품고시에서 읽음", "label": "실물 포장 확인"}


def d_members():
    return load()["members"].values()


def member(i):
    return load()["members"][i]


def field(i):
    return load()["fields"][i]


def names(p):
    return member(p["a"])["name"], member(p["b"])["name"]


def asked(p):
    """이 쌍의 편수를 센 질문들."""
    return field(p["field"])["questions"]


def judged(p):
    """컵커피와 단백질 음료: 실물을 보지 않고 등록 기록으로만 견준 분야. 말과 단서를 더 조심해서 적는다."""
    return bool(field(p["field"]).get("judged"))


def lead(f):
    """그 분야에서 먼저 보일 쌍."""
    d = load()["pairs"]
    return next((d[s] for s in f["pairs"] if (d[s]["a"], d[s]["b"]) == LEAD.get(f["id"])), d[f["pairs"][0]])


def many_homes(p):
    """다른 업소에도 등록된 제품이면, 손에 든 것의 번호가 다를 수 있다고 말한다."""
    out, pack = [], field(p["field"])["pack"]
    for s in "ab":
        if len(homes_of(p, s)) > 1:
            out.append(f'{e(josa(p["reg_" + s]["label"], "은는"))} 다른 업소에도 등록된 제품이라, 내 {pack}의 번호는 뒷면에서 확인하세요.')
    return " ".join(out)


def caveat(p, sold=True):
    """등록 기록으로만 견준 쌍에 늘 붙이는 단서. sold가 거짓이면 판매원 줄(sold_by)에 이미 적힌 말은 되풀이하지 않는다."""
    notes = [x["note"] for x in (member(p[s])["listing"] for s in "ab") if x and x["note"] and (sold or not x["seller"])]
    seen = all(member(p[s])["listing"] for s in "ab")
    when = "2026년 12월 26일에 본 등록 기록과 온라인몰 상품 정보 기준입니다." if seen else "2026년 12월 26일 식품안전나라 등록 기록 기준입니다. 지금 그곳에서 만들고 있다는 뜻은 아닙니다."
    return " ".join(filter(None, [when, *notes, "실제 제조원은 제품 뒷면에서 확인하세요.", many_homes(p), f'실물 {josa(field(p["field"])["pack"], "은는")} 보지 않았습니다.']))


CARE = "등록 기록 기준이며, 실제 제조원은 제품 뒷면에서 확인하세요."  # 맞대기 단추 밑과, 맞대기 화면에서 견준 결과에 붙는 한 문장


def paper_care(p):
    """형제 확인서에 적는 단서. 무엇을 보고 견줬는지, 언제 본 것인지."""
    days = sorted({p["reg_" + s]["checked"] for s in "ab"})
    what = "판매 페이지의 상품고시" if not is_number(p) else "등록 기록과 온라인몰 상품 정보" if all(member(p[s])["listing"] for s in "ab") else "등록 기록"
    return f"{what} 기준({', '.join(days)} 확인). {'지금 파는 상자에는 다르게 적혀 있을 수 있습니다.' if not is_number(p) else '실제 제조원은 제품 뒷면에서 확인하세요.'}"


def sold_by(p):
    """판매원 줄을 읽은 라벨이 있으면 숨기지 않고 결과 바로 아래에 적는다."""
    return "".join(f'<p class="small sold"><b>확인한 {e(x["name"])} 라벨에는 {e(x["seller"])}으로 적혀 있습니다.</b></p><p class="small sold">{e(x["note"])} <a href="{e(x["source"])}">온라인몰 상품 정보</a>, {x["checked"]}에 봄.</p>' for x in (member(p[t])["listing"] for t in "ab") if x and x["seller"])


def listings(p):
    """온라인몰 상품 정보에서 읽은 것. 칸 이름(제조원, 생산자)은 그 화면에 적힌 대로 옮기고, 못 본 줄은 못 봤다고 적는다."""
    got = [x for x in (member(p[s])["listing"] for s in "ab") if x]
    if not got:
        return ""
    said = " ".join(f'{e(x["what"])}에는 {e(josa(x["row"], "이가"))} {e(x["maker"])}{ro(x["maker"])[len(x["maker"]):]} 적혀 있습니다.' + (f' {e(x["seller"])}으로 적혀 있습니다.' if x["seller"] else " 판매원 줄은 보지 못했습니다.") for x in got)
    return f'<h3>온라인몰 상품 정보에서도 확인했습니다</h3><p>{said}</p><p class="links">{"".join(f"<a href={chr(34)}{e(x["source"])}{chr(34)}>{e(x["name"])} 상품 정보</a>" for x in got)}</p><p class="small">롯데마트 제타, {got[0]["checked"]}에 봄. {" ".join(e(x["note"]) for x in got if x["note"])}</p>'


def is_number(p):
    return field(p["field"])["rule"] == "number"


def short(maker):
    """봉지에 찍힌 글자(F1, F2)가 있으면 그것, 없으면 업소 이름."""
    m = re.search(r"F\d$", maker)
    return m[0] if m else maker


def homes_of(p, side):
    """견준 제품과 맛 이름이 같은 등록이 올라 있는 곳 전부: {번호 앞 11자리: 등록 기록}. 견준 번호가 맨 앞."""
    r = p["reg_" + side]
    out = {r["no"]: r}
    for x in member(p[side])["regs"]:
        if x["no"] and x["taste"] == r["taste"]:
            out.setdefault(x["no"], x)
    return out


def two_homes(p, near=True):
    """둘 가운데 다른 번호도 가진 이름이 있으면 그 말을 한다. near가 참이면 맛 이름이 같은 다른 등록부터, 그 다음 이름만 비슷한 것."""
    out, f = [], field(p["field"])
    for side in "ab":
        here, same, places = p["reg_" + side], homes_of(p, side), {}
        for no, r in list(same.items())[1:] if near else []:
            who = f'{e(josa(here["label"], "은는"))} {e(r["maker"])}에도 올라 있습니다.' if r["label"] == here["label"] else f'이름이 비슷한 ‘{e(r["label"])}’도 {e(r["maker"])}에 올라 있습니다.'
            out.append(f'{who} {f["pack"]}에서 쓸 번호가 <b class="num">{no}</b>{ro(no)[11:]} 시작하면 이 짝과는 번호가 다릅니다.')
        for r in member(p[side])["regs"]:
            if r["no"] and r["taste"] != here["taste"]:
                places.setdefault(r["label"], {}).setdefault(r["no"], r["maker"])
        groups = {}  # 올라 있는 곳이 같은 이름끼리 묶는다. 견준 번호와 같은 곳도 빼지 않고 적는다
        for label, at_ in places.items():
            if set(at_) != {p["key"]}:
                groups.setdefault(tuple(sorted(at_.items())), []).append(label)
        for at_, labels in groups.items():
            firms = {re.sub(r"F\d$", "", m) for _, m in at_}
            where = e(at_[0][1]) + "".join(f"과 {short(m)}" for _, m in at_[1:]) if len(at_) == 2 and len(firms) == 1 else ", ".join(e(m) for _, m in at_)
            many = {2: " 두 곳", 3: " 세 곳", 4: " 네 곳"}.get(len(at_), "")
            nos = ", ".join(f'<b class="num">{no}</b>' for no, _ in at_)
            kind = "다른 제품이고 " if f["by_product"] else ""
            out.append(f'이름이 비슷한 {e(josa(", ".join(labels), "은는"))} {kind}{where}{many}에 올라 있습니다({nos}).')
    for side in "ab":  # 번호는 아직 못 읽었지만 다른 곳에도 올라 있는 것
        r = p["reg_" + side]
        if r.get("elsewhere"):
            out.append(f'{e(josa(r["label"], "은는"))} {e(r["elsewhere"])}에도 올라 있습니다. 그쪽 번호는 아직 자료에 없습니다.')
    return out


def both_elsewhere(p):
    """두 제품이 견준 번호 말고도 함께 올라 있는 곳. 두 봉지가 모두 거기서 나왔으면 그때도 형제다."""
    a, b = homes_of(p, "a"), homes_of(p, "b")
    return [x for no, x in a.items() if no in b and no != p["key"]]


def line_name(p, side, r):
    """등록 이름에서 맛 이름을 뗀 줄 이름: '연두링 구운멸치디포리' → '연두링'."""
    return " ".join(w for w in r["reg_name"].split() if re.sub(r"[^0-9A-Za-z가-힣+]", "", w) not in r["taste"])


def bag_check(p):
    """이 이름이 두 곳 넘게 올라 있을 때: 내 봉지에서 읽은 것을 누르면 그 봉지의 판정이 나온다. 스크립트 없이 열린다."""
    f, d, out = field(p["field"]), load(), []
    for side, other in (("a", "b"), ("b", "a")):
        homes, r, you = homes_of(p, side), p["reg_" + side], p["reg_" + other]["label"]
        if r.get("elsewhere"):
            out.append(f'<div class="twin"><p><b>{e(josa(r["label"], "은는"))} {e(r["elsewhere"])}에도 올라 있어 {f["pack"]}의 번호를 봐야 합니다.</b> 그쪽 번호는 아직 자료에 없습니다. <a href="{url("check/")}">내 {f["pack"]}의 번호 맞대기</a></p></div>')
        if len(homes) < 2:
            continue
        marks = all(short(x["maker"]) != x["maker"] for x in homes.values())
        rows = []
        for no, x in homes.items():
            same_firm = d["companies"].get(no) and d["companies"].get(no) == d["companies"].get(p["key"])
            said = "형제입니다. 이 짝과 번호 앞 11자리가 같습니다." if no == p["key"] else "사촌입니다. 회사는 같지만 이 짝과는 번호가 다릅니다." if same_firm else "이 짝과는 번호가 다른 곳입니다."
            rows.append(f'<details name="bag-{e(p["slug"])}-{side}"><summary>{e(short(x["maker"]) if marks else x["maker"])}</summary><p><b>{said}</b> 등록 이름 ‘{e(x["reg_name"])}’, <b class="num">{no}</b> {x["tail"]}, {e(x["maker"])}.</p></details>')
        ask = f'내 {f["pack"]} 소비기한 옆 글자를 누르세요. 글자가 없으면 번호 앞 11자리를 봅니다. <a href="{url("where/")}#f2">사진으로 보기</a>' if marks else "뒷면의 제조업소를 읽고 눌러 보세요."
        count = {2: "두 곳", 3: "세 곳", 4: "네 곳"}.get(len(homes), "여러 곳")
        what = f'‘{e(r["label"])}’{josa(r["label"], "은는")[-1]}' if len({x["label"].replace(" ", "") for x in homes.values()}) == 1 else f'{e(member(p[side])["name"])}의 ‘{e(r["taste"])}’ 맛은'
        head = f'{what} {count}에 올라 있어 {f["pack"]}의 번호를 봐야 합니다.'
        if marks:
            here = short(r["maker"])
            head = f'{what} 같은 회사의 {count[:-1]}업소({", ".join(short(x["maker"]) for x in homes.values())})에 올라 있습니다.'
            lines = {short(x["maker"]): line_name(p, side, x) for x in homes.values()}
            ask = "".join(f"{k} 쪽 등록 이름은 ‘{e(v)}’입니다. " for k, v in lines.items() if k != here and v and v != lines[here]) + ask
        shared = both_elsewhere(p)
        tail = f'상대 {josa(f["pack"], "이가")} {short(p["reg_" + other]["maker"])}일 때의 판정입니다. 두 {josa(f["pack"], "이가")} 모두 {", ".join(short(x["maker"]) for x in shared)}면 형제입니다. <a href="{url("check/")}">번호 둘을 직접 맞대 보세요.</a>' if shared else f'{e(josa(you, "과와"))} 견준 판정입니다.'
        out.append(f'<div class="twin bag"><p><b>{head}</b> {ask}</p>{"".join(rows)}<p class="small">{tail}</p></div>')
    return "".join(out)


# 무엇을 먼저 견주나: (할 일, 어디를 보나, 고르는 답 둘). firm은 회사를 모르는 번호일 때
ASKS = {
    "food": ("원재료명 앞쪽 다섯 가지를 견줍니다.", "많이 든 차례입니다.", "비슷합니다", "다릅니다"),
    "health": ("기능성분의 하루 양을 견줍니다.", "뒷면 ‘영양·기능정보’ 표에 있습니다.", "비슷합니다", "다릅니다"),
    "cosmetic": ("전성분 앞쪽 다섯 가지를 견줍니다.", "많이 든 차례입니다.", "비슷합니다", "다릅니다"),
    "firm": ("제조업소 이름을 견줍니다.", "뒷면 표의 ‘제조업소’ 줄입니다.", "같습니다", "다릅니다"),
}
PER = {"개": ("하나에 얼마인지 셉니다.", "개수"), "일": ("하루치가 얼마인지 셉니다.", "며칠 치"), "ml": ("100ml에 얼마인지 셉니다.", "용량(ml)")}


def ask(kind):
    """먼저 견줄 것 하나와 답 단추 둘. 고르면 아래 답이 바뀐다(app.js decide)."""
    what, where, yes, no = ASKS[kind]
    return f'<fieldset class="ask" data-ask="{kind}"><legend>{what}</legend><p class="small">{where}</p><div class="units"><label><input type="radio" name="like" value="yes"><span>{yes}</span></label><label><input type="radio" name="like" value="no"><span>{no}</span></label></div></fieldset>'


def todo(p):
    """형제인 것을 안 다음에 할 일 셋을 그 자리에서 끝낸다: 견주고, 값을 넣어 어느 쪽이 얼마 싼지 보고, 담거나 보낸다(app.js Buy). 분야마다 견줄 것과 세는 단위가 다르다."""
    f, said = field(p["field"]), load()["facts"]["price"]
    kind, by = {"sunscreen": ("cosmetic", "ml"), "collagen": ("health", "일"), "probiotics": ("health", "일"), "coffee": ("food", "ml"), "protein": ("food", "ml")}.get(f["id"], ("food", "개"))
    what, unit = PER[by]
    size = {s: member(p[s])["ml"].get(p["reg_" + s]["tail"], "") if by == "ml" else "" for s in "ab"}  # 라벨이나 상품 정보에서 확인한 용량만 미리 채운다
    row = lambda s, name: f'<div class="{s}"><b>{dot(s)}{e(name)}</b><label><span>값(원)</span><input data-n="p{s}" inputmode="numeric" maxlength="9" autocomplete="off" aria-label="{e(name)} 값(원)"></label><label><span>{unit}</span><input data-n="c{s}" inputmode="decimal" maxlength="9" autocomplete="off" aria-label="{e(name)} {unit}"{f' value="{size[s]}"' if size[s] else ""}></label></div>'
    first = ""
    if said and said["slug"] == p["slug"]:  # AI가 두 값을 다 적은 쌍은 넣기 전에도 답이 있다
        cost = {s: int(re.search(r"(\d[\d,]*)원/알", p["quote_" + s]["text"])[1].replace(",", "")) for s in "ab"}
        first = f'AI가 적은 값으로는 {e(names(p)[0 if cost["a"] < cost["b"] else 1])} 쪽이 하나에 {said["gap"]}원 쌉니다. 오늘 값을 넣으면 다시 셉니다.'
    return f"""<form class="buy" data-by="{by}" novalidate><ol class="todo">
<li>{ic("ingredient")}{ask(kind)}</li>
<li>{ic("price")}<fieldset class="cost"><legend>{what}</legend>{"".join(row(s, n) for s, n in zip("ab", names(p)))}{f'<p class="small">확인한 용량만 채워 두었습니다. 내 {f["pack"]}과 다르면 고치세요.</p>' if any(size.values()) else ""}</fieldset></li></ol>
<div class="ans"><span class="win" aria-hidden="true" hidden></span><div><p class="unit" role="status">{first}</p><p class="pick" role="status"></p></div></div><p class="small then" role="status"></p>
<p class="acts"><button type="button" class="go watch" data-watch="{e(p["slug"])}" data-both="{p["both"]}">이 쌍 담아 두기</button></p><p class="small kept" role="status"></p></form>"""


def costs(p):
    """AI가 둘 다 값을 적은 쌍이면 {"a": "279원/알", "b": "534원/알"}. 한쪽이라도 없으면 비운다."""
    said = re.findall(r"“[^”]+”(?: ([\d,]+)원)?", p["hook"])
    return {s: f"{c}원" + ("/알" if f"{c}원/알" in p["quote_" + s]["text"] else "") for s, c in zip("ab", said)} if all(said) else {}


def digits(p):
    """맞물리는 번호 두 줄. AI가 적은 값을 이름 옆에 남겨, 도장이 찍힌 화면에서도 값이 보이게 한다."""
    row = "".join(f'<li class="same" style="--i:{i}">{e(c)}</li>' for i, c in enumerate(p["key"]))
    what = "번호 앞 11자리" if is_number(p) else "화장품제조업자"
    won, (a, b) = costs(p), names(p)
    who = lambda s, name: f'<p class="who">{dot(s)}{e(name)}{f"<b>{won[s]}</b>" if won else ""}</p>'
    return f"""{who("a", a)}<div class="digits{"" if is_number(p) else " words"}" role="img" aria-label="두 제품의 {what}: {e(p['key'])}"><ol class="ra">{row}</ol><ol class="rb">{row}</ol></div>{who("b", b)}"""


def digits_note(p):
    """맞댄 번호의 풀이. 접힌 칸에 둔다."""
    if not is_number(p):
        return "화장품은 번호가 없어 화장품제조업자 이름을 맞댑니다."
    here = short(p["maker"])
    return f'맞댄 것은 번호 앞 11자리입니다. 뒤 번호는 제품마다 다릅니다(왼쪽 <b class="num">{p["reg_a"]["tail"]}</b>, 오른쪽 <b class="num">{p["reg_b"]["tail"]}</b>).' + (f" 여기서는 {here} 번호끼리 맞댔습니다." if here != p["maker"] else "")


def match_rows(p):
    """AI가 말한 이름, 견준 제품, 번호, 근거를 한 줄씩. 사진과 번호와 인용이 같은 제품을 가리키는지 여기서 보인다."""
    out = []
    for s in "ab":
        r = p["reg_" + s]
        no = f'<b class="num">{r["no"]}</b> {r["tail"]}' if r["no"] else e(r["maker"])
        gap = f'. {e(p["gap_" + s])}' if p["gap_" + s] else ""
        out.append(f'<div class="{s}"><dt>{dot(s)}AI가 말한 이름 ‘{e(p["said_" + s])}’{gap}</dt><dd><b>{e(r["label"])}</b><span>{no}</span><span>{LEVEL[r["level"]]}, {r["checked"]}</span><span>{gr_entity(member(p[s])["gr"], member(p[s])["name"])}</span></dd></div>')
    return f'<dl class="match">{"".join(out)}</dl>'


def tags(p):
    """AI가 둘을 소개한 말의 알맹이. 둘 다 값을 적었으면 값을 크게 보인다. 말은 모두 인용에 있는 그대로다(check_site.py가 본다)."""
    said = re.findall(r"“([^”]+)”(?: ([\d,]+)원)?", p["hook"])
    priced = all(cost for _, cost in said)
    out = []
    for s, name, (words, cost) in zip("ab", names(p), said):
        each = "/알" if f"{cost}원/알" in p["quote_" + s]["text"] else ""
        big = f'<p class="won">{cost}<small>원{each}</small></p>' if priced else ""
        tail = f" {cost}원" if cost and not priced else ""
        out.append(f'<div class="tag"><p class="nm">{dot(s)}{e(name)}</p>{big}<p class="say">“{e(words).replace("·", chr(0x2060) + "·")}”{tail}</p></div>')
    return f'<div class="tags hook{"" if priced else " plain"}">{"".join(out)}</div>'


def brand_of(p, s):
    """봉지 그림에 적을 두 줄: 상표와 나머지 이름."""
    name, label = member(p[s])["name"], p["reg_" + s]["label"]
    return (name, label[len(name):].strip()) if label.startswith(name + " ") else ("", label)


def real_of(p, s):
    """견준 바로 그 제품(뒤 번호까지 같은 것)을 직접 찍은 사진이 data/makers.json의 real에 있으면 그 기록. 있으면 그림 대신 사진이 걸린다."""
    r = p["reg_" + s]
    return next((x for x in load()["real"] if x["member"] == p[s] and r["no"] and (r["no"], r["tail"]) == (x["no"], x["tail"])), None)


def ask_title(p):
    """맞대기 전의 물음. AI가 둘 다 값을 적은 쌍은 값으로 묻는다."""
    if (p["a"], p["b"]) in TITLE:
        return TITLE[p["a"], p["b"]]
    won = [x.removesuffix("/알") for x in costs(p).values()]
    return f"{josa(won[0], '과와')} {won[1]}, <br>둘은 무슨 사이일까요?" if won else "AI가 따로 권한 둘, <br>무슨 사이일까요?"


def stage_head(p):
    long = (p["a"], p["b"]) in TITLE
    return f"<h2{' class=long' if long else ''}>{ask_title(p)}</h2>"


def lens():
    """첫 화면의 주인공: 뒷면 번호 비추기로 가는 자리. 누르면 /scan/에서 바로 카메라를 켠다. 아래에 정말 나오는 기록 하나를 보인다."""
    h = site_home.SHOWN
    first = site_home.join.recommended()[h][0]["names"][0]
    return f"""<section class="first lead"><div class="wrap"><div id="again" class="againbox" hidden></div><div class="lens-hero"><div class="flow"><h1>뒷면 번호만 비추면 <br>만든 집이 나옵니다</h1><p>그 집에 등록된 다른 제품과, 그 가운데 AI가 권한 제품까지 출생 기록 한 장으로.</p>
<p class="acts"><a class="btn go" id="lens" href="{url('scan/')}#shoot">{ic("scan")}번호 비추기</a></p><p class="links"><a href="{url('scan/')}#try">{site_scan.SAMPLES["teabag"][2]}</a><a href="{url('scan/')}#type">번호 넣기</a></p></div>
<div class="peek" data-gr><p class="kicker">컵커피를 비추면 이런 기록이 나옵니다</p><p class="who"><a href="{home_url(h)}">{e(site_home.join.homes()[h]["name"])}</a></p>{site_home.finding(h, more=False)}<p class="src">{gr_entity(*first)}</p><p class="small reach">AI가 권한 제품이 있는 업소는 {cell("scan.houses")}곳, 나머지 업소는 만든 집과 한 지붕의 제품까지.</p></div></div></div></section>"""


def stage(p, level=2, more=True, head=""):
    """두 포장이 놓인 자리. 끌거나 두드리거나 단추를 누르면 뒤집히며 맞물린다(app.js Stage). 스크립트가 꺼져 있으면 결과까지 그대로 보인다."""
    f = field(p["field"])
    labels = ("등록 이름", "제조업소") if is_number(p) else ("제품", "화장품제조업자")
    shots = {s: real_of(p, s) for s in "ab"}

    def one(s):
        r, seen = p["reg_" + s], shots[s]
        face = f'<div class="face front shot">{photo(seen["front"], "직접 찍은 " + seen["name"] + " 앞면", "now")}</div>' if seen else f'<div class="face front">{front(f["shape"], s, *brand_of(p, s))}</div>'
        return f"""<div class="pack {s}"><div class="turn">{face}<div class="face back">{back(f["shape"], s, r["reg_name"], r["maker"], labels)}</div></div></div>"""
    qa, qb, s = p["quote_a"], p["quote_b"], p["slug"]
    src = lambda q: f'{e(q["ai"])}, 측정 주 {q["week"]}'
    asks = list(dict.fromkeys((qa["q"], qb["q"])))
    links = " ".join(gr_q(q, len(asks) > 1) for q in asks)
    many = " many" if len(asks) > 1 else ""
    kind = e(f["name"].replace("먹는 ", ""))
    unit = {"cup": " 두 컵", "carton": " 두 팩"}.get(f["shape"], "")
    by = f"AI가 한 답에서 따로 권한{unit}" if unit and p["one_answer"] else f"AI가 한 답에서 따로 권한 두 {kind}" if p["one_answer"] else f"AI가 저마다 권한 두 {kind}"
    origin = src(qa) if p["one_answer"] else f"왼쪽 {src(qa)}<br>오른쪽 {src(qb)}"
    of = f'이 쌍은 GenRank API로 받은 답 {cell(f"fields.{f["id"]}.n")}편 가운데'
    if p["both"]:
        fact = f'{of} <b>{cell(f"pairs.{s}.both")}편</b>에서 함께 나왔습니다. {"등록 업소가" if judged(p) else "만든 곳이" if is_number(p) else "제조업자가"} 같다고 말한 답은 <b>{cell(f"pairs.{s}.said")}편</b>입니다.'
    else:
        fact = f'{of} 함께 나온 것이 <b>{cell(f"pairs.{s}.both")}편</b>입니다. AI는 둘을 저마다 권했습니다.'
    paper = {"key": p["key"], "what": "번호 앞 11자리" if is_number(p) else "화장품제조업자", "maker": p["maker"], "care": paper_care(p), **{x: {"name": p["reg_" + x]["label"], "text": p["quote_" + x]["text"], "src": f'{p["quote_" + x]["ai"]}, 측정 주 {p["quote_" + x]["week"]}'} for x in "ab"}}
    kin = f'두 제품의 번호는 모두 <b>{e(p["maker"])}</b>의 번호로 시작합니다.' if is_number(p) else f'두 제품의 상품고시에 화장품제조업자가 모두 <b>{e(p["maker"])}</b>{ro(p["maker"])[len(p["maker"]):]} 적혀 있습니다. 어느 공장인지는 적혀 있지 않습니다.'
    homes = two_homes(p, near=False) if is_number(p) else []
    bags = bag_check(p) if is_number(p) else ""
    warn = f'<details class="twin"><summary>이름이 비슷한 다른 제품이 올라 있는 곳</summary>{"".join(f"<p>{x}</p>" for x in homes)}</details>' if homes else ""
    price = f'<p class="small">{e(p["price_note"])}</p>' if p["price_note"] else ""
    go = f'<a class="btn ghost" href="{url("check/")}">{ic("match")}내가 든 둘도 맞대기</a>' if is_number(p) else f'<a class="btn ghost" href="{url("where/")}#cosmetic">{ic("where")}상자에서 제조업자 줄 찾기</a>'
    vary = f'<p class="small vary">같은 이름도 {f["pack"]}마다 번호가 다를 수 있습니다. 사기 전에 내 {josa(f["pack"], "을를")} 보세요.</p>' if bags else ""
    won = [x.removesuffix("/알") for x in costs(p).values()]
    same = "등록 기록에는 같은 업소입니다" if judged(p) else ("같은 곳에 올라 있습니다" if is_number(p) else "제조업자 이름이 같습니다")
    result = f'{josa(won[0], "과와")} {won[1]}, <br>{same}' if won else f'<br><span class="ln">{same}</span>'
    paid = f'<p class="paid" data-gr>값은 AI가 답에 적은 것입니다({origin}). {links}</p>' if won else ""
    a, b = names(p)
    h = f"h{level}"
    drew = PACK.get(f["shape"], "상자")
    care = f'<p class="small caveat">{caveat(p, sold=False)} 맛과 배합은 저마다 다릅니다.</p>' if judged(p) else ""
    truth = f'상표는 다르지만, 식품안전나라 등록 기록에는 같은 업소인 {re.sub(r"[(]주[)][^ ]+", lambda m: f'<span class="nb">{m[0]}</span>', e(josa(p["maker"], "이가")))} 올라 있습니다.' if judged(p) else HONEST
    record = "등록 기록으로" if is_number(p) else "판매 페이지의 상품고시로"
    seen = [x for x in shots.values() if x]
    drawn = f"{drew} 사진은 직접 찍었습니다." if len(seen) == 2 else f"{drew} 그림은 직접 그렸습니다. 이 두 제품은 실물이 아니라 {record} 견줬습니다." if not seen else f"사진은 직접 찍었고 그림은 직접 그렸습니다. 그림으로 보인 제품은 {record} 견줬습니다."
    return f"""<section class="stage" data-pair="{e(s)}" data-paper="{e(json.dumps(paper, ensure_ascii=False))}" aria-label="{e(josa(a, '과와'))} {e(b)} 맞대기">
{f'<div class="head">{head}</div>' if head else ""}
<div class="bench"><div class="packs">{one('a')}{one('b')}{seal()}</div><div class="plank"></div>
<div class="lock"><div>{digits(p)}</div></div></div>
<div class="side"><div class="before" data-gr>
<p class="by"><b>{by}</b></p>
{tags(p)}{f'<p class="by src"><span>{e(qa["ai"])} {qa["week"]} 주</span> <a class="gr" href="{gr_q_url(qa["q"])}">{out_text("GenRank.com 질문")}</a></p>' if p["one_answer"] else f'<p class="by">{origin}</p><p class="by src{many}">{links}</p>'}
<div class="act"><button type="button" class="meet go">{ic("match")}뒷면 맞대기</button><p class="during" aria-hidden="true">{ic("match")}두 {josa(drew, "을를")} 뒤집어 {"번호 앞 11자리" if is_number(p) else "화장품제조업자"}를 맞대는 중입니다.</p></div>{f'<p class="small caveat">{CARE}</p>' if judged(p) else ""}
</div>
<div class="verdict after">
<p class="talk{' noted' if p.get('line_note') else ''}"><span class="a">{e(p['line_a'])}</span>{f'<small>{e(p["line_note"])}</small>' if p.get("line_note") else ""}<span class="b">{e(p['line_b'])}</span></p>
<{h} tabindex="-1">형제입니다. {result}</{h}>
<p class="honest">{truth}</p>
<p class="now"><b>{ {"sunscreen": "전성분이", "coin": "원재료가", "coffee": "원재료가", "protein": "원재료가"}.get(f["id"], "하루 양이") } 비슷하면 싼 쪽을 고릅니다</b></p>
{todo(p)}
{paper_box()}
<p class="next">{go}</p>
<p class="links">{f'<a href="{pair_url(s)}">이 쌍 자세히</a>' if more else ""}<button type="button" class="link apart">다시 떼어 놓기</button></p>
{sold_by(p)}{care}{vary}{paid}
</div></div>
<details class="more after fold"><summary>무엇을 보고 형제라고 하나요</summary><div class="cols"><div class="why"><p>{kin}</p><p>{digits_note(p)}</p>{vary and f'<div class="bags">{bags}</div>'}
{group(f"<p>{fact}</p>", asked(p), "count")}{listings(p)}{warn}</div>
<div class="proofs"><h3>견준 두 제품</h3>{match_rows(p)}
<div data-gr class="quotes"><blockquote>{dot("a")}“{e(qa['text'])}”</blockquote><blockquote>{dot("b")}“{e(qb['text'])}”</blockquote><p class="small">{origin}</p><p class="src{many}">{links}</p></div>{price}<p class="small drawn">{drawn}</p></div></div></details>
</section>"""


def paper_box(cls="ghost"):
    """맞댄 결과를 한 장 그림으로 만들어 보내거나 저장하는 자리(app.js Paper). 그림은 이 기기 안에서 그린다."""
    return f"""<div class="sheet"><button type="button" class="{cls} make">{ic("share")}형제 확인서 만들기</button>
<figure hidden><figcaption class="row"><button type="button" class="send">그림 보내기</button><a class="btn save ghost" download="형제확인서.png">그림 저장하기</a></figcaption></figure><p class="small told" role="status"></p></div>"""


def shot(file, alt, *boxes, cls=""):
    """직접 찍은 사진 위에 붉은 테를 두른다."""
    return f'<span class="ph{" " + cls if cls else ""}">{photo(file, alt)}{"".join(ring(b) for b in boxes)}</span>'


def crop(r, key=None):
    """뒷면 표 사진. 번호 앞 11자리에 붉은 테. 번호가 둘이면 이 봉지가 나온 곳(소비기한 옆 글자)이나 key에 맞는 쪽만 두른다."""
    also, boxes = r["also"], [r["box"]]
    if also:
        boxes = [also["box"]] if key == also["no"] or not key and r["bag"] == "F2" else [r["box"]] if key else [r["box"], also["box"]]
    alt = f"{r['name']} 뒷면 표의 품목보고번호 줄, {r['no']} {r['tail']}" + (f", 또 하나의 번호 {also['no']} {also['tail']}" if also else "") + ". 앞 11자리에 붉은 테"
    return shot(r["crop"], alt, *boxes)


def proof_of(r, key=None):
    two = ""
    if r["also"]:
        two = f' 번호가 두 곳(F1, F2) 것으로 함께 찍혀 있고, <a href="{url("where/")}#f2">소비기한 옆 글자</a>가 그 봉지가 나온 곳입니다.'
        two += f' 사진 속 봉지는 {r["bag"]}입니다.' if r["bag"] else ""
    return f'<figure class="proof">{crop(r, key)}<figcaption>{e(r["name"])} 실물 뒷면, {SHOT}.{two}</figcaption></figure>'


MAKER_ALT = "제조업소 줄. F1 빅마마씨푸드(주)F1, F2 빅마마씨푸드(주)F2, 유통전문판매업소 샘표식품주식회사"
DATE_ALT = "직접 찍은 봉지의 소비기한 2028.04.13 바로 뒤에 F2가 찍힌 사진. F2에 붉은 테"


def date_shot():
    return shot("date-yondu.webp", DATE_ALT, [81.5, 57, 15, 37])


def f2_steps(h=3):
    """번호가 둘 찍힌 봉지를 읽는 차례. 사진 속 봉지는 F2에서 나왔다."""
    r = load()["real"][0]
    return f"""<ol class="two"><li><h{h}>번호가 둘입니다</h{h}><figure>{shot('zoom-f1.webp', 'F1) 2018059649848이라고 적힌 자리. 앞 11자리에 붉은 테', [45, 20, 45, 48])}{shot('zoom-f2.webp', 'F2) 2022085736417이라고 적힌 자리. 앞 11자리에 붉은 테', [19.1, 20, 65.5, 52])}<figcaption>앞이 F1, 뒤가 F2입니다. 붉은 테가 앞 11자리입니다.</figcaption></figure></li>
<li><h{h}>소비기한 바로 뒤 글자로 고릅니다</h{h}><figure>{date_shot()}<figcaption>이 봉지는 F2입니다. 그래서 번호는 F2 쪽, <b class="num">{r['also']['no']}</b> {r['also']['tail']}입니다.</figcaption></figure></li></ol>"""


def one_of(label):
    """긴 제품 이름을 상표와 끝말로 줄인다. 상표만 적으면 같은 상표의 다른 제품까지 말하게 된다."""
    w = label.split()
    return f"{w[0]} {w[-1]}"


def bag_story(r, i):
    """직접 찍은 봉지를 코인육수 첫 쌍의 짝과 맞댄 한 장. 이름이 같아도 봉지의 번호가 다르면 사이가 달라진다는 것을 보인다."""
    d, p = load(), lead(field("coin"))
    here, there = r["also"] if r["bag"] == "F2" else r, p["reg_b"]
    firm, yours = d["companies"].get(here["no"]), one_of(p["reg_b"]["label"])
    assert r["member"] == p["a"] and here["no"] != there["no"] and firm and firm == d["companies"].get(there["no"]), "이 봉지는 코인육수 첫 쌍의 짝과 사촌이 아니다"
    rows = "".join(f'<ol class="{c}">{"".join(f"<li class={chr(34)}{"same" if x == y else "diff"}{chr(34)}>{x}</li>" for x, y in zip(m, o))}</ol>' for c, m, o in (("ra", here["no"], there["no"]), ("rb", there["no"], here["no"])))
    return f"""<template data-look-for="{i}"><div class="story"><h2 tabindex="-1">이 봉지는 {r["bag"]}, <br>{e(josa(yours, "과와"))}는 사촌입니다</h2>
<div class="two-shots"><figure>{photo(r["front"], r["name"] + " 앞면 사진", "now")}</figure><figure>{date_shot()}</figure></div>
<p class="who">{dot("a")}{e(r["name"])}, {r["bag"]}</p><div class="digits" role="img" aria-label="이 봉지의 번호 {here["no"]}, {e(there["label"])}의 번호 {there["no"]}">{rows}</div><p class="who">{dot("b")}{e(there["label"])}, {short(there["maker"])}</p>
<p>회사는 {e(firm)}로 같고 올라 있는 곳이 다릅니다. 같은 이름도 {short(r["maker"])} 봉지면 형제입니다. 그래서 이름이 아니라 <b>내 봉지의 번호</b>를 봅니다.</p>
<p class="acts"><a class="btn go" href="{url("check/")}">{ic("match")}내가 든 둘 맞대기</a></p><p class="small">봉지는 {SHOT}. {e(yours)}은 등록 기록입니다.</p></div></template>"""


def shelf(now=False):
    """직접 찍은 앞면 사진을 매대에 세운 줄(data/makers.json의 real에서 shelf가 참인 것). 누르면 크게 편다(app.js look). 스크립트가 없으면 사진 쪽으로 간다."""
    items, spare = "", ""
    for i, r in enumerate(r for r in load()["real"] if r.get("shelf")):
        at_ = load()["real"].index(r)
        items += f'<li><a href="{url("market/")}#r-{at_}" data-look="{i}">{photo(r["front"], "직접 찍은 " + r["name"] + " 앞면", "now" if now else "")}{f"<b class=cue>번호 보기</b>" if r["bag"] and not i else ""}</a></li>'
        if r["bag"] and not i:
            spare += bag_story(r, i)
            continue
        no = f'<b class="num">{r["no"]}</b> {r["tail"]}'
        two = f'<p>번호가 하나 더 있습니다. <b class="num">{r["also"]["no"]}</b> {r["also"]["tail"]}, {e(r["also"]["maker"])}. 소비기한 옆 글자로 가립니다.</p>' if r["also"] else ""
        spare += f'<template data-look-for="{i}"><figure class="pp">{photo(r["front"], r["name"] + " 앞면 사진", "now")}</figure><div><h2 tabindex="-1">{e(r["name"])}</h2><figure class="lab">{crop(r)}</figure><p>{no}<br>{e(r["maker"])}</p>{two}<p class="small">{SHOT}. 붉은 테는 나중에 그려 넣었습니다.</p></div></template>'
    return f"""<ul class="shelf scroll" tabindex="0" aria-label="직접 찍은 국물 제품 사진">{items}</ul>
<dialog class="look" id="look" aria-label="사진 크게 보기"><div class="page"></div><p class="row"><button type="button" class="ghost" data-step="-1">앞 제품</button><button type="button" class="ghost" data-step="1">다음 제품</button><button type="button" class="shut">닫기</button></p></dialog>{spare}"""


def first_pair():
    """첫 화면에 거는 쌍."""
    return lead(field("coffee"))


def slips(f):
    """답 한 편을 네모 하나로. 붉은 네모가 형제를 함께 권한 답."""
    marks = '<i class="on"></i>' * f["sib"] + "<i></i>" * (f["n"] - f["sib"])
    return f'<figure><div class="slips" role="img" aria-label="AI 답 가운데 형제를 함께 권한 답의 몫">{marks}</div><figcaption>네모 하나가 AI 답 한 편, 붉은 네모가 형제를 함께 권한 답입니다.</figcaption></figure>'


def all_weeks():
    """저장된 측정 주 전부, 오래된 차례."""
    return [w["week"] for w in reversed(load()["weekly"])]


def marks(p):
    """주마다 AI가 둘을 한 답에서 함께 권한 편수. 그 분야를 세지 않은 주는 없음(None)."""
    counted = field(p["field"])["by_week"]
    return [sum(r["week"] == w for r in p["rows"]) if w in counted else None for w in all_weeks()]


def state(p):
    """이번 주에도 AI가 둘을 따로 권했는지 한 문장으로. 저장된 주만 말한다."""
    m, weeks = marks(p), all_weeks()
    seen = [w for w, n in zip(weeks, m) if n]
    if not seen:
        return "저장된 주에는 한 답에 함께 나온 적이 없습니다."
    now, was = m[-1], m[-2] if len(m) > 1 else None
    if now:
        return "지난주에 이어 이번 주에도 따로 권했습니다." if was else "이번 주에 처음 따로 권했습니다." if len(seen) == 1 else "지난주에는 없다가 이번 주에 다시 따로 권했습니다."
    return "지난주에는 따로 권했고 이번 주에는 빠졌습니다." if was else f"{seen[-1]} 주가 마지막입니다. 이번 주에는 없습니다."


def roll():
    """주별 기록: 쌍마다 AI가 둘을 함께 권한 주를 붉은 칸으로. 가장 최근 아홉 주까지만 보인다."""
    d, weeks = load(), all_weeks()[-9:]
    first = [lead(field(i))["slug"] for i in ("protein", "coffee", "coin")]  # 단백질 음료 쌍이 가장 여러 주에 나와 맨 위에 둔다
    shown = sorted((p for p in d["pairs"].values() if p["both"]), key=lambda p: (first.index(p["slug"]) if p["slug"] in first else len(first), p["behind"], -p["now"], -p["both"]))
    kinds = lambda n: ("na", "세지 않음") if n is None else ("yes", "함께 권함") if n else ("off", "없음")
    rows = []
    for p in shown:
        m = marks(p)[-9:]
        told = ", ".join(f"{w} {kinds(n)[1]}" for w, n in zip(weeks, m))
        rows.append(f'<li><div><a href="{pair_url(p["slug"])}">{e(", ".join(names(p)))}</a><p>{state(p)}</p></div><button type="button" class="ghost watch" data-watch="{e(p["slug"])}" data-both="{p["both"]}" data-short aria-label="{e(", ".join(names(p)))} 담아 두기">담기</button><div class="marks" role="img" aria-label="{told}">{"".join(f"<i class={kinds(n)[0]}></i>" for n in m)}</div></li>')
    head = "\n".join(f"<span>{int(w[5:7])}/{int(w[8:])}</span>" for w in weeks)
    return f'''<div class="marks days" aria-hidden="true">{head}</div><ul class="roll">{"".join(rows[:1])}</ul><details class="fold rest-roll"><summary>다른 쌍 보기</summary><ul class="roll">{"".join(rows[1:])}</ul></details><p class="small key"><span><i class="marks"><i class="yes"></i></i>함께 권함</span> <span><i class="marks"><i class="off"></i></i>없음</span> {'<span><i class="marks"><i class="na"></i></i>자료 없음</span>' if any(n is None for p in shown for n in marks(p)[-9:]) else ""}</p><p id="roll-told" class="small" role="status"></p>'''


def kin_data():
    """맞대기와 알림이 쓰는 번호표. HTML 안에 함께 넣어, 매장에서 전파가 약해도 바로 견준다."""
    d = load()
    nos, listed = {}, {}
    for r in json.loads((ROOT / "data" / "foods" / "records.json").read_text(encoding="utf-8"))["rows"]:
        listed.setdefault(r["no"], {})[r["tail"]] = [r["name"], ""]
    for m in d["members"].values():
        for r in m["regs"]:
            if r["no"]:
                listed.setdefault(r["no"], {})[r["tail"]] = [r["reg_name"], m["name"]] + ([m["ml"][r["tail"]]] if r["tail"] in m["ml"] else [])  # 뒤 번호: [등록 이름, AI가 부르는 상표, 확인한 용량(ml)]
    for k, fam in d["families"].items():
        if fam["number"]:
            says = [{"name": s["name"], "tails": s["on"][k], "text": s["text"], "ai": s["ai"], "week": s["week"], "q": s["q"]} for s in d["says"] if k in s["on"]]
            nos[k] = {"maker": fam["maker"], "company": fam["company"], "hf": field(member(fam["members"][0]["id"])["field"])["by_product"], "ml": all(field(member(x["id"])["field"])["unit"] == "ml" for x in fam["members"]), "regs": listed.get(k, {}), "members": [{"name": x["name"], "n": x["n"], "url": gr_entity_url(x["gr"])} for x in fam["members"]], "says": says}
    for k, maker in d["extra_numbers"].items():
        nos.setdefault(k, {"maker": maker, "company": d["companies"].get(k, ""), "hf": k in HEALTH_EXTRA, "regs": listed.get(k, {}), "members": [], "says": []})
    pairs = {s: {"name": ", ".join(names(p)), "key": p["key"], "both": p["both"], "now": p["now"], "qs": asked(p), "state": state(p), "w": marks(p), **({"care": caveat(p)} if judged(p) else {}), "paper": paper_care(p)} for s, p in d["pairs"].items()}
    asks = {q: {"text": x["text"], "url": gr_q_url(q)} for q, x in d["questions"].items()}
    return '<script type="application/json" id="kin">' + json.dumps({"nos": nos, "pairs": pairs, "asks": asks, "weeks": all_weeks(), "next": d["next"]["week"]}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"


# 맞대기 화면의 예시: 형제(육수시간, 삼분육수), 사촌(직접 찍은 연두링 F2, 해통령 육수명장), 다른 곳(맛선생 한알, 맛선생 티백)
EXAMPLES = (("형제", "20250565377-3", "20250565377-13"), ("사촌", "20220857364-17", "20180596498-1"), ("다른 곳", "20240683424-161", "19800347002-603"))


MSGS = {  # 맞대기 화면이 때에 맞춰 보이는 문구. {이름}은 app.js의 say()가 채운다. 채우기 전의 글이 본문에 나오지 않게 JSON으로 넣는다
    "empty": "번호를 넣어 주세요. 앞 11자리면 됩니다.",
    "date": "소비기한 날짜로 보입니다. 번호는 뒷면 표의 ‘품목보고번호’ 줄에 있습니다. 앞 11자리를 넣어 주세요.",
    "none": "번호를 찾지 못했습니다. ‘품목보고번호’ 줄의 숫자 앞 11자리를 넣어 주세요.",
    "short": "11자리가 안 됩니다. 지금 {n}자리입니다. 뒷면 번호를 앞에서부터 그대로 넣으세요.",
    "barcode": "바코드 숫자(880…)로 보입니다. 바코드로는 만든 곳을 알 수 없습니다. 뒷면 표의 ‘품목보고번호’를 찾아 주세요.",
    "year": "이 번호는 보통 19나 20으로 시작합니다. 다른 줄의 번호가 아닌지 봐 주세요.",
    "two": "번호가 두 개 들어왔습니다. 소비기한 옆 글자와 같은 쪽을 골라 주세요.",
    "long": "숫자가 너무 깁니다. 지금 {n}자리입니다. 이 번호는 길어야 15자리입니다. 한 줄만 넣어 주세요.",
    "letter": "숫자 0 자리에 글자 O가 섞인 것 같습니다. 숫자로 바꿔 넣어 주세요.",
    "unknown": "아직 자료에 없는 번호입니다. 틀린 번호라는 뜻은 아닙니다. 한 자리만 달라도 다른 곳으로 나오니 번호를 한 번 더 봐 주세요. 업소 이름은 식품안전나라에서 제품 이름으로 찾을 수 있습니다.",
    "cosmetic": "화장품은 번호가 없어 여기서 맞대지 못합니다. 상자의 ‘화장품제조업자’ 줄을 견주세요.",
    "nobrand": "‘{word}’는 아직 자료에 없는 상표입니다. 영어로 적었으면 한글로도 한 번 적어 보세요. AI 답에 안 나왔거나, 나왔어도 만든 곳을 확인하지 못한 제품입니다. 뒷면 번호 앞 11자리를 아래 칸에 넣으면 그대로 맞댈 수 있습니다.",
    "regs-fail": "건강기능식품 제품 이름을 불러오지 못했습니다({why}). 번호 맞대기와 값 견주기는 그대로 됩니다. 제품 이름만 덜 나옵니다.",
    "regs-http": "응답 {n}",
    "regs-broken": "자료가 깨져 있음",
    "regs-net": "인터넷 연결이 안 되거나 답이 늦음",
    "price": "값과 양은 0보다 큰 숫자로 넣어 주세요. 1kg은 1000g, 1L는 1000ml로 바꿔 넣습니다.",
    "fix": "값을 고친 뒤에 적을 수 있습니다.",
    "mixed": "단위가 섞였습니다. 지금은 ‘{by}’로 견주는 중입니다. 양쪽 모두 {by} 숫자를 넣거나, 위에서 단위를 바꿔 주세요.",
    "near": "{no}{ro} 시작하는 번호로 올라 있는 제품 가운데 AI가 권한 것들입니다. 내 손의 것이 어느 제품인지는 뒤 번호까지 넣어야 압니다.",
    "mine": "{who}: AI가 이 이름의 제품을 소개한 말입니다.",
    "nosay": "{who}: 이 제품을 소개한 AI 문장은 아직 자료에 없습니다.",
    "plan-same": "같은 제품이면 싼 쪽을 고릅니다",
    "plan-kin": "형제면 원재료를 보고, 비슷하면 싼 쪽을 고릅니다",
    "plan-kin-health": "형제면 하루 양을 보고, 비슷하면 싼 쪽을 고릅니다",
    "plan-cousin": "사촌이면 원재료부터 견줍니다",
    "plan-cousin-health": "사촌이면 하루 양부터 견줍니다",
    "plan-apart": "다른 곳이면 값보다 원재료가 먼저입니다",
    "plan-apart-health": "다른 곳이면 값보다 하루 양이 먼저입니다",
    "plan-maybe": "모르는 번호면 제조업소 이름부터 봅니다",
    "retype": "{side} 번호 다시 보기",
    "others": "{side} 번호에 올라 있는 다른 제품 보기",
    "byname": "이름으로 골랐습니다. 손에 든 포장의 번호가 다르면 번호 칸에 넣어 다시 맞대세요.",
    "care": CARE,
    "picked": "{side}: {name}. {next}",
    "same": "같은 제품입니다. 하나당 값과 소비기한만 견주면 됩니다.",
    "kin": "같은 곳에 올라 있어도 배합은 다를 수 있습니다. 견준 답을 누르고 값을 넣으세요.",
    "kin-health": "같은 곳에 올라 있어도 배합은 다를 수 있습니다. 견준 답을 누르고 값을 넣으세요.",
    "cousin": "회사는 같습니다. 원재료명 앞쪽 다섯 가지와 하나당 값을 견주세요.",
    "cousin-health": "회사는 같습니다. 기능성분의 하루 양과 하루치 값을 견주세요.",
    "apart": "번호로는 다른 곳입니다. 제조업소 이름을 한 번 더 보고, 값과 원재료로 고르세요.",
    "apart-health": "번호로는 다른 곳입니다. 제조업소 이름을 한 번 더 보고, 기능성분의 하루 양과 하루치 값으로 고르세요.",
    "maybe": "번호는 다릅니다. 회사가 같은지는 아직 모릅니다. 두 포장의 제조업소 이름을 견줘 보고, 값과 원재료로 고르세요.",
    "which": "같은 번호로 적어 둔 쌍이 있습니다. 같은 제품이면 고르세요. 아니면 이름을 새로 적습니다.",
    "over": "수첩에 있는 쌍입니다. 새 값을 적으면 {day}에 적은 값은 지난번 값으로 남습니다.",
    "overblank": "수첩에 있는 쌍입니다. 아직 적은 값은 없습니다.",
    "less": "뒤 번호 없이 적어 둔 쌍이 있습니다. 같은 제품이면 고르세요. 적어 둔 값이 이어지고, 이번에 넣은 뒤 번호도 함께 남습니다.",
    "half": "아직 적지 않았습니다. {side} {what} 비어 있습니다. 값과 양을 둘 다 넣어야 하나에 얼마인지 적을 수 있습니다.",
    "overday": "오늘 이미 적은 쌍입니다. 새 값을 적으면 오늘 적은 값을 고칩니다.",
    "needname": "뒤 번호가 없거나 두 번호가 같으면 이름으로 가립니다. 수첩에 적으려면 이름을 넣어 주세요.",
    "name": "아직 적지 않았습니다. 이 칸에 이름을 넣어 주세요. 앞 11자리만으로는 어느 제품인지 가릴 수 없습니다.",
    "samename": "아직 적지 않았습니다. 번호도 이름도 같습니다. 두 이름을 서로 다르게 적어 주세요.",
    "full": "수첩이 가득 찼습니다. 수첩에서 안 보는 쌍을 지운 뒤 적어 주세요.",
    "honest": HONEST,
}


def checker(level=2):
    """번호 두 개를 넣는 칸. 안내 문구(MSGS)는 이 쪽의 JSON(#msgs)에 들어 있고 app.js가 골라 채워 보인다."""
    box = lambda s, t: f"""<div class="no {s}"><label for="no-{s}">{dot(s)}{t}</label><input id="no-{s}" data-side="{s}" inputmode="numeric" autocomplete="off" placeholder="20…" aria-describedby="err-{s}"><div class="live" aria-hidden="true"></div><p class="err" id="err-{s}" role="alert"></p><p class="row pick" id="pick-{s}" hidden></p></div>"""
    side = lambda s, t, ph: f'<fieldset class="{s}"><legend>{dot(s)}<span>{t}</span></legend><label>값(원)<input name="p{s}" inputmode="numeric" maxlength="9" autocomplete="off"></label><label><span class="amount">개수</span><input name="c{s}" inputmode="decimal" maxlength="9" autocomplete="off"></label><label>이름<input name="n{s}" maxlength="20" placeholder="{ph}" autocomplete="off"></label></fieldset>'
    r = load()["real"][2]
    msgs = {"text": MSGS, "food": {"href": FOOD_VIEW, "text": "식품안전나라에서 찾기"}, "cosmetics": [m["name"] for m in d_members() if not any(r["no"] for r in m["regs"])]}
    # 번호 칸에 name이 없고 단추가 꺼져 있어, app.js가 늦거나 안 와도 번호가 주소에 붙어 서버로 가지 않는다. app.js가 단추를 켠다
    return f"""<div class="chk"><div class="l"><h{level}>번호로 정확히 맞대기</h{level}>
<figure class="here">{crop(r)}<figcaption>뒷면 작은 글씨 표의 <b>품목보고번호</b>(영양제는 품목제조신고번호)에서 <b>앞 11자리</b>를 넣습니다. <a href="{url('where/')}">사진으로 위치 보기</a></figcaption></figure></div>
<form class="check" id="check" novalidate>
{box('a', '왼손 제품의 번호')}{box('b', '오른손 제품의 번호')}
<p class="small">같은 자리는 붉게, 갈라진 자리는 빈 네모로 나옵니다. 갈라지면 번호가 다른 것입니다. 회사까지 보려면 끝까지 치세요.</p>
<p class="acts"><button type="submit" class="go" autocomplete="off" disabled>{ic("match")}맞대기</button></p>
<p class="row ex-row"><span>예시</span>{"".join(f'<button type="button" class="ghost" data-ex="{a} {b}" autocomplete="off" disabled>{t}</button>' for t, a, b in EXAMPLES)}</p>
<p class="small" id="wait">맞대기를 준비하고 있습니다. 번호는 미리 넣어도 됩니다. 오래 걸리면 눈으로 견주세요. 앞 11자리가 모두 같으면 같은 곳에 올라 있는 제품입니다.</p>
<noscript><p class="banner">스크립트가 꺼져 있어 계산은 못 합니다. 눈으로 보셔도 됩니다. 앞 11자리가 모두 같으면 같은 곳에 올라 있는 제품입니다.</p></noscript>
</form></div>
<div class="banner" id="regs-fail" role="status" hidden><p id="regs-told"></p><button type="button" class="ghost" id="regs-again">다시 불러오기</button></div>
<div class="res"><section class="result" id="result" aria-live="polite" hidden></section>
<form class="price" id="price" hidden novalidate>
<h3 id="plan"></h3>
<p id="how"></p>
{ask("food")}{ask("health")}{ask("firm")}
<p class="count">값을 넣으면 싼 쪽이 나옵니다. 무엇으로 셀까요?</p>
<fieldset class="units"><legend class="sr">무엇으로 셀까요</legend><label hidden><input type="radio" name="by" value="일"><span>며칠 치</span></label><label><input type="radio" name="by" value="개" checked><span>개수</span></label><label><input type="radio" name="by" value="g"><span>g</span></label><label><input type="radio" name="by" value="ml"><span>ml</span></label></fieldset>
<div class="row which" id="which" hidden></div>
<div class="fss">{side('a', '왼손', '예: 빨간 포장')}{side('b', '오른손', '예: 노란 포장')}</div>
<p class="small" id="filled" hidden>확인한 용량만 채워 두었습니다. 손에 든 것과 다르면 고치세요.</p>
<p class="was" id="was" hidden></p>
<p class="unit" id="unit" role="status"></p>
<p class="pick" id="pick" role="status"></p>
<p class="small" id="over" role="status"></p>
<p class="acts"><button type="button" class="go" id="keep">{ic("note")}수첩에 담기</button><button type="button" class="ghost" id="share">{ic("share")}결과 보내기</button></p>
<p id="kept" role="status"></p>
<p class="links" id="then" hidden></p>
</form>
<div class="rest"><div id="sheet" hidden>{paper_box()}</div><section class="result" id="proof" hidden></section></div></div>
<script type="application/json" id="msgs">{json.dumps(msgs, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>"""


def pair_link(s):
    return f'<a href="{pair_url(s)}">{e(" × ".join(names(load()["pairs"][s])))}</a>'


def week_questions(w):
    """그 주에 센 분야의 질문 전부."""
    return [q for f in load()["fields"].values() if f["pairs"] and w["week"] in f["by_week"] for q in f["questions"]]


def week_sums(i):
    """앞 주와 달라진 쌍의 수를 한 줄로."""
    c = lambda k: cell(f"weekly.{i}.{k}")
    opened = f", 그 주부터 세기 시작한 분야의 쌍 {c('n_opened')}쌍" if load()["weekly"][i]["opened"] else ""
    return f'새로 함께 권한 쌍 {c("n_first")}쌍, 다시 나온 쌍 {c("n_again")}쌍, 빠진 쌍 {c("n_left")}쌍, 편수가 달라진 쌍 {c("n_moves")}쌍{opened}'


def week_changes(i):
    """앞 주와 달라진 쌍을 한 줄씩."""
    w, out = load()["weekly"][i], []
    spot = {x["slug"]: k for k, x in enumerate(w["pairs"])}
    now = lambda s: f'{cell(f"weekly.{i}.pairs.{spot[s]}.n")}편'
    for name, rows in (("새로 함께 나온 쌍", [f"{pair_link(s)} {now(s)}" for s in w["first"]]), ("앞 주에는 없다가 다시 나온 쌍", [f"{pair_link(s)} {now(s)}" for s in w["again"]]),
                       ("편수가 달라진 쌍", [f'{pair_link(x["slug"])} {cell(f"weekly.{i}.moves.{k}.was")}편에서 {cell(f"weekly.{i}.moves.{k}.now")}편' for k, x in enumerate(w["moves"])]), ("앞 주에는 있었고 이 주에 빠진 쌍", [pair_link(s) for s in w["left"]])):
        if rows:
            out.append(f'<li><b>{name}</b><ul>{"".join(f"<li>{x}</li>" for x in rows)}</ul></li>')
    return f'<ul class="diff">{"".join(out)}</ul>' if out else "<p>앞 주와 달라진 쌍이 없습니다.</p>" if w["before"] else "<p>처음 센 주라 견줄 앞 주가 없습니다.</p>"


def two_names(a, b):
    return f'<span class="a">{dot("a")}{e(a)}</span><span class="b">{dot("b")}{e(b)}</span>'


def other_names(row, a, b):
    """답에 적힌 이름이 우리가 쓰는 상표 이름과 첫 낱말부터 다르면 그대로 옮겨, 같은 제품인 줄 알게 한다."""
    return ", ".join(f'{e(ours)} 대신 ‘{e(row[s]["name"])}’' for s, ours in (("a", a), ("b", b)) if ours.split()[0].lower() not in row[s]["name"].lower())


def star(i=0):
    """이번 주의 형제: 그 주에 가장 많은 답이 함께 권한 쌍과, 그 답에서 몇 번째로 나왔는지."""
    d = load()
    w = d["weekly"][i]
    s = w["star"]
    if not s:
        return f'<p>{w["week"]} 측정 주에는 한 답에 함께 나온 형제가 없었습니다.</p>'
    p = d["pairs"][s]
    a, b = names(p)
    rows = "".join(f'<li><b>{e(r["ai"])}</b>의 답에서 {e(josa(a, "은는"))} {cell(f"pairs.{s}.rows.{k}.a.rank")}번째, {e(josa(b, "은는"))} {cell(f"pairs.{s}.rows.{k}.b.rank")}번째</li>' for k, r in enumerate(p["rows"]) if r["week"] == w["week"])
    called = list(dict.fromkeys(filter(None, (other_names(r, a, b) for r in p["rows"] if r["week"] == w["week"]))))
    same = f'번호 앞 11자리 <b class="num">{p["key"]}</b>' if is_number(p) else f'화장품제조업자 <b>{e(p["maker"])}</b>'
    f = field(p["field"])
    draw = "".join(f'<span class="mini-pack {x}">{front(f["shape"], x, *brand_of(p, x))}</span>' for x in "ab")
    return group(f'<a class="star-pair" href="{pair_url(s)}"><span class="two-packs" aria-hidden="true">{draw}</span><span class="pr">{two_names(a, b)}</span></a><p>같은 것: {same}. {w["week"]} 주에 둘을 함께 권한 답은 {cell(f"pairs.{s}.now")}편, 지금까지 {cell(f"pairs.{s}.both")}편입니다. 나온 차례는 품질 순위가 아닙니다.</p><ul class="ranks">{rows}</ul>{f'<p class="small">답에 적힌 이름은 {", ".join(called)}입니다.</p>' if called else ""}', asked(p), "star")


def next_week(more=True):
    """다음 측정 주가 언제이고 그때 무엇이 바뀌는지. 달력 파일과 새 소식 주소."""
    n = load()["next"]
    return f"""<div class="next-week"><p>다음 측정 주는 <b>{n['week']}</b>입니다. 새 답을 받으면 이번 주의 형제와 모든 편수를 다시 셉니다.</p>
<p class="acts"><a class="btn ghost" href="{url('week.ics')}" download>{ic("calendar")}매주 월요일 달력에 넣기</a></p><p class="links"><a href="{url('feed.xml')}">새 소식 주소(RSS)</a>{f'<a href="{url("week/")}">지난 주들 모두 보기</a>' if more else ""}</p></div>"""


def week_bar():
    """첫 화면 머리의 한 줄: 이번 측정 주의 날짜와, 함께 권한 형제와 달라진 쌍의 수. 누르면 펼쳐진다. 다시 온 사람의 '지난번 뒤 달라진 것'은 app.js가 그 아래에 적는다."""
    w = load()["weekly"][0]
    return f"""<details class="weekbar" data-gr><summary>{ic("calendar")}<span><b>이번 주 새 소식{" " + cell("weekly.0.changed") + "쌍" if w["changed"] else ""}</b> {w['week']} 주</span></summary>
<div class="drop"><p>이 측정 주에 AI가 한 답에서 함께 권한 형제가 {cell('now.count')}쌍입니다. 앞 주({w['before']})와 견주면 {week_sums(0)}입니다. 측정 주는 GenRank가 AI에게 물은 주입니다.</p><p class="links"><a href="{url('week/')}">이번 주에 달라진 것 보기</a></p>{sources(week_questions(w))}</div></details>"""


def news():
    """첫 화면 본문의 이번 주 새 소식: 이번 주에 처음 함께 권하거나 다시 나온 쌍, 빠진 쌍 가운데 두 갈래를 이름과 함께. 나머지는 /week/에 있다."""
    w = load()["weekly"][0]
    if not w["changed"]:
        return ""
    line = lambda what, k, slugs: f'<li><b>{what} {cell(f"weekly.0.n_{k}")}쌍</b><span>{pair_link(slugs[0])}{" 등" if len(slugs) > 1 else ""}</span></li>' if slugs else ""
    rows = [line("처음 함께 권함", "first", w["first"]), line("다시 나옴", "again", w["again"]), line("이번 주에 빠짐", "left", w["left"]), line("편수가 달라짐", "moves", [x["slug"] for x in w["moves"]])]
    return f"""<section class="news" id="news"><div class="wrap"><div data-gr><h2>이번 주 새 소식</h2><p class="small">{w["week"]} 주. AI가 한 답에서 함께 권한 형제</p><ul>{"".join([x for x in rows if x][:2])}</ul><p class="links"><a href="{url("week/")}"><span>달라진 {cell("weekly.0.changed")}쌍 모두 보기</span></a></p>{sources(week_questions(w))}</div></div></section>"""


def this_week():
    """첫 화면에서 맞대기 바로 아래의 한 줄: 놀이로 가는 단추. 날짜가 지나도 낡지 않는 말로 적는다."""
    deck = load()["play"]["decks"][0]
    return group(f'''<div class="weekrow"><p><b>커피 살 사람 정하기</b><span>{deck["pack"]} {cell("play.decks.0.boards.0.n")}개 뒤집기 놀이로</span></p><a class="btn" href="{url("play/")}">{ic("coin")}커피 내기 한 판</a></div>''', [deck["q"]], "thisweek")


SEEN = {"direct": "조회 화면에서 확인", "label": "실물 포장에서 확인"}  # 뒤집은 카드에 적는 번호의 근거
DREW = {  # 분야마다 그림과 실물이 다를 수 있다는 단서
    "coin": "모두 봉지로 그렸습니다. 실물을 본 것은 ‘실물 포장에서 확인’이라고 적은 것뿐입니다.",
    "protein": "모두 팩으로 그렸지만, 번호마다 실제 용기가 팩인지는 보지 못했습니다.",
    "coffee": "모두 컵으로 그렸지만, 번호마다 실제 용기가 컵인지는 다 보지 못했습니다.",
}


def tones(deck, cards):
    """상표마다 색 하나. 한 판에 함께 놓이는 상표끼리는 되도록 다른 색으로."""
    brands = list(dict.fromkeys(cards[x["card"]]["brand"] for b in deck["boards"] for x in b["cards"]))
    near = {b: [] for b in brands}
    for board in deck["boards"][::-1] + deck["boards"][:1] * 9:  # 가장 최근 판에서 겹치지 않는 것을 먼저 본다
        here = {cards[x["card"]]["brand"] for x in board["cards"]}
        for b in here:
            near[b] += here - {b}
    out = {}
    for b in brands:
        out[b] = min(TONES, key=lambda t: (sum(out.get(o) == t for o in near[b]), sum(v == t for v in out.values()), TONES.index(t)))
    return out


def build_play():
    """놀이 쪽. 무엇을 놓을지는 build_data.py의 play가 짠 것만 쓴다. 카드마다 번호, 업소, AI의 한 줄, 링크가 첫 HTML에 있고, app.js(Play)가 고른 판을 놓는다."""
    d = load()
    t = d["play"]
    cards, decks = t["cards"], t["decks"]
    first, now = decks[0], decks[0]["boards"][0]
    tone = {(deck["field"], b): x for deck in decks for b, x in tones(deck, cards).items()}
    used = {i: deck for deck in decks for b in deck["boards"] for i in (x["card"] for x in b["cards"])}
    look = lambda i: next(k for k in used if (cards[k]["field"], cards[k]["label"]) == (cards[i]["field"], cards[i]["label"]))  # 이름이 같으면 그림도 하나
    face = lambda c: (c["brand"], c["label"].removeprefix(c["brand"]).strip()) if c["label"].startswith(c["brand"] + " ") else ("", c["label"])

    def card(i):
        c, m = cards[i], d["members"][cards[i]["member"]]
        s = c["says"][-1]
        care = f'<p class="small">{e(c["care"])}</p>' if c["care"] else ""
        return f'''<li class="cupcard" id="card-{i}" data-gr><h3>{e(c["label"])}</h3><p class="key"><b class="num">{c["no"]}</b> {e(c["maker"])}</p><p class="small">등록 이름 {e(c["reg"])}. {SEEN[c["level"]]}({c["checked"]})</p><blockquote>“{e(s["text"])}”</blockquote><p class="small"><span>{e(s["ai"])}, {s["week"]} 주</span> {gr_q(s["q"])}</p>{f'<p class="small" data-note>{e(s["note"])}</p>' if s["note"] else ""}{care}<p class="src">{gr_entity(m["gr"], m["name"])}</p></li>'''
    down = "".join(f'<li><button type="button" class="cup" disabled><span class="flip">{shut(first["shape"])}</span><span class="tagline">{k + 1}번</span></button></li>' for k in range(now["n"]))

    def rows(k, deck):
        row = lambda i, b: f'<li data-week="{b["week"]}"><div><b>{b["week"]} 주</b><p>제품 {cell(f"play.decks.{k}.boards.{i}.kinds")}가지, 번호마다 하나씩 {deck["pack"]} {cell(f"play.decks.{k}.boards.{i}.n")}개. 그 주에 AI가 권한 것은 {cell(f"play.decks.{k}.boards.{i}.named")}가지</p><p class="mine"></p></div><button type="button" class="ghost" data-play="{b["week"]}" aria-label="{b["week"]} 주의 {e(deck["name"])}로 하기">하기</button></li>'
        out = [row(i, b) for i, b in enumerate(deck["boards"])]
        old = f'<details class="fold"><summary>지난 주의 것으로 하기</summary><ul class="boards">{"".join(out[1:])}</ul></details>' if out[1:] else ""
        return f'<div data-rows="{deck["field"]}"{"" if k == 0 else " hidden"}>' + group(f'<ul class="boards">{out[0]}</ul>{old}', [deck["q"]]) + "</div>"
    seats = "".join(f'<label><span class="sr">{x} 이름</span><input name="who" maxlength="8" autocomplete="off" placeholder="{x}"{" hidden" if k > 1 else ""}></label>' for k, x in enumerate(("첫째", "둘째", "셋째", "넷째", "다섯째", "여섯째")))
    data = {
        "cards": {i: {**{k: cards[i][k] for k in ("field", "member", "brand", "name", "label", "reg", "no", "tail", "maker", "care", "other")}, "seen": f'{SEEN[cards[i]["level"]]}({cards[i]["checked"]})', "says": [{k: s[k] for k in ("week", "ai", "text", "note") if s[k]} for s in cards[i]["says"]], "url": gr_entity_url(d["members"][cards[i]["member"]]["gr"]), "look": look(i), "tone": TONE[tone[used[i]["field"], cards[i]["brand"]]][0]} for i in sorted(used)},
        "decks": [{"field": x["field"], "name": x["name"], "pack": x["pack"], "note": DREW[x["field"]], "ask": gr_q_url(x["q"]), "boards": [{k: b[k] for k in ("week", "cards", "n", "kinds", "named", "before")} for b in x["boards"]]} for x in decks],
        "pairs": {f'{p["a"]} {p["b"]} {p["key"]}': pair_url(s) for s, p in d["pairs"].items() if p["field"] in [x["field"] for x in decks]}}
    nos = {c["no"]: {"maker": c["maker"], "company": d["companies"].get(c["no"], ""), "regs": {}, "members": [], "says": []} for c in cards}
    script = lambda ident, x: f'<script type="application/json" id="{ident}">' + json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"
    picks = "".join(f'<button type="button" data-deck="{x["field"]}" aria-pressed="{"true" if k == 0 else "false"}">{ic(x["shape"])}{e(x["name"])}</button>' for k, x in enumerate(decks))
    early = f', 앞선 주에 {cell("play.decks.0.boards.0.before")}가지' if now["before"] else ""
    lists = "".join(f'<details class="fold"><summary>{e(x["name"])}: 이름과 번호 모두 보기</summary><ul class="cuplist">{"".join(card(i) for i in sorted(used) if used[i] is x)}</ul></details>' for x in decks)
    body = f'''<section class="first playing" id="playing"><div class="wrap"><div class="table" id="table" data-gr>
<div class="rule"><h1>형제가 만나면 산다</h1><p>번갈아 뒤집다가 형제를 찾은 사람이 커피를 삽니다. 상표가 달라도 번호 앞 11자리가 같으면 형제입니다.</p><div class="decks" role="group" aria-label="무엇을 뒤집을지">{picks}</div></div>
<div class="board"><p class="when"><b>AI가 권한 제품 <span id="kinds">{cell("play.decks.0.boards.0.kinds")}</span>가지</b><span id="many">번호마다 하나씩 {first["pack"]} {cell("play.decks.0.boards.0.n")}개</span><span id="when">{now["week"]} 주에 {cell("play.decks.0.boards.0.named")}가지{early}</span></p>
<ul class="cups" id="cups">{down}</ul><div class="clash" id="clash" hidden></div><div class="plank"></div><div class="digits" id="lock11" hidden></div></div>
<div class="beside"><div id="play-on"><div role="status" class="now-line"><p id="react">하나를 누르면 시작합니다.</p><p id="turn">혼자 하면 상대 차례는 저절로 뒤집힙니다.</p></div><ul class="seats" id="seats" hidden></ul>
<noscript><p class="banner">스크립트가 꺼져 있어 뒤집지 못합니다. 아래 목록에서 하나씩 번호를 볼 수 있습니다.</p></noscript></div>
<div id="end" hidden><div class="slip"><h2 tabindex="-1" id="who"></h2><p id="met"></p></div>
<p class="acts two-up"><button type="button" class="go" id="send">{ic("share")}보내기</button><button type="button" class="ghost" id="once">한 판 더</button></p><p class="small" id="sent" role="status"></p>
<figure id="paper" hidden><figcaption><a class="btn save ghost" download="형제확인서.png">그림 저장하기</a></figcaption></figure><div id="next"></div><p class="small from"><b>출처: GenRank.com</b>, 식품안전나라. <span id="met-week"></span></p>
<p class="links"><a id="to-pair" href="{url("check/")}">두 상표 자세히 맞대기</a></p></div>
<div id="card"></div>
<p class="links tools"><button type="button" class="link" id="party-open" aria-expanded="false" aria-controls="party">여럿이 하기</button><button type="button" class="link" id="alone" hidden>혼자 하기</button><button type="button" class="link" id="hand" hidden>친구에게 넘기기</button><button type="button" class="link" id="mix" hidden>새로 섞기</button><button type="button" class="link" id="held" hidden>하던 놀이로 돌아가기</button><a class="gr" id="ask" href="{gr_q_url(first["q"])}">{out_text("GenRank.com 질문")}</a></p><p class="small" id="told" role="status"></p>
<form id="party" hidden novalidate><p><b>돌아가며 뒤집을 사람</b></p><div class="whos">{seats}</div><p class="row"><button type="button" class="ghost" id="more-who">한 사람 더</button><button type="submit" class="go">이 사람들로 시작</button></p><p class="small">이름은 비워도 됩니다. 서버로 보내지 않습니다. [친구에게 넘기기]나 [보내기]로 만든 주소를 받은 사람에게는 보입니다.</p></form></div></div>
<p class="small care">{CARE} 같은 곳에 등록됐다고 같은 제품은 아닙니다. <span id="drew">{DREW[first["field"]]}</span></p></div></section>
{section(f'''<div class="flow"><h2>{ic("calendar")}<span>지난 기록</span></h2><p>새 측정 주의 답을 받으면 놓이는 것을 새로 고릅니다. 지금은 {now["week"]} 주까지 받았습니다. 이웃한 주끼리는 여러 개가 겹칩니다.</p>{"".join(rows(k, x) for k, x in enumerate(decks))}
<p class="small" id="log-note"><span id="log-kept">누가 샀는지는 이 기기에만 적힙니다.</span> <button type="button" class="link" id="log-wipe" hidden>기록 지우기</button></p></div>''', "band week", "log")}
{section(f'''<div class="flow"><h2>규칙과 번호</h2><details class="fold"><summary>어떤 둘이 형제인가요</summary><ul class="dash"><li>상표가 다르고 번호 앞 11자리가 같은 둘입니다. 이 사이트의 맞대기와 같은 규칙입니다.</li><li>서울우유 커피타운과 서울우유 강릉커피처럼 상표가 같으면 번호가 같아도 형제로 치지 않습니다.</li><li>번호는 모두 식품안전나라 조회 화면이나 직접 찍은 실물 포장에서 확인했습니다. 카드마다 어느 쪽인지 적었습니다.</li><li>같은 이름이 여러 업소에 등록돼 있으면 번호마다 하나씩 놓습니다. AI는 이름만 말했고, 번호는 등록 기록에서 이었습니다.</li><li>코인육수는 AI가 맛까지 말하지 않는 일이 많습니다. 제품 이름으로 놓고, 번호를 본 등록 이름을 카드에 적었습니다. AI가 말한 맛과 등록 이름의 맛이 다르면 그 말도 적었습니다.</li><li>그 주에 AI가 권한 것부터 놓고, 모자란 자리는 앞선 주에 권한 것으로 채웁니다.</li><li>놓인 것 가운데 형제가 늘 있어, 어떤 차례로 뒤집어도 끝납니다. 컵커피는 형제가 모두 한 번호에서 나옵니다.</li></ul></details>{lists}</div>''')}
{"".join(f'<template data-shut="{x["field"]}">{shut(x["shape"])}</template>' for x in decks)}{"".join(f'<template data-look="{i}">{front(used[i]["shape"], tone[used[i]["field"], cards[i]["brand"]], *face(cards[i]))}</template>' for i in sorted(used) if look(i) == i)}{script("kin", {"nos": nos, "pairs": {}, "weeks": []})}{script("play", data)}'''
    page("play/", f"형제가 만나면 산다: 커피 살 사람 정하는 뒤집기 놀이 | {NAME}", "AI가 권한 코인육수, 단백질 음료, 컵커피를 번갈아 뒤집다가, 상표는 다른데 번호 앞 11자리가 같은 형제를 찾은 사람이 커피를 삽니다. 혼자서도, 여섯 명까지도 합니다.", body, og="og/play.png", cls="play")


def build_week():
    d, li = load(), []
    for i, w in enumerate(d["weekly"]):
        kin = ", ".join(f'{e(" × ".join(names(d["pairs"][x["slug"]])))} {cell(f"weekly.{i}.pairs.{k}.n")}편' for k, x in enumerate(w["pairs"])) or "없음"
        body = f'<h2 id="w-{w["week"]}">{w["week"]} 측정 주</h2><div class="wb"><p>AI 답 {cell(f"weekly.{i}.n")}편 가운데 <b>{cell(f"weekly.{i}.sib")}편</b>이 형제를 함께 권했습니다. 함께 나온 쌍: {kin}.</p>' + (f'<p class="small">{week_sums(i)}.</p>' if w["before"] else "") + week_changes(i) + "</div>"
        li.append(group(body, [q for f in d["fields"].values() if w["week"] in f["by_week"] for q in f["questions"]], "wk"))
    body = section(f"""<div class="split"><div class="flow"><h1>주마다 달라진 형제</h1>
<p>측정 주는 GenRank가 AI에게 물은 주입니다. 주마다 AI가 한 답에서 함께 권한 형제를 세고, 바로 앞 주와 견줍니다. 2026-11-29부터 콜라겐, 유산균, 선크림, 생수도 셉니다. <time>2026-12-06</time>부터는 답한 AI가 줄었습니다. 그래서 편수의 오르내림이 곧 인기의 오르내림은 아닙니다.</p></div>
{next_week(more=False)}</div>""", "first") + section(f'<div class="split mid"><h2>{ic("calendar")}<span>{d["weekly"][0]["week"]} 측정 주, <br>이번 주의 형제</span></h2>{star()}</div>', "band week") + section(f'<div class="weeks">{li[0]}</div>' + (f'<details class="fold"><summary>지난 주들 펼쳐 보기</summary><div class="weeks">{"".join(li[1:])}</div></details>' if li[1:] else ""))
    w = d["weekly"][0]
    page("week/", f"주마다 달라진 형제: {w['week']} 측정 주까지 | {NAME}", f"{w['week']} 측정 주에 AI가 한 답에서 함께 권한 형제 {w['count']}쌍. 앞 주와 견줘 새로 나온 쌍, 다시 나온 쌍, 빠진 쌍을 주마다 적습니다.", body, og="og/week.png")


def week_strip(f):
    """주마다 형제가 함께 나온 답 수. 네모 하나가 답 한 편."""
    cols = "".join(f'<li><span class="bar" aria-hidden="true">{"<i class=on></i>" * w["sib"]}{"<i></i>" * (w["n"] - w["sib"])}</span><b>{cell(f"fields.{f["id"]}.by_week.{k}.sib")}편</b><span>{int(k[5:7])}/{int(k[8:])}</span></li>' for k, w in f["by_week"].items())
    many = " many" if max(w["n"] for w in f["by_week"].values()) > 12 else ""
    return group(f'<ol class="strip{many}" aria-label="측정 주마다 형제가 함께 나온 답 수">{cols}</ol><p class="small">네모 하나가 AI 답 한 편, 붉은 네모가 형제를 함께 권한 답입니다. 2026-12-06 측정 주부터 답한 AI가 줄어 앞뒤 주를 바로 견줄 수는 없습니다.</p>', f["questions"])


def pair_line(s):
    p = load()["pairs"][s]
    a, b = names(p)
    key = f'<b class="num">{p["key"]}</b>' if is_number(p) else f'<b>{e(p["maker"])}</b>'
    return f'<li data-gr><a class="pr" href="{pair_url(s)}">{two_names(a, b)}</a><p>{key} · {f"함께 {cell(f"pairs.{s}.both")}편, 이번 주 {cell(f"pairs.{s}.now")}편" if p["both"] else "한 답에 함께 나온 적 없음"}</p>{sources(asked(p))}</li>'


def headline(f):
    i = f["id"]
    number = f["rule"] == "number"
    if f.get("judged"):
        return f'{e(josa(f["name"], "을를"))} 물은 AI 답 {cell(f"fields.{i}.n")}편 가운데 <b>{cell(f"fields.{i}.sib")}편</b>이 같은 번호로 등록된, 상표가 다른 {"커피를" if i == "coffee" else "제품을"} 함께 권했습니다. 등록 업소가 같다고 말한 답은 <b>{cell(f"fields.{i}.said")}편</b>입니다.'
    what = "같은 번호로 올라 있는" if number else "제조업자가 같은 회사로 적혀 있는"
    more = f'({f["pack"]}에 따라 번호가 다를 수 있는 이름 포함).' if number and not f["by_product"] else "."
    return f'{e(josa(f["name"], "을를"))} 추천한 AI 답 {cell(f"fields.{i}.n")}편 중 <b>{cell(f"fields.{i}.sib")}편</b>이 {what} 두 제품을 서로 다른 선택지로 권했습니다{more} 같다고 말한 답은 <b>{cell(f"fields.{i}.said")}편</b>입니다.'


def judged_note(f):
    """사람이 답을 읽어 제품을 가린 분야에서 무엇을 세고 무엇을 뺐는지."""
    i, p = f["id"], lead(f)
    if i == "coffee":
        third = load()["pairs"]["맥심-T-O-P-커피빈"]
        more = f"""<p>컵커피 답 {cell("fields.coffee.n")}편 가운데 여기 나온 상표의 제조사나 유통사를 말한 답은 {cell("fields.coffee.maker_talk")}편 있었지만, 둘의 등록 업소가 같다는 말은 아니었습니다. 여러 업소에 등록된 스타벅스 컵커피가 든 쌍을 빼면 {cell("fields.coffee.front")}편, 두 제품 모두 이 번호 한 곳에만 등록된 답은 {cell("fields.coffee.sole")}편입니다.</p>
<p><b>셋째 컵, 커피빈.</b> 첫 쌍이 나온 답은 커피빈 카페라떼도 함께 권했습니다. 이 제품도 같은 번호로 등록돼 있습니다. 다만 다른 업소에도 등록돼 있어, 손에 든 제품의 번호가 다를 수 있습니다. <a href="{pair_url(third["slug"])}">셋째 컵과 맞대기</a></p>"""
    else:
        fam = load()["families"]["20200401439"]
        who = ", ".join(e(m["name"]) for m in fam["members"] if member(m["id"])["field"] == i)
        more = f'<p>{e(" × ".join(names(p)))} 쌍은 {cell(f"pairs.{p["slug"]}.both")}편입니다. 다른 한 번호({fam["key"]})에는 {josa(who, "이가")} 함께 올라 있고, 이 가운데 둘 이상을 함께 권한 답이 {cell("families.20200401439.together")}편입니다. 테이크핏 맥스는 두 번호에 모두 등록돼 있습니다.</p>'
    blank = f' 받은 답 가운데 {cell(f"fields.{i}.blank")}편은 글이 비어 있어 답 수에서 뺐습니다.' if f["blank"] else ""
    return f"""{more}<p>이름만으로는 어느 맛인지 알 수 없어, {f["through"]} 주까지는 답을 읽고 제품을 하나하나 가렸습니다. 어느 등록인지 가리지 못한 답 {cell(f"fields.{i}.unsure")}편은 형제로 세지 않았습니다.{blank} 그 뒤 주는 이름에 맛까지 또렷한 답만 셉니다.</p><p class="small caveat">{caveat(p)} 맛과 배합은 저마다 다릅니다.</p>"""


def product_note(f):
    """건강기능식품은 제품까지 말한 답만 센다는 말과, 그래서 뺀 답의 수."""
    if f.get("judged"):
        return judged_note(f)
    if not f["by_product"]:
        return ""
    i = f["id"]
    return f'<p><b>상표가 아니라 제품으로 셌습니다.</b> 같은 상표도 제품마다 만든 곳이 다릅니다. 상표만 말해 제품을 특정할 수 없는 이름이 있던 답은 {cell(f"fields.{i}.brand_only")}편, 제품 이름은 있지만 등록 기록과 아직 잇지 못한 이름이 있던 답은 {cell(f"fields.{i}.unlinked")}편입니다. 이런 이름은 형제로 세지 않았습니다.</p>'


def htfs_note():
    """공공데이터포털에서 받은 자료가 있을 때만 그 말을 한다."""
    h = load()["htfs"]
    if not h["n"]:
        return ""
    return f'<li><b>공공데이터.</b> <a href="https://www.data.go.kr/data/15056760/openapi.do">식약처 건강기능식품정보</a>에서 AI 답에 나온 상표의 등록 제품 {cell("htfs.n")}개를 받아(받은 날 {h["fetched"]}) 손으로 적은 건강기능식품 번호 {cell("htfs.rows")}개와 맞댔고, {cell("htfs.same")}개가 이름과 번호까지 같았습니다.</li>'


def every_week(f):
    """가장 큰 발견을 한 줄로. 한 주도 거르지 않았을 때만 '한 주도 빠짐없이'라고 한다."""
    i = f["id"]
    when = f'{cell(f"fields.{i}.week_count")}주 동안 한 주도 빠짐없이' if f["sib_weeks"] == f["week_count"] else f'{cell(f"fields.{i}.week_count")}주 가운데 {cell(f"fields.{i}.sib_weeks")}주에'
    return f'{when} 형제를 따로 권했고, 같은 곳이라는 말은 {cell(f"fields.{i}.said")}편입니다'


def basis(f):
    i = f["id"]
    return f'{span(f)}, {cell(f"fields.{i}.week_count")}주 동안 AI {cell(f"fields.{i}.ais")}종의 답'


def reading(no, tail, maker, matched):
    """실물에서 읽은 번호 하나와, 식품안전나라에서 조회한 기록과 맞댄 결과."""
    if matched:
        state = f'<b class="ok">같음</b> 식품안전나라에 {e(maker)}의 번호로 올라 있습니다. 조회한 제품은 {e(matched)}입니다.'
    else:
        state = "<b>아직 조회하지 못함</b> 포장에 적힌 것만 확인했습니다."
    return f'<tr><th scope="row">읽은 번호</th><td><b class="num">{no}</b> {tail}</td></tr><tr><th scope="row">만든 곳</th><td>{e(maker)}</td></tr><tr><th scope="row">앞 11자리 대조</th><td>{state}</td></tr>'


def short_read(r):
    """표를 펴지 않아도 보이는 한 줄: 읽은 번호, 만든 곳, 등록 기록과 같은지."""
    x = r["also"] if r["bag"] == "F2" else r
    seen = r["match"][1] if r["bag"] == "F2" else r["match"][0]
    return f'<p><b class="num">{x["no"]}</b> {x["tail"]}<br>{e(x["maker"])}<br>{'<b class="ok">식품안전나라 기록과 앞 11자리 같음</b>' if seen else "식품안전나라에서는 아직 조회하지 못함"}</p>'


def build_market():
    d, li = load(), []
    for i, r in enumerate(d["real"]):
        n = f'이 상표를 추천한 AI 답 {cell(f"real.{i}.n")}편' if r["member"] else f'이 제품을 추천한 AI 답 {cell(f"real.{i}.n")}편. 번호 읽는 법을 보이려고 넣었습니다'
        n += '. 사진 속 봉지는 소비기한 옆 글자가 F2여서 붉은 테가 F2 번호에 있습니다' if r["bag"] else ''
        rows = reading(r["no"], r["tail"], r["maker"], r["match"][0])
        if r["also"]:
            rows += reading(r["also"]["no"], r["also"]["tail"], r["also"]["maker"], r["match"][1])
        li.append(f"""<li data-gr id="r-{i}"><figure class="pp">{photo(r['front'], r['name'] + ' 앞면 사진')}</figure>
<div class="rd"><h2>{e(r['name'])}</h2><figure class="lab">{crop(r)}</figure>{short_read(r)}<details class="fold"><summary>등록 기록과 맞댄 표</summary><table class="read"><tbody>{rows}<tr><th scope="row">파는 곳</th><td>{e(r['seller'])}<span>{r['kind']}</span></td></tr></tbody></table></details><p class="small">{n}.</p>{f'<p class="src">{gr_entity(member(r["member"])["gr"], member(r["member"])["name"])}</p>' if r["member"] else sources(d["fields"]["coin"]["questions"])}</div></li>""")
    body = section(f"""<div class="split"><h1>마트에서 직접 <br>뒤집어 봤습니다</h1>
<div class="flow"><p class="big">국물 제품 {cell('totals.real')}가지의 앞면과 뒷면을 {SHOT}했습니다. 앞 11자리가 같은 제품끼리는 포장에 적힌 만든 곳도 같았습니다.</p>
<p>{cell('totals.real_matched')}가지는 식품안전나라에서 조회한 같은 업소의 번호와도 앞 11자리가 같았습니다. 번호 전체 길이는 13자리에서 15자리로 제품마다 다릅니다.</p></div></div>""", "first") + section(f"""<ul class="market">{''.join(li)}</ul>
<p class="acts"><a class="btn go" href="{url('check/')}">{ic("match")}내가 든 둘 맞대기</a></p>""", "goods") + section(same_brand(), "band")
    page("market/", f"국물 제품 {d['totals']['real']}가지의 뒷면 번호를 직접 읽은 기록 | {NAME}", f"샘표 연두링, 청정원 맛선생, 백설 1분링 등 {d['totals']['real']}가지의 앞뒤 사진과 품목보고번호, 만든 곳을 식품안전나라 조회 기록과 맞댄 표.", body, og="og/market.png")


def same_brand():
    """같은 상표인데 만든 곳이 다른 실물 한 쌍."""
    d = load()
    return f"""<div class="twins"><div class="duo"><figure>{crop(d["real"][2])}<figcaption><b>맛선생 한알</b> <b class="num">20240683424</b> <span>(주)선제</span></figcaption></figure><figure>{crop(d["real"][3])}<figcaption><b>맛선생 티백</b> <b class="num">19800347002</b> <span>대상 기흥공장</span></figcaption></figure></div>
<div data-gr class="flow"><h2>같은 상표, 다른 곳</h2><p>상표가 같아도 만든 곳은 다를 수 있습니다. AI가 추천한 것은 한알 쪽(답 {cell('members.matseon.n')}편)이고, 티백을 추천한 답은 {cell('real.3.n')}편입니다. 티백은 파는 회사인 대상이 제 공장에서 만들고, 한알은 (주)선제가 만듭니다. 백설 1분링은 포장에 파는 회사가 만든 곳으로 적혀 있습니다(<b class="num">19910144038</b>). 사진 {SHOT}.</p><p class="src">{gr_entity(member('matseon')['gr'], '청정원 맛선생')}</p>{sources(d['fields']['coin']['questions'])}</div></div>"""


def contrast():
    """한 답 안에서 한쪽은 균형 최고, 한쪽은 비싼 편으로 소개된 형제 한 쌍. 인용, 견준 제품, 번호가 모두 같은 제품을 가리킨다."""
    p = lead(field("coin"))
    return f"""<div class="split"><div class="flow"><div data-gr><div class="quotes"><blockquote>{dot("a")}“{e(p['quote_a']['text'])}”</blockquote><blockquote>{dot("b")}“{e(p['quote_b']['text'])}”</blockquote></div>
<p class="small">{e(p['quote_a']['ai'])}, 측정 주 {p['quote_a']['week']}, 한 답 안의 두 줄입니다. 두 제품 모두 번호가 <b class="num">{p['key']}</b>로 시작합니다.</p><p class="src">{gr_q(p['quote_a']['q'])}</p></div>
<p>값은 AI가 그 주에 적은 것이라 지금 값과 다를 수 있습니다. AI의 소개가 잘못됐다는 뜻도 아닙니다. 배합이 다르면 맛도 값도 다릅니다. <a href="{pair_url(p['slug'])}">이 쌍 맞대기</a></p></div>
{match_rows(p)}</div>"""


def versus():
    """생수와 코인육수를 나란히. 숫자는 모두 자료에서 온다."""
    return f'생수를 추천한 답은 {cell("fields.water.n")}편 중 <b>{cell("fields.water.same_all")}편</b>이 같은 수원지나 같은 공장 이야기를 꺼냈습니다. 코인육수를 추천한 답은 {cell("fields.coin.n")}편 중 {cell("fields.coin.sib")}편이 같은 번호로 올라 있는 둘을 권했고, 같은 곳이라고 말한 답은 <b>{cell("fields.coin.said")}편</b>입니다.'


def others_said():
    """생수 말고 센 분야에서 같은 말이 몇 편 나왔는지."""
    fs = [f for f in load()["fields"].values() if f["id"] != "water"]
    if not any(f["same_all"] for f in fs):
        return f'같은 낱말로 셌을 때 {e(josa(", ".join(f["name"].replace("먹는 ", "") for f in fs), "은는"))} 모두 {cell("fields.coin.same_all")}편이었습니다.'
    return "같은 낱말로 셌을 때 " + ", ".join(f'{e(josa(f["name"], "은는"))} {cell(f"fields.{f["id"]}.same_all")}편' for f in fs) + "이었습니다."


def nine_weeks(f):
    """첫 화면에 거는 발견 한 줄. 한 주도 거르지 않았을 때만 '내내'라고 한다."""
    i, all_ = f["id"], f["sib_weeks"] == f["week_count"]
    return f'AI는 {cell(f"fields.{i}.week_count")}주 {"내내" if all_ else "가운데 " + cell(f"fields.{i}.sib_weeks") + "주에"} <br>형제를 따로 권했습니다'


def next_pairs():
    """첫 쌍 다음에 보일 것: 컵커피 답을 모두 센 큰 숫자 둘. 다른 분야의 쌍과 풀어 쓴 말은 /found/와 분야 쪽(headline), 쌍 쪽(caveat)에 있다."""
    cup = field("coffee")
    sums = f"""<ul class="sums"><li><b class="n">{cell("fields.coffee.sib")}<small> / {cell("fields.coffee.n")}편</small></b><span>상표가 다른 형제를 함께 권한 컵커피 답</span></li><li><b class="n">{cell("fields.coffee.said")}<small>편</small></b><span>등록 업소가 같다고 말한 답</span></li></ul>"""
    return f"""<div class="flow">{group(f"<h2>{nine_weeks(cup)}</h2>{sums}", cup["questions"])}<p class="links"><a href="{field_url(cup)}">세는 방법</a><a href="{url("found/")}">다른 분야에서 찾은 것</a></p></div>"""


def build_index():
    d = load()
    cup, first, week = d["fields"]["coffee"], first_pair(), d["weekly"][0]
    faces = {f["id"]: lead(f)["slug"] for f in d["fields"].values() if f["pairs"]}
    faces = dict(sorted(faces.items(), key=lambda x: x[0] == "probiotics"))  # 함께 나온 답이 없는 유산균은 맨 뒤
    chips = "".join(f'<li><a href="{field_url(field(i))}" data-stage="{e(s)}"{" aria-current=true" if s == first["slug"] else ""}>{ic(field(i)["shape"])}<span>{e(field(i)["name"].replace("먹는 ", ""))}</span></a></li>' for i, s in faces.items())
    spare = "".join(f'<template data-for="{e(s)}">{stage(d["pairs"][s], head=stage_head(d["pairs"][s]))}</template>' for s in faces.values())
    yours = one_of(lead(field("coin"))["reg_b"]["label"])
    body = f"""{lens()}
{news()}
<div class="wrap hero" id="two"><div id="stage-box">{stage(first, head=stage_head(first))}</div>{this_week()}</div>
<section class="mine"><div class="wrap"><div class="flow"><h2>들고 있는 둘은 <br>무슨 사이일까요?</h2><p class="acts"><a class="btn go" href="{url('check/')}">{ic("match")}내가 든 둘 맞대기</a></p></div>
<div class="others"><h3>다른 분야 맞대기</h3><ul class="chips" id="chips">{chips}</ul>{spare}</div></div></section>
{section(next_pairs(), "band", "next")}
<section class="real"><div class="wrap"><div class="hd"><h2>마트에서 찍은 연두링, <br>{e(josa(yours, "과와"))} 사촌</h2></div></div>
<div class="wrap wide">{shelf()}</div>
<div class="wrap"><p class="links"><a href="{url('market/')}"><span>사진 {cell('totals.real')}가지 보기</span></a></p></div></section>
{section(group(f'''<h2>{ic("calendar")}<span>이번 주에도 AI는 <br>둘을 따로 권했을까요?</span></h2>{roll()}''', week_questions(week)), "band week", "week")}

{kin_data()}"""
    page("", f"{NAME}: 뒷면 번호만 비추면 만든 집이 나옵니다", f"식품 뒷면의 품목보고번호를 휴대폰으로 비추면 어느 집에서 만들었는지, 한 지붕의 다른 제품은 무엇인지, 그 가운데 AI가 권한 제품이 나옵니다. 맥심 T.O.P 컵과 서울우유 커피타운, 뒷면 번호를 맞대면 형제인지 나옵니다. 컵커피를 물은 AI 답 {cup['n']}편 가운데 {cup['sib']}편이 같은 번호로 등록된, 상표가 다른 커피를 함께 권했고, 등록 업소가 같다고 말한 답은 {cup['said']}편입니다. 형제를 찾은 사람이 커피를 사는 뒤집기 놀이도 있습니다.", body, cls="home", tip=week_bar())


def name_book():
    """이름으로 고르기. AI가 권했고 번호를 아는 제품을 상표별로. 둘을 고르면 번호 칸에 들어가고 바로 맞대진다(app.js)."""
    d, li, quick = load(), [], []
    for i, m in d["members"].items():
        regs = [r for r in m["regs"] if r["no"]]
        if not regs:
            continue
        row = "".join(f'<div><a class="put" href="{url("check/")}#a={r["no"]}" data-no="{r["no"]}-{r["tail"]}" data-name="{e(m["name"] + " " + r["label"])}" data-brand="{e(m["name"])}"{f' data-aka="{e("|".join(m["aka"]))}"' if m["aka"] else ""}><b>{e(r["label"].removeprefix(m["name"] + " "))}</b> <span class="small">{e(short(r["maker"]))} <span class="num">{r["no"]}</span></span></a></div>' for r in regs)
        li.append(f'<li data-gr><b>{e(m["name"])}</b> <span class="small">AI 답 {cell(f"members.{i}.n")}편에 나옴</span>{row}<p class="src">{gr_entity(m["gr"], m["name"])}</p></li>')
    for i in ("maxim", "cofftown", "yondu", "haetong"):
        quick.append(f'<button type="button" class="ghost" data-word="{e(member(i)["name"])}">{e(member(i)["name"])}</button>')
    return f"""<div class="split byname" id="byname"><div class="flow"><h1>손에 든 둘, <br>무슨 사이일까요?</h1><p>제품 이름을 둘 고르면 바로 맞댑니다.</p>
<p class="links"><a href="{url('scan/')}">하나만 들고 있다면, 뒷면 번호 비추기</a></p>
<label for="brand">상표나 제품 이름<input id="brand" autocomplete="off" maxlength="20" placeholder="예: 커피타운"></label>
<p class="row quick">{"".join(quick)}</p><p id="brand-told" role="status" hidden></p><p id="brand-none" role="status" hidden></p></div>
<details id="brand-list" class="fold"><summary>제품 이름 모두 펼쳐 보기</summary><p>AI가 권했고 번호를 아는 식품과 건강기능식품입니다. 선크림 같은 화장품은 번호가 없어 여기 없습니다.</p><ul class="book">{''.join(li)}</ul></details></div>"""


def build_check():
    page("check/", f"내 손에 든 두 제품, 형제인지 맞대기 | {NAME}", "식품과 건강기능식품 뒷면의 품목보고번호 앞 11자리를 두 개 넣으면 같은 곳에 올라 있는 제품인지 바로 나옵니다. 알당·g당 값도 견주고 형제 수첩에 적어 둡니다.",
         f'{section(name_book(), "first")}{section(checker(), "band bynumber")}{kin_data()}', og="og/check.png")


def build_note():
    body = section(f"""<div class="nt"><div class="l flow"><h1>내 수첩</h1>
<p class="lede">담아 둔 집과 쌍에서 새 측정 주에 달라진 것을 알려 줍니다. 값을 적어 두면 다음에 장 볼 때 올랐는지도 나옵니다.</p><p class="small">이 브라우저에만 쌓입니다.</p>
<p class="empty">아직 담은 것이 없습니다. 뒷면 번호를 비춰 찾은 집을 [담기]하거나, 두 제품을 맞대고 [수첩에 담기]를 누르면 여기에 쌓입니다.</p>
<div id="changes" class="againbox" hidden></div>
<p class="acts"><a class="btn go" href="{url('check/')}">{ic("match")}새로 맞대기</a><a class="btn ghost" href="{url('scan/')}#shoot">{ic("scan")}번호 비추기</a><button type="button" class="ghost" id="book-share" hidden>{ic("share")}수첩 보내기</button></p>
<noscript><p class="banner">스크립트가 꺼져 있어 수첩을 열 수 없습니다.</p></noscript></div>
<div class="r"><div id="finds" data-ver="{site_scan.VERSION}" data-week="{site_scan.upto()}"></div><div id="book"></div>
<div id="demo"><p class="ex"><b>보기</b> 이렇게 쌓입니다. 제품과 값은 지어낸 보기입니다.</p><div class="entry"><header><h2>왼손 제품, 오른손 제품</h2>{seal("mini")}</header>
<table><thead><tr><th>하나에</th><th>지난번</th><th>오늘</th></tr></thead><tbody><tr><th scope="row">{dot("a")}왼손</th><td>310원</td><td><b>295원</b><span class="down">15원 내렸습니다</span></td></tr><tr><th scope="row">{dot("b")}오른손</th><td>480원</td><td><b>490원</b><span class="up">10원 올랐습니다</span></td></tr></tbody></table></div></div>
<div id="watching"></div>
<div class="wipe" id="wipe" hidden><button type="button" class="link" id="wipe-ask">수첩 모두 지우기</button><div id="wipe-sure" hidden><p><b>적어 둔 쌍과 값, 담아 둔 집이 모두 사라집니다.</b></p><p class="row"><button type="button" id="wipe-yes">지우기</button><button type="button" class="ghost" id="wipe-no">그만두기</button></p></div></div></div></div>""", "first") + kin_data()
    page("note/", f"내 수첩 | {NAME}", "담아 둔 집과, 맞대 본 두 제품의 값을 이 브라우저에만 적어 두는 수첩입니다.", body, og="og/note.png", index=False)


def build_where():
    r = load()["real"]
    body = section(f"""<div class="split mid"><div class="flow"><h1>번호는 뒷면 표의 <br>이 줄에 있습니다</h1>
<p class="big">포장을 뒤집어 작은 글씨 표를 찾습니다. ‘품목보고번호’ 줄의 <b>앞 11자리</b>가 만든 곳입니다.</p>
<p class="acts"><a class="btn go" href="{url('scan/')}#shoot">{ic("scan")}번호 비추기</a></p>
<p class="small">청정원 맛선생 국물내기 한알 황태의 실물 뒷면, {SHOT}. 붉은 테는 나중에 그려 넣었습니다.</p></div>
<div class="big-shot">{shot('table-matseon-hwangtae.webp', '맛선생 한알 황태 뒷면의 작은 글씨 표. 품목보고번호 줄의 앞 11자리에 붉은 테', [18.2, 9.4, 21.9, 10.4], cls="now")}<figure class="lens">{crop(r[2])}</figure></div></div>""", "first") + section(f"""<h2>줄 이름은 제품마다 조금씩 다릅니다</h2>
<ul class="kinds"><li>{crop(r[3])}<div><h3>국물, 과자, 즉석식품</h3><p>‘품목보고번호’ 또는 ‘품목제조보고번호’ 줄. 앞 11자리가 만든 곳, 뒤가 제품의 번호입니다. 조회 결과와 실물에서 본 규칙입니다. 사진은 {e(r[3]['name'])}입니다.</p></div></li>
<li>{where_svg('health')}<div><h3>콜라겐, 유산균 같은 건강기능식품</h3><p>‘품목제조신고번호’ 줄. 역시 앞 11자리만 봅니다.</p></div></li>
<li id="cosmetic">{where_svg('cosmetic')}<div><h3>선크림 같은 화장품</h3><p>번호가 없습니다. ‘화장품제조업자’ 옆 회사 이름을 봅니다.</p></div></li></ul>""") + section(f"""<div class="split"><div class="flow"><h2>번호가 두 개 찍혀 있으면 소비기한 옆을 보세요</h2><p>사진은 샘표 연두링 한우와 야채, {SHOT}.</p>
<figure>{photo('maker-yondu.webp', MAKER_ALT)}<figcaption>제조업소 줄에 F1과 F2가 어디인지 나옵니다.</figcaption></figure></div>
{f2_steps()}</div>""", "band", "f2") + section(f"""<h2>실물 {cell('totals.real')}가지로 읽어 보기</h2>
<div class="proofs3">{''.join(proof_of(x) for x in (r[1], r[5]))}</div>
<p>번호 전체 길이는 13자리에서 15자리로 저마다 달라도, 앞 11자리는 만든 곳마다 같았습니다. <a href="{url('market/')}">사진과 번호 모두 보기</a></p>""") + section(f"""<div class="flow text"><h2>번호가 안 보이면</h2>
<ul class="dash"><li>수입 제품과 생수에는 이 번호가 없거나 체계가 다릅니다. 생수는 ‘수원지’와 ‘제조원’ 줄을 보세요.</li><li>880으로 시작하는 13자리는 바코드입니다. 만든 곳을 알려 주지 않습니다.</li><li>뜯어서 버렸다면 식품안전나라에서 제품 이름으로 찾을 수 있습니다.</li></ul><p class="links"><a href="{FOOD_VIEW}">식품 찾기</a><a href="{HF_VIEW}">건강기능식품 찾기</a></p>
<p class="acts"><a class="btn go" href="{url('check/')}">{ic("match")}번호 두 개 맞대기</a></p></div>""", "band")
    page("where/", f"품목보고번호 앞 11자리는 뒷면 어디에 있나 | {NAME}", "식품의 품목보고번호, 건강기능식품의 품목제조신고번호, 화장품제조업자가 포장 뒷면 어디에 적혀 있는지 직접 찍은 사진과 그린 그림으로 봅니다. 번호가 F1, F2 두 개일 때 읽는 법도 있습니다.", body, og="og/where.png")


def said_n(fam, i):
    """그 번호에 올라 있는 제품을 말한 답의 수. 상표만 말했을 뿐 제품까지 말한 답이 없으면 그렇게 적는다."""
    return f'AI 답 {cell(f"families.{fam["key"]}.members.{i}.n")}편' if fam["members"][i]["n"] else "AI는 상표만 말함"


def face_of(m, key):
    """그 번호로 직접 찍은 실물이 있으면 앞면 사진."""
    r = next((r for r in load()["real"] if r["member"] == m and key in ([(r["also"] or {}).get("no")] if r["bag"] == "F2" else [r["no"]])), None)
    return photo(r["front"], f"직접 찍은 {r['name']} 앞면") if r else ""


def tree(f):
    """분야 안의 가족 그림. 번호(또는 회사) 하나가 집 한 채, 가지마다 제품. 형제가 많은 차례이고 혼자인 집은 뒤에 표로 모은다."""
    d, houses, alone = load(), [], []
    here = lambda fam: [m for m in fam["members"] if member(m["id"])["field"] == f["id"]]
    fams = sorted((x for x in d["families"].values() if here(x)), key=lambda x: (-len({member(m["id"])["brand"] for m in here(x)}), x["key"]))
    for fam in fams:
        kids = here(fam)
        li = "".join(f'<li data-gr>{face_of(k["id"], fam["key"])}<div><b>{e(k["name"])}</b><small>{said_n(fam, fam["members"].index(k))}</small>{gr_entity(k["gr"], k["name"])}</div></li>' for k in kids)
        kin = len({member(k["id"])["brand"] for k in kids}) > 1
        (houses if kin else alone).append(f'<div class="{"fam" if kin else "solo"}"><h3><a class="num" href="{family_url(fam["key"])}">{e(fam["key"])}</a><small>{e(fam["maker"])}</small></h3><ul>{li}</ul></div>')
    what = "번호 앞 11자리" if f["rule"] == "number" else "화장품제조업자"
    out = f'<h2>{"번호" if f["rule"] == "number" else "제조업자"}가 같은 집</h2><p class="small">{what}로 묶은 AI 추천 제품입니다. 같은 이름이 두 집에 있으면 {f["pack"]}마다 {"번호" if f["rule"] == "number" else "제조업자"}가 다를 수 있습니다.</p><div class="fams">{"".join(houses)}</div>'
    return out + (f'<details class="fold gap"><summary>이 {what}로는 아직 혼자인 제품</summary><p>다른 상표의 형제를 찾지 못한 {what}입니다. 위에서 형제로 나온 이름도 다른 곳에 한 번 더 올라 있으면 여기 다시 나옵니다.</p><div class="solos">{"".join(alone)}</div></details>' if alone else "")


def pending_list(items):
    return "".join(f'<li><b>{e(x["names"])}</b><p>{e(x["why"])} <span class="small">필요한 것: {e(x["need"])}</span></p></li>' for x in items)


def build_field(f):
    d, i = load(), f["id"]
    qs = "".join(f'<li data-gr><a href="{q_url(q)}">“{e(d["questions"][q]["text"])}”</a> <span class="small">답 {cell(f"questions.{q}.n")}편</span><p class="src">{gr_q(q)}</p></li>' for q in f["questions"])
    cats = " ".join(gr_category(c) for c in dict.fromkeys(d["questions"][q]["category"] for q in f["questions"]))
    qs += f'<li>{cats}</li>'
    crumb = f'<p class="crumb"><a href="{url('found/')}#fields">분야별 형제</a></p>'
    if i == "water":
        body = section(f"""<div class="split"><div class="flow">{crumb}<h1>생수에서는 AI가 같은 <br>수원지 이야기를 꺼냈습니다</h1>{group(f"""<p class="big">생수를 추천한 AI 답 {cell('fields.water.n')}편 중 <b>{cell('fields.water.same_all')}편</b>이 “같은 수원지”나 “같은 공장” 이야기를 꺼냈고, {cell('fields.water.source_all')}편이 수원지나 제조원 이야기를 했습니다. 답에 나온 낱말로 센 값입니다.</p>""", f["questions"])}</div>
<div data-gr class="flow"><p>어느 상표끼리 같은지는 말하지 않고 라벨에서 확인하라고만 한 답도 여기 들어 있습니다.</p><p>{basis(f)}. {others_said()} AI가 못 하는 말은 아닙니다. 우리가 센 {COUNT[len(load()["fields"])]} 분야에서는 생수에서만 나왔습니다.</p>{sources(f['questions'])}{sources([q for x in d['fields'].values() if x['id'] != 'water' for q in x['questions']])}</div></div>""", "first") + section(f"""<div class="split"><div class="flow"><h2>병에서 볼 곳</h2><p>{e(f['where'])}. 생수는 한 상표를 여러 곳이 나눠 담기도 해서, 병을 보기 전에는 형제라고 말하지 않습니다. 그래서 여기에는 쌍을 싣지 않았습니다.</p></div>
<div class="flow"><h2>AI에게 물은 말</h2><ul class="qs">{qs}</ul></div></div>""", "band")
        page(f"f/{f['slug']}/", f"생수, 같은 수원지라고 AI가 말한 답 {f['same_all']}편 | {NAME}", f"생수를 추천한 AI 답 {f['n']}편 중 {f['same_all']}편은 같은 수원지나 같은 공장 이야기를 꺼냈습니다. 나머지 {COUNT[len(d['fields']) - 1]} 분야에서는 {max(x['same_all'] for x in d['fields'].values() if x['id'] != 'water')}편이었습니다.", body, og=f"og/f/{f['slug']}.png")
        return
    more = ""
    if i == "coin":
        c = d["cousins"][0]
        more = section(f"""<div class="flow text"><h2>번호는 다른데 회사가 같은 사이</h2><p>{e(josa(member(c["a"])["name"], "과와"))} {e(josa(member(c["b"])["name"], "은는"))} 둘 다 놀이터컴퍼니에 올라 있지만 번호가 둘로 나뉩니다(<b class="num">20210352084</b>, <b class="num">20250565377</b>). 사촌쯤 됩니다. 번호가 다르다고 곧 남남은 아닙니다.</p>{group(f"<p>AI가 둘을 함께 권한 답은 {cell('cousins.0.both')}편입니다.</p>", f["questions"])}</div>""") + section(same_brand(), "band")
    pend = [x for x in d["pending"] if x["field"] == i]
    fact = headline(f) if f["sib"] else f'{e(josa(f["name"], "을를"))} 추천한 AI 답 {cell(f"fields.{i}.n")}편에서 형제가 한 답에 함께 나온 것은 {cell(f"fields.{i}.sib")}편입니다. AI는 둘을 저마다 따로 권했습니다.'
    body = section(f"""{crumb}<h1>{e(f['name'])} 가족관계</h1>
{group(f'<p class="big">{fact}</p><p class="small">{basis(f)}</p>{product_note(f)}', f['questions'], "flow text")}""", "first") + section(f"""{tree(f)}""", "tree") + f'<div class="band"><div class="wrap hero">{stage(lead(f), head="<h2>대표로 한 쌍 맞대 보기</h2>", level=3)}</div></div>' + section(f"""{group(f"<h2>맞대 볼 쌍 {cell(f'fields.{i}.pair_count')}개</h2>", f['questions'])}<ul class="pairs">{''.join(pair_line(s) for s in f['pairs'])}</ul>""") + section(f"""<div class="split mid"><h2>{ic("calendar")}<span>주마다 몇 편이었나</span></h2><div>{week_strip(f)}</div></div>""", "band week") + more + section(f"""<div class="split"><div class="flow"><h2>포장에서 볼 곳</h2><p>{e(f['where'])}. <a href="{url('where/')}{'' if f['rule'] == 'number' else '#cosmetic'}">사진과 그림으로 보기</a></p>
{f'<h2 class="gap">아직 확인 중</h2><p>근거가 모자라 형제라고 하지 않았고 숫자에도 넣지 않았습니다.</p><ul class="pend">{pending_list(pend)}</ul>' if pend else ''}</div>
<div class="flow"><h2>AI에게 물은 말</h2><ul class="qs">{qs}</ul></div></div>""")
    page(f"f/{f['slug']}/", f"{f['name']} 형제 {f['pair_count']}쌍: AI가 권한 제품을 {'등록 업소로' if f.get('judged') else '만든 곳으로'} 묶기 | {NAME}", f"AI가 추천한 {josa(f['name'], '을를')} {'뒷면 번호 앞 11자리' if f['rule'] == 'number' else '화장품제조업자'}로 묶었습니다. 답 {f['n']}편 중 {f['sib']}편이 형제를 함께 권했습니다.", body, og=f"og/f/{f['slug']}.png")


def build_pair(p):
    f, s = field(p["field"]), p["slug"]
    a, b = names(p)
    ma, mb = member(p["a"]), member(p["b"])
    top = f"<thead><tr><th>측정 주와 AI</th><th>{e(a)}</th><th>{e(b)}</th><th>GenRank</th></tr></thead>"
    rows = [f'<tr data-gr><th scope="row">{r["week"]}<span>{e(r["ai"])}</span></th><td data-th="{e(a)}">{e(r["a"]["name"])} <span class="small">{cell(f"pairs.{s}.rows.{i}.a.rank")}번째</span></td><td data-th="{e(b)}">{e(r["b"]["name"])} <span class="small">{cell(f"pairs.{s}.rows.{i}.b.rank")}번째</span></td><td>{gr_q(r["q"])}</td></tr>' for i, r in enumerate(p["rows"])]
    base = f'{basis(f)} {cell(f"fields.{f["id"]}.n")}편에서 셌습니다.'
    answers = f"""<div data-gr><h2>둘을 함께 권한 답 {cell(f'pairs.{s}.both')}편</h2><p>{base} 몇 번째는 그 답 안에서 이름이 나온 차례이고 품질 순위가 아닙니다.</p>{sources(f['questions'])}</div>
<div class="scroll" tabindex="0" role="region" aria-label="함께 권한 답 표"><table class="answers">{top}<tbody>{"".join(rows[:3])}</tbody></table></div>{f'<details class="fold"><summary>나머지 답도 펼쳐 보기</summary><div class="scroll" tabindex="0" role="region" aria-label="함께 권한 나머지 답 표"><table class="answers">{top}<tbody>{"".join(rows[3:])}</tbody></table></div></details>' if rows[3:] else ""}""" if p["rows"] else f"<div data-gr><h2>한 답에 함께 나온 적은 없습니다</h2><p>{base} {e(josa(a, '은는'))} {cell(f'members.{p["a"]}.n')}편, {e(josa(b, '은는'))} {cell(f'members.{p["b"]}.n')}편에 따로 나왔습니다.</p>{sources(f["questions"])}</div>"

    def reg(m):
        out = ""
        for r in m["regs"]:
            src = r["source"] or url("market/")
            note = f'<span>{r["checked"]}{". " + e(r["note"]) if r.get("note") else ""}</span>'
            no = f'<b class="num">{r["no"]}</b> {r["tail"]}' if r["no"] else ""
            named = "등록 이름" if r["no"] else "상품고시의 이름"
            out += f'<tr{" class=kin" if (r["no"] or p["key"]) == p["key"] else ""}><th scope="row">{e(r["label"])}<span>{named}: {e(r["reg_name"])}</span></th><td>{no}<span>{e(r["maker"])}</span></td><td><a href="{e(src)}">{LEVEL[r["level"]]}</a>{note}</td></tr>'
        return out
    who = "".join(f'<li><b>{e(m["name"])}</b>: 파는 쪽 {e(m["seller"]) if m["seller"] else "확인 중"}{f" <span class=small>({e(m["seller_note"])})</span>" if m["seller_note"] else ""}<br>{gr_entity(m["gr"], m["name"])}</li>' for m in (ma, mb))
    homes = "".join(f"<li>{x}</li>" for x in two_homes(p)) if is_number(p) else ""
    others = [x for x in f["pairs"] if x != s]
    crumb = f"""<p class="crumb"><a href="{field_url(f)}">{e(f['name'])} 가족관계</a></p><h1>{e(josa(a, '과와'))} <br>{e(b)}</h1>"""
    body = f"""<div class="wrap hero">{stage(p, more=False, head=crumb)}</div>
{section(answers, "band")}
<section><div class="wrap"><h2>무엇으로 확인했나</h2>
<p>두 상표의 {'등록 기록을' if is_number(p) else '상품고시를'} 모두 적어 두었습니다. 붉은 이름이 이 쌍과 {'번호 앞 11자리가' if is_number(p) else '제조업자가'} 같은 것입니다.</p>
<details class="fold"><summary>{'등록 기록' if is_number(p) else '상품고시'} 모두 펼쳐 보기</summary><div class="scroll" tabindex="0" role="region" aria-label="등록 기록 표"><table class="regs"><thead><tr><th>제품</th><th>{'번호와 업소' if is_number(p) else '제조업자'}</th><th>근거</th></tr></thead><tbody>{reg(ma)}{reg(mb)}</tbody></table></div></details>
<ul class="who">{who}</ul>
{f'<h3>{f["pack"]}마다 다를 수 있는 까닭</h3><ul class="dash">{homes}</ul>' if homes else ''}
<p><a href="{family_url(p['key'])}">{'이 번호' if is_number(p) else '이 회사'}에 딸린 AI 추천 제품 모두 보기</a></p></div></section>
<section class="band"><div class="wrap split"><div class="flow"><h2>형제라고 흠은 아닙니다</h2>
<p>{"한 업소에 여러 상표의 제품이 등록되는 것은 흔한 일입니다. 맛과 배합은 저마다 다릅니다." if judged(p) else "잘 만드는 곳에 여러 브랜드가 맡기는 것은 흔한 일이고, 숨긴 것도 아니라 포장 뒷면에 적혀 있습니다."} 다만 AI의 소개에는 그 말이 없으니 고를 때 직접 봅니다. {f'같은 이름도 다른 곳에서 만들 수 있으니 <a href="{url("check/")}">내 {f["pack"]}의 번호</a>를 보세요.' if is_number(p) else f'상자의 화장품제조업자 줄이 <a href="{url("where/")}#cosmetic">어디 있는지 보기</a>'}</p></div>
{f'<div><h2>{e(f["name"])}의 다른 형제</h2><ul class="pairs">{"".join(pair_line(x) for x in others)}</ul></div>' if others else ''}</div></section>"""
    what = f"번호 앞 11자리가 {ro(p['key'])}" if is_number(p) else f"화장품제조업자가 {ro(p['maker'])}"
    count = f"AI가 둘을 한 답에서 함께 권한 것은 {p['both']}편, 같다고 말한 답은 {p['said']}편." if p["both"] else "AI는 둘을 저마다 따로 권했습니다."
    page(f"pair/{s}/", f"{josa(a, '과와')} {b}, {'번호 앞 11자리가 같습니다' if is_number(p) else '제조업자가 같은 회사로 적혀 있습니다'} | {NAME}", f"{josa(a, '과와')} {b}: {what} 같습니다. {count} {"등록 이름과 출처, 포장마다 다를 수 있는 까닭까지." if homes else "등록 이름과 출처까지." if is_number(p) else "제품마다 상품고시의 출처까지."}", body, og=f"og/pair/{s}.png")


def look_first(f, key=""):
    """그 분야에서 손에 든 것을 볼 다음 자리. 번호가 없는 분야에서는 번호 칸으로 보내지 않는다."""
    if f["rule"] == "number":
        return f'<a class="btn go" href="{url("check/")}#a={key}">{ic("match")}이 번호와 맞대기</a>' if key else f'<a class="btn go" href="{url("check/")}">{ic("match")}내 손에 든 둘 맞대기</a>'
    if f["rule"] == "company":
        return f'<a class="btn go" href="{url("where/")}#cosmetic">{ic("where")}상자에서 제조업자 줄 찾기</a>'
    return f'{e(f["where"])}을 봅니다. <a href="{field_url(f)}">생수에서 볼 곳</a>'


def build_question(q):
    d, f, s = load(), field(q["field"]), q["slug"]
    spot = "등록 업소" if f.get("judged") else "만든 곳"  # 등록 기록만 본 분야에서는 만든 곳이라고 잘라 말하지 않는다
    li = []
    for i, t in enumerate(q["top"]):
        made = f'<a href="{family_url(t["place"])}">{e(d["families"][t["place"]]["maker"])}</a>' if t["place"] else ""
        if t["member"]:
            keys = [k for k, fam in d["families"].items() if t["member"] in [x["id"] for x in fam["members"]]]
            made = "".join(f'<a{" class=tall" if len(keys) > 1 else ""} href="{family_url(k)}">{e(d["families"][k]["maker"])}</a>' for k in keys)  # 두 곳에 올라 있으면 둘 다
        li.append(f'<tr data-gr{" class=kin" if made else ""}><th scope="row">{e(t["name"])}<span>{gr_entity(t["slug"], t["name"])}</span></th><td data-l="나온 답">{cell(f"questions.{s}.top.{i}.n")}편</td><td data-l="{spot}">{made or "아직 모름"}</td></tr>')
    kin = f'이 질문의 답 {cell(f"questions.{s}.n")}편 중 <b>{cell(f"questions.{s}.sib")}편</b>이 형제를 함께 권했습니다.' if f["rule"] != "none" else f'이 질문의 답은 {cell(f"questions.{s}.n")}편입니다. 생수는 <a href="{field_url(f)}">AI가 같은 수원지 이야기를 꺼낸 분야</a>라 따로 다룹니다.'
    body = section(f"""<div class="split"><div class="flow"><p class="crumb"><a href="{field_url(f)}">{e(f['name'])}</a></p><h1 class="ask">“{e(q['text'])}”</h1></div>
<div data-gr class="flow"><p class="big">{kin}</p>
<p>{q['weeks'][0]} ~ {q['weeks'][-1]}, {cell(f'questions.{s}.week_count')}주 동안 AI {cell(f'questions.{s}.ais')}종에게 물었습니다.</p><p class="src many">{gr_q(s)} {gr_category(q['category'])}</p></div></div>""", "first") + section(f"""<div data-gr class="flow text"><h2>AI가 꺼낸 이름과 {spot}</h2><p>이름 {cell(f'questions.{s}.names')}가지 가운데 {josa(spot, "을를")} 확인한 것은 {cell(f'questions.{s}.known')}가지입니다. 많이 나온 차례로 앞쪽만 적습니다. 나온 횟수는 품질 순위가 아닙니다. 붉은 이름이 {josa(spot, "을를")} 확인한 제품입니다. {josa(spot, "이가")} 둘이면 {f["pack"]}마다 다를 수 있습니다.{" 상표만 말한 답도 여기서는 셉니다. 분야 쪽은 제품 이름까지 말한 답만 세어 수가 더 적을 수 있습니다." if f["by_product"] else ""}</p>{sources([s])}</div>
<table class="names"><thead><tr><th>이름</th><th class="nb">나온 답</th><th>{spot}</th></tr></thead><tbody>{''.join(li)}</tbody></table>
<p>{look_first(f)}</p>""", "band")
    page(f"q/{s}/", f"“{q['text']}”에 AI가 꺼낸 제품과 {spot} | {NAME}", f"“{q['text']}” AI 답 {q['n']}편에 나온 이름 {q['names']}가지와, 지금까지 확인한 {spot}.", body, og=f"og/q/{s}.png")


def build_family(fam):
    d, key = load(), fam["key"]
    rows = "".join(f'<li data-gr>{face_of(m["id"], key)}<div><b>{e(m["name"])}</b><small>{e(", ".join(m["labels"]))}</small><small>{e(field(member(m["id"])["field"])["name"])}, {said_n(fam, i)}</small>{gr_entity(m["gr"], m["name"])}</div></li>' for i, m in enumerate(fam["members"]))
    pairs = [s for s, p in d["pairs"].items() if p["key"] == key]
    kin = [k for k, c in d["companies"].items() if fam["company"] and c == fam["company"] and k != key]
    links = " ".join(f'<a class="num" href="{family_url(k)}">{k}</a>' if k in d["families"] else f'<b class="num">{k}</b>' for k in kin)
    alone = fam["size"] == 1
    real = "".join(proof_of(r, key) for r in d["real"] if key in (r["no"], (r["also"] or {}).get("no")))
    f = field(member(fam["members"][0]["id"])["field"])
    kinds = list(dict.fromkeys(member(m["id"])["field"] for m in fam["members"]))
    asks = [q for k in kinds for q in field(k)["questions"]]
    days = sorted({r["checked"] for m in fam["members"] for r in member(m["id"])["regs"] if (r["no"] or key) == key})
    told = f' 이 가운데 둘 이상을 함께 권한 답은 {cell(f"families.{key}.together")}편입니다.' if fam["together"] and not alone else ""
    body = section(f"""<div class="split"><div class="flow"><p class="crumb"><a href="{field_url(f)}">{e(f["name"])} 가족관계</a></p><h1>{'번호' if fam['number'] else '제조업자'}가 같은 집</h1>
{group(f'''<p>{'AI가 추천한 제품 가운데 이 번호로 시작하는 것입니다.' if fam['number'] else 'AI가 추천한 제품 가운데 이 회사가 화장품제조업자로 적힌 것입니다.'} {'아직 다른 상표의 형제를 찾지 못했습니다. 이 번호로 시작하는 다른 제품을 보시면 맞대 보세요.' if alone else f'서로 다른 상표 {cell(f"families.{key}.size")}개가 여기에 올라 있습니다.' + (' 같은 상표의 제품은 하나로 셌습니다.' if len(fam["members"]) > fam["size"] else "") + told}</p>''', asks)}
<p class="acts">{look_first(f, key)}</p>{f'<p class="links"><a href="{url("scan/")}#no={key}">이 업소의 등록 제품 모두 보기</a>{f'<a href="{home_url(key)}">이 집에서 AI가 권한 제품과 AI의 말</a>' if key in scan_join.recommended() else ""}</p>' if fam["number"] and key in site_scan.homes() else f'<p class="links"><a href="{url("scan/")}">뒷면 번호 비추기</a></p>'}</div>
<div class="fams one"><div class="fam"><h2 class="plate"><small>{'번호 앞 11자리' if fam['number'] else '화장품제조업자'}</small><b class="num">{e(key)}</b><small>{e(fam['maker'])}</small></h2><ul>{rows}</ul></div></div></div>
{f'<div class="links"><span>같은 회사의 다른 번호</span>{links}</div>' if links else ''}
{'' if fam['number'] else '<p class="honest">화장품은 회사 이름까지만 적혀 있어 어느 공장인지는 알 수 없습니다.</p>'}
<p class="small">출처: <a href="{e(fam['source'])}">{'식품안전나라 공개 조회 화면' if fam['number'] else '판매 페이지 상품고시'}</a>, {", ".join(days)} 확인. {'등록이 남아 있다고 지금도 여기서 만든다는 뜻은 아닙니다.' if fam['number'] else '지금 파는 상자에는 다르게 적혀 있을 수 있습니다.'}</p>""", "first")
    if real:
        body += section(f'<h2>직접 찍은 뒷면</h2><div class="proofs3">{real}</div>', "band")
    if pairs:
        body += section(f'<h2>형제 쌍</h2><ul class="pairs">{"".join(pair_line(s) for s in pairs)}</ul>')
    who = ", ".join(m["name"] for m in fam["members"])
    title = f"{ro(key)} 시작하는 번호: {fam['maker']}" if fam["number"] else f"화장품제조업자 {fam['maker']}의 AI 추천 제품"
    page(f"family/{key}/", f"{title} | {NAME}", f"{'품목보고번호 앞 11자리가 ' + key + '인' if fam['number'] else '화장품제조업자가 ' + fam['maker'] + '인'} AI 추천 제품: {who}.", body, og=f"og/family/{key}.png")


def often():
    """가장 자주 한 답에 함께 나온 형제. 번호로 본 것과 회사 이름까지만 본 것을 나눠 적는다."""
    d = load()
    line = lambda s, name=pair_link: f'{name(s)} {cell(f"pairs.{s}.both")}편'
    a, b = d["facts"]["top_number"], d["facts"]["top"]
    more = f"<p>회사 이름까지만 견주는 선크림까지 넣으면 {line(b, lambda s: e(" × ".join(names(d["pairs"][s]))))}입니다.</p>" if a != b else ""
    return group(f'<h3>가장 자주 함께 권한 형제</h3><p>번호로 확인한 쌍 가운데서는 {line(a)}으로 가장 많았습니다.</p>{more}', list(dict.fromkeys(asked(d["pairs"][a]) + asked(d["pairs"][b]))))


def price_gap():
    """한 답 안의 한 알 값 차이. 값은 인용한 문장에서 읽어 build_data.py가 계산한다."""
    x = load()["facts"]["price"]
    return f'한 답이 한 알 {x["low"]}원과 {x["high"]}원으로 소개한 둘, 번호 앞자리는 같았습니다' if x else "한 답 안에서 한쪽은 균형 최고, 한쪽은 비싼 편이었습니다"


def build_found():
    d = load()
    coin = d["fields"]["coin"]
    maybe = f'{cell("fields.coin.sib")}편 모두, 봉지에 따라 번호가 다를 수 있는 이름이 하나는 끼어 있습니다. 그래서 이름만 보지 않고 내 봉지의 번호를 봅니다.' if not coin["sole"] else f'그 가운데 {cell("fields.coin.sole")}편은 두 제품 모두 번호가 하나뿐이고, 나머지는 봉지에 따라 번호가 다를 수 있습니다.'
    cup, drink = d["fields"]["coffee"], d["fields"]["protein"]
    rows = "".join(f'<tbody data-gr><tr><th scope="row"><a href="{field_url(f)}">{e(f["name"])}</a><span>{cell(f"fields.{f["id"]}.week_count")}주</span></th><td data-l="AI 답">{cell(f"fields.{f["id"]}.n")}편</td><td data-l="형제를 함께 권한 답">{cell(f"fields.{f["id"]}.sib") + "편" if f["rule"] != "none" else "세지 않음"}</td><td data-l="같은 공장·수원지를 말한 답">{cell(f"fields.{f["id"]}.same_all")}편</td></tr><tr class="srcs"><td colspan="4">{sources(f["questions"])}</td></tr></tbody>' for f in d["fields"].values())
    body = section(group(f"""<h1>AI 답 {cell('totals.answers')}편과 뒷면 번호를 <br>맞대어 찾은 것</h1><p>AI {cell('totals.ais')}종에게 물은 {cell('totals.questions')}가지 질문의 답입니다.</p>""", list(d['questions']), "flow") + f'''<p class="links"><a href="{url('scan/')}">내가 든 제품은 뒷면 번호 비추기로</a></p>''', "first") + section(f"""<div class="split mid">{slips(cup)}<div class="flow">{group(f"""<h2>1. 컵커피: {every_week(cup)}</h2><p>{headline(cup)}</p><p class="small">{basis(cup)}입니다.</p>""", cup['questions'])}<p class="small caveat">{caveat(first_pair())}</p><p class="links"><a href="{field_url(cup)}">컵커피 가족관계</a><a href="{pair_url(first_pair()['slug'])}">첫 쌍 맞대기</a></p></div></div>""", "band") + section(f"""<div class="split mid"><div class="flow">{group(f"<h2>2. 단백질 음료: {every_week(drink)}</h2><p>{headline(drink)}</p>{judged_note(drink)}", drink["questions"])}<p class="links"><a href="{field_url(drink)}">단백질 음료 가족관계</a></p></div>{slips(drink)}</div>""") + section(f"""<div class="split mid">{slips(coin)}<div class="flow">{group(f"""<h2>3. 코인육수: {every_week(coin)}</h2><p>{headline(coin)}</p><p>{maybe}</p><p class="small">{basis(coin)}입니다. 그 가운데 {cell('fields.coin.sib_ais')}종이 형제를 함께 권했습니다.</p>""", coin['questions'])}<div data-gr><p>콜라겐은 {cell('fields.collagen.n')}편 중 {cell('fields.collagen.sib')}편, 선크림은 회사 이름까지만 견줘 {cell('fields.sunscreen.n')}편 중 {cell('fields.sunscreen.sib')}편입니다. 어느 답도 만든 곳이 같다는 말은 하지 않았습니다.</p>{sources(d['fields']['collagen']['questions'] + d['fields']['sunscreen']['questions'])}</div></div></div>
<div class="split"><div>{week_strip(coin)}</div>{often()}</div>""", "band") + section(f"""<h2>4. {price_gap()}</h2>
{contrast()}""") + section(f"""<div class="flow text"><h2>5. 생수에서는 AI가 같은 수원지 이야기를 꺼냈습니다</h2>{group(f"<p>{versus()}</p>", d["fields"]["water"]["questions"] + coin["questions"])}<p>같은 낱말로 {COUNT[len(load()["fields"])]} 분야를 모두 셌습니다. AI가 못 하는 말은 아닙니다. 우리가 센 {COUNT[len(load()["fields"])]} 분야에서는 생수에서만 나왔습니다.</p></div>
<table class="names four"><thead><tr><th>분야</th><th>AI 답</th><th>형제를 함께 권한 답</th><th>“같은 공장·수원지”를 말한 답</th></tr></thead>{rows}</table>""", "band", "fields") + section(f"""<div class="split mid"><div class="flow"><h2>6. 이름만으로는 모르고, 내 봉지를 봐야 합니다</h2><p>마트에서 찍은 샘표 연두링 봉지에는 F1과 F2 번호가 함께 있었고, 소비기한 옆 글자는 F2였습니다. 해통령 육수한알 진한맛도 두 곳에 올라 있습니다. 시크릿코인은 세 회사에 올라 있습니다. 같은 이름의 두 봉지가 다른 곳에서 나왔을 수 있습니다.</p><p class="links"><a href="{url('where/')}#f2">읽는 법</a><a href="{url('check/')}">번호 맞대기</a></p></div>
<figure>{date_shot()}<figcaption>샘표 연두링 한우와 야채, {SHOT}.</figcaption></figure></div>""") + section(same_brand(), "band")
    page("found/", f"AI 답 {d['totals']['answers']}편과 뒷면 번호를 맞대어 찾은 것 | {NAME}", f"컵커피 답 {cup['n']}편 중 {cup['sib']}편, 코인육수 답 {coin['n']}편 중 {coin['sib']}편이 같은 번호로 올라 있는, 상표가 다른 둘을 함께 권했습니다. 생수에서는 AI가 같은 수원지 이야기를 꺼냈습니다. 세는 방법과 원문 링크.", body, og="og/found.png")


def from_where():
    """화면의 무엇이 API 응답에서 오고, 무엇을 손으로 적었는지."""
    return f"""<h2>무엇이 어디서 오나</h2><table class="names from-where"><thead><tr><th>화면에 보이는 것</th><th>나온 곳</th></tr></thead><tbody>
<tr><th scope="row">어떤 둘을 맞댈지, 함께 권한 편수, 주마다 달라진 것</th><td>GenRank API 응답의 추천 항목(entities)에서 계산</td></tr>
<tr><th scope="row">두 제품의 소개 문장, 측정 주, AI 이름</th><td>GenRank API 응답의 답 원문. 글자 그대로 있어야 사이트가 만들어집니다</td></tr>
<tr><th scope="row">컵커피와 단백질 음료에서 AI가 말한 제품</th><td>답 원문을 읽고 손으로 가림(data/judged.json). 적어 둔 글이 원문에 없으면 사이트가 만들어지지 않습니다</td></tr>
<tr><th scope="row">상표와 질문 목록, GenRank.com 주소</th><td>GenRank API 응답의 이름과 slug</td></tr>
<tr><th scope="row">건강기능식품의 번호와 업소</th><td>식약처 건강기능식품정보 API 응답. 응답에 없는 번호가 있으면 사이트가 만들어지지 않습니다</td></tr>
<tr><th scope="row">식품의 번호, 화장품제조업자</th><td>손으로 찾아 적음. 조회 화면, 상품고시, 온라인몰 상품 정보, 실물 포장</td></tr>
<tr><th scope="row">AI가 말한 이름과 등록 제품을 잇는 것, 보여 줄 문장 고르기, 두 제품의 대사</th><td>손으로 적음</td></tr></tbody></table>"""


# 이 화면만의 모양. 적은 값이 style.css에 그대로 있는지 check_site.py가 본다: (무엇, 어떻게, CSS에 있어야 할 글). 폭마다 잰 크기는 docs/개발.md에 있다
LOOK = [
    ("색", "밝은 종이 #FBFAF6에 먹 #1F1B16. 포장과 사진이 서는 매대만 #F1ECE0입니다. 붉은 #B8232F는 도장, 맞물린 번호, 사진 위의 테, 누를 단추, 만든 곳을 확인한 이름에만 씁니다.", ["--paper:#FBFAF6", "--ink:#1F1B16", "--bench:#F1ECE0", "--seal:#B8232F"]),
    ("포장", "컵, 종이팩, 봉지, 상자를 직접 그렸습니다. 왼쪽은 청록 #3F5C5A, 오른쪽은 황토 #D6B27A. 끌면 뒤집혀 뒷면이 나오고, 번호 11칸이 하나씩 맞물린 뒤 도장이 8도 기울어 찍힙니다.", ["--a:#3F5C5A", "--b:#D6B27A", "rotate:-8deg"]),
    ("글자", "본문 17px, 줄 간격 1.65배. 제목은 명조로 휴대폰에서 28~34px, 넓은 화면에서 44px입니다. 두 상표 이름이 들어가는 긴 제목과 놀이 제목만 조금 작게 둡니다.", ["--s2:1.0625rem", "var(--s2)/1.65", "clamp(1.75rem,8.6vw,2.125rem)", "h1{font-size:2.75rem}"]),
    ("누르는 자리", "단추, 메뉴, 글 속 링크까지 모두 높이 48px 이상이고 서로 겹치지 않습니다. 맞대기 단추는 60px, 좁고 짧은 휴대폰에서는 54px입니다.", [".meet{width:100%;margin-top:12px;min-height:60px", "min-height:48px", "padding-block:14px"]),
    ("배치", "휴대폰은 메뉴가 엄지가 닿는 아래에 있고, 넓은 화면은 왼쪽에 포장, 오른쪽에 글을 둡니다. 글자를 두 배로 키워도 넘치지 않습니다.", [".nav{position:fixed", "@media(min-width:56.25em){"]),
]


def looks():
    return f"""<h2>이 화면의 모양</h2><dl class="look-list">{"".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b, _ in LOOK)}</dl>
"""


def build_about():
    d = load()
    coin = d["fields"]["coin"]
    body = f"""<section class="first"><div class="wrap"><article class="flow doc"><h1>자료와 방법, <br>그리고 모르는 것</h1>
<h2>AI 답</h2>{group(f"""<p><a href="https://www.genrank.com">GenRank.com</a> API v2로 받은 질문 {cell('totals.questions')}개, 답 {cell('totals.answers')}편, AI {cell('totals.ais')}종입니다. 컵커피, 단백질 음료, 코인육수는 {cell('fields.coin.week_count')}주({span(coin)}), 나머지는 {cell('fields.sunscreen.week_count')}주({span(d['fields']['sunscreen'])})입니다. 한 주에 답한 AI는 {cell('fields.coin.ai_min')}~{cell('fields.coin.ai_max')}종입니다.</p>""", list(d['questions']))}
{from_where()}
<h2>만든 곳, 어떻게 확인했나</h2><ul>
<li><b>실물 포장.</b> 국물 제품 {cell('totals.real')}가지의 뒷면을 {SHOT}했습니다. 샘표 연두링의 F1 번호는 식품안전나라에서 본 빅마마씨푸드(주)F1의 번호와 앞 11자리가 같았습니다.</li>
<li><b>등록 기록.</b> 식품안전나라의 식품 조회와 건강기능식품 조회 화면에서 제품 이름으로 찾아 업소와 번호를 적었습니다(2026-12-24, 컵커피와 단백질 음료는 2026-12-26). 해통령, 샘표 연두, 시크릿코인은 조회 화면에 나온 줄을 저장소의 data/foods/records.json에 그대로 남겼습니다.</li>
<li><b>온라인몰 상품 정보.</b> 맥심 T.O.P 마일드 컵의 라벨 그림과 커피타운 딥브라운 모카의 상품 정보를 읽었습니다(2026-12-26). T.O.P 라벨에서는 제조원과 판매원을 읽었고, 판매원 줄에 서울우유협동조합이 적혀 있습니다. 2026년 8월 포장이 바뀌기 전 라벨입니다. 커피타운에서는 생산자 칸을 읽었고, 판매원 줄은 보지 못했습니다.</li>
<li><b>상품고시.</b> 화장품은 판매 페이지의 상품고시에 적힌 화장품제조업자를 읽었습니다(2026-12-24).</li>{htfs_note()}</ul>
<p class="links"><a href="{url('market/')}">직접 찍은 사진</a><a href="{FOOD_VIEW}">식품안전나라 식품 조회</a><a href="{HF_VIEW}">건강기능식품 조회</a></p>
<h2>형제라고 하는 기준</h2><ul><li>상표가 다르고, 번호 앞 11자리가 같을 때. 화장품은 제조업자 회사 이름이 같을 때(공장은 모릅니다).</li><li>한 회사가 가진 자매 상표로 확인되면 뺍니다.</li><li>“함께 권했다”는 GenRank가 답마다 뽑아 둔 추천 항목에 두 제품이 다 있을 때입니다.</li><li>컵커피와 단백질 음료는 이름만으로 어느 맛인지 알 수 없을 때가 많아, 답을 읽고 제품을 가렸습니다. 어느 등록인지 가리지 못하면 세지 않습니다.</li><li>건강기능식품은 같은 상표도 제품마다 만든 곳이 다르므로, AI가 제품 이름까지 말해 번호를 가릴 수 있을 때만 셉니다.</li><li data-gr>코인육수는 규칙이 더 느슨합니다. ‘해통령 육수한알’, ‘시크릿코인’처럼 여러 곳에 올라 있는 이름도, 그 가운데 한 곳의 번호가 같으면 셉니다. 그래서 {cell('fields.coin.sib')}편이라는 수 옆에는 늘 “봉지에 따라 번호가 다를 수 있는 이름 포함”이라고 적습니다.{sources(coin['questions'])}</li><li>“그 말을 했다”는 답에 제조원, 위탁 생산, OEM, 같은 공장·회사·수원지, 또는 그 업소 이름이 있을 때입니다. 낱말로 세므로 돌려 말한 것은 놓칠 수 있습니다.</li><li>시크릿코인을 “빅마마 이혜정의 시크릿코인”이라고 부른 답이 여럿 있습니다. 만든 업소 이름과 겹치는 말이지만, 해통령이나 샘표 연두와 같은 곳이라고 한 답은 없어서 세지 않았습니다.</li></ul>
<h2>모르는 것과 한계</h2><ul>
<li><b>실물을 본 것은 일부입니다.</b> 샘표 연두링, 청정원 맛선생, 백설 1분링만 봉지를 봤고 컵커피, 단백질 음료, 해통령, 시크릿코인을 비롯한 나머지는 등록 기록이나 상품 정보만 봤습니다. 등록이 남아 있어도 지금은 다른 곳에서 만들 수 있습니다.</li>
<li><b>한 제품이 여러 곳에 올라 있기도 합니다.</b> 시크릿코인은 세 회사에, 해통령 육수한알 진한맛과 샘표 연두링은 한 회사의 여러 업소에, 남양 테이크핏 맥스와 커피빈 컵커피는 서로 다른 업소에 올라 있습니다. 같은 두 제품도 포장에 따라 번호가 다를 수 있습니다.</li>
<li><b>상표별 판매원은 다 확인하지 못했습니다.</b> 판매원 줄을 읽은 것은 맥심 T.O.P 마일드 컵의 바뀌기 전 라벨뿐입니다. 상표가 다르다는 말은 파는 회사가 서로 관계없다는 뜻이 아닙니다.</li>
<li><b>등록 이름에는 상표가 없을 때가 많습니다.</b> 국물의신과 동원, 삼분육수와 밀라이트, 스페셜핏과 고려은단은 제품 이름이 같다는 근거로 이었습니다.</li>
<li><b>앞 11자리 규칙은 관찰입니다.</b> 따로 셀 때 조회 화면에서 견준 여섯 업소의 276줄과 실물 {cell('totals.real')}가지에서 같은 업소면 앞자리가 같았고, 식품첨가물 1줄만 달랐습니다. 규칙을 적은 공식 문서는 찾지 못했습니다.</li>
<li><b>같은 업소가 같은 제품을 뜻하지 않습니다.</b> 원료, 배합, 등급은 여기 자료로 알 수 없습니다. 무엇을 사라고 권하지 않습니다.</li>
<li>콜라겐과 유산균 답의 효능 이야기는 판단하지 않습니다.</li></ul>
<details class="fold"><summary>아직 형제라고 하지 않은 것</summary><p>근거가 모자라 숫자에 넣지 않았습니다.</p><ul class="pend">{pending_list(d['pending'])}</ul></details>
{looks()}
<h2>잘 안 될 때</h2><ul><li>자료에 없는 번호나 상표를 넣으면 없다고 말하고, 다음에 할 일을 적습니다.</li><li>건강기능식품 제품 이름을 못 받으면 까닭과 [다시 불러오기] 단추가 나옵니다. 번호 맞대기는 그대로 됩니다.</li><li>주마다 새 답을 받다가 GenRank API가 실패하면 배포하지 않습니다. 사이트에는 앞 주 자료가 그대로 남고, 화면 맨 위에 몇 주 전 자료인지 적습니다.</li></ul>
<h2>이 화면이 저장하는 것</h2><p>놀이에 넣은 이름과 지난 기록, 하던 놀이, 맞댄 번호와 값, 담아 둔 쌍, 마지막으로 오신 날과 그때의 측정 주는 이 브라우저에만 남습니다. 주소에도 적지 않고 서버로 보내지 않습니다. [결과 보내기]로 만든 주소에는 번호가 들어가지만 # 뒤에 적혀 있어, 받은 사람이 열어도 서버로 가지 않습니다. 놀이의 [친구에게 넘기기]와 결과 [보내기]로 만든 주소에는 넣은 이름과 뒤집은 차례가 들어갑니다. 이것도 # 뒤에 두어 서버로 가지 않지만, 주소를 받은 사람은 볼 수 있습니다. 방문자를 세는 도구도 없습니다. 한 번 연 화면은 인터넷이 끊겨도 다시 열립니다.</p>
<h2>사진과 그림</h2><p>포장 사진은 {SHOT}한 것이고 매대, 손, 가격표를 잘라 냈습니다. 뒷면 사진은 그늘을 걷어 밝기를 고르게 맞췄습니다. 소비기한 사진 한 장에서는 그 아래에 찍힌 사람 이름 한 줄을 덮었습니다. 붉은 테는 나중에 그려 넣은 것입니다. 컵, 종이팩, 봉지, 도장, 아이콘, 번호 위치 그림은 직접 그린 SVG입니다. 제목 글꼴은 Noto Serif KR(SIL OFL 1.1)에서 쓰는 글자만 담았습니다. 제품 이름과 상표는 각 회사의 것입니다.</p>
<h2>고칠 곳을 찾으셨다면</h2><p>뒷면 사진이 가장 좋은 증거입니다. 저장소의 data/makers.json이 만든 곳을 적은 파일이고, 고치면 모든 쪽의 숫자가 다시 계산됩니다.</p></article></div></section>"""
    page("about/", f"자료와 방법, 그리고 모르는 것 | {NAME}", "GenRank AI 답과 식품안전나라 등록 기록, 직접 찍은 뒷면 사진을 어떻게 이었는지, 형제라고 부르는 기준과 아직 모르는 것.", body, og="og/about.png")


def lost(text):
    """찾는 쪽이 없을 때의 화면. 이름이 비어 있는 봉지 하나와 할 일."""
    return section(f'<div class="split mid lost"><div class="flow">{text}</div><div class="bench"><div class="one-pack">{back("coin", "b", "아직 모름", "아직 모름")}</div><div class="plank"></div></div></div>', "first")


def build_404():
    page("404.html", f"없는 주소입니다 | {NAME}", "찾는 쪽이 없습니다. 첫 화면이나 맞대기 화면으로 가세요.", lost(f"""<h1>이 주소로 등록된 쪽이 없습니다</h1><p>주소가 바뀌었거나 잘못 적혔습니다. 찾던 제품이 있으면 번호로 바로 맞대 보세요.</p><p class="acts"><a class="btn go" href="{url('check/')}">{ic("match")}번호 두 개 맞대기</a></p><p class="links"><a href="{url()}">첫 화면</a></p>"""), og="og/404.png", index=False)


def build_offline():
    """인터넷이 없을 때, 받아 두지 않은 쪽 대신 서비스 워커가 보여 준다."""
    page("offline.html", f"받아 두지 않은 쪽입니다 | {NAME}", "인터넷이 끊겼거나 답이 없어 이 쪽을 열지 못했습니다. 받아 둔 맞대기와 수첩은 그대로 됩니다.", lost(f"""<h1>이 쪽은 받아 두지 않았습니다</h1><p>인터넷이 끊겼거나 답이 너무 늦고, 전에 연 적도 없는 쪽입니다. 연결되면 같은 주소를 다시 여세요. 맞대기와 수첩, 번호 위치는 지금도 됩니다.</p><p class="acts"><a class="btn go" href="{url('check/')}">{ic("match")}번호 두 개 맞대기</a></p><p class="links"><a href="{url('note/')}">수첩</a><a href="{url('where/')}">번호 위치</a></p>"""), og="og/404.png", index=False)
