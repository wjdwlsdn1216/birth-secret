"""쪽 본문. 첫 화면, 분야, 쌍, 질문, 번호(가족), 맞대기, 수첩, 번호 위치, 찾은 것, 방법."""
import json
import re

from site_art import pack, seal, where_svg
from site_core import FOOD_VIEW, HF_VIEW, HONEST, NAME, SHOT, cell, e, family_url, field_url, gr_entity, gr_q, gr_q_url, josa, load, page, pair_url, photo, q_url, ro, ROOT, span, url

HEALTH_EXTRA = {"20060020008"}  # AI 추천 제품은 없지만 회사를 아는 건강기능식품 업소
LEVEL = {"direct": "식품안전나라에서 직접 조회", "retail": "판매 페이지의 상품고시에서 읽음", "label": "실물 포장 확인"}


def member(i):
    return load()["members"][i]


def field(i):
    return load()["fields"][i]


def names(p):
    return member(p["a"])["name"], member(p["b"])["name"]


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
        tail = f'상대 {f["pack"]}가 {short(p["reg_" + other]["maker"])}일 때의 판정입니다. 두 {f["pack"]}가 모두 {", ".join(short(x["maker"]) for x in shared)}면 형제입니다. <a href="{url("check/")}">번호 둘을 직접 맞대 보세요.</a>' if shared else f'{e(josa(you, "과와"))} 견준 판정입니다.'
        out.append(f'<div class="twin bag"><p><b>{head}</b> {ask}</p>{"".join(rows)}<p class="small">{tail}</p></div>')
    return "".join(out)


def todo(f=None, health=False):
    """형제인 것을 안 다음에 할 일 세 줄. 분야마다 견줄 것이 달라 말도 다르다."""
    link = lambda t: f'<a href="{url("check/")}">{t}</a>' if f else t
    kind = f["id"] if f else "collagen" if health else ""
    if kind == "sunscreen":
        rows = [("전성분 앞쪽 다섯 가지를 견줍니다.", "많이 든 차례입니다. 비슷하면 값으로, 다르면 차단 지수와 바르는 느낌으로 고릅니다."), ("1ml에 얼마인지 셉니다.", "용량이 달라 상자 값만으로는 모릅니다."), ("이 쌍을 담아 둡니다.", "AI가 다시 함께 권하면 첫 화면에서 알려 드립니다.")]
    elif kind in ("collagen", "probiotics"):
        rows = [("기능성분의 하루 양을 견줍니다.", "뒷면 ‘영양·기능정보’ 표에 있습니다. 비슷하면 값으로, 다르면 양과 먹는 방법으로 고릅니다."), ("하루치가 얼마인지 셉니다.", "하루에 먹는 개수가 달라 포장값만으로는 모릅니다."), (link("수첩에 적어 둡니다."), "다음에 살 때 지난 값과 바로 견줍니다.")]
    else:
        like = "입맛으로" if f else "내게 맞는 쪽으로"
        rows = [("원재료명 앞쪽 다섯 가지를 견줍니다.", f"많이 든 차례입니다. 비슷하면 값으로, 다르면 {like} 고릅니다."), ("하나에 얼마인지 셉니다.", "개수와 무게가 달라 포장값만으로는 모릅니다."), (link("수첩에 적어 둡니다."), "다음 장날 지난 값과 바로 견줍니다.")]
    return '<ol class="todo">' + "\n".join(f"<li><b>{a}</b> {b}</li>" for a, b in rows) + "</ol>"


def digits(p):
    """맞물리는 번호 두 줄. 앞 11자리만 크게 두고, 제품마다 다른 뒤 번호는 아래 글로 적는다."""
    row = lambda: "".join(f"<li>{e(c)}</li>" for c in p["key"])
    if is_number(p):
        after = f'번호 앞 11자리입니다. 뒤 번호는 제품마다 다릅니다(왼쪽 <b class="num">{p["reg_a"]["tail"]}</b>, 오른쪽 <b class="num">{p["reg_b"]["tail"]}</b>).'
    else:
        after = "화장품은 번호가 없어 화장품제조업자 이름을 맞댑니다."
    what = "번호 앞 11자리" if is_number(p) else "화장품제조업자"
    here = short(p["maker"])
    if here != p["maker"]:  # F1, F2처럼 업소가 갈리는 회사면, 어느 업소의 번호를 맞댔는지 먼저 말한다
        many = [member(p[s])["name"].replace("샘표 ", "") for s in "ab" if len(homes_of(p, s)) > 1]
        after += f' {here} 번호끼리 맞댄 결과입니다.' + (f' {e(" 또는 ".join(many))} 봉지가 F2면 아래에서 다시 보세요.' if many else "")
    return f"""<div class="digits{"" if is_number(p) else " words"}" role="img" aria-label="두 제품의 {what}: {e(p['key'])}"><ol class="ra">{row()}</ol><ol class="rb">{row()}</ol></div>
<p class="cap">{after}</p>"""


def match_rows(p):
    """AI가 말한 이름, 견준 제품, 번호, 근거를 한 줄씩. 사진과 번호와 인용이 같은 제품을 가리키는지 여기서 보인다."""
    out = []
    for s in "ab":
        r = p["reg_" + s]
        no = f'<b class="num">{r["no"]}</b> {r["tail"]}' if r["no"] else e(r["maker"])
        gap = f'. {e(p["gap_" + s])}' if p["gap_" + s] else ""
        out.append(f'<div class="{s}"><dt>AI가 말한 이름 ‘{e(p["said_" + s])}’{gap}</dt><dd><b>{e(r["label"])}</b><span>{no}</span><span>{LEVEL[r["level"]]}, {r["checked"]}</span></dd></div>')
    return f'<dl class="match">{"".join(out)}</dl>'


def stage(p, level=2, more=True):
    """두 포장이 놓인 자리. 끌거나 두드리거나 단추를 누르면 뒤집히며 맞물린다(app.js Stage). 스크립트가 꺼져 있으면 결과까지 그대로 보인다."""
    f = field(p["field"])

    def one(s):
        r, q = p["reg_" + s], p["quote_" + s]
        return f"""<figure class="pack {s} {f["shape"]}">
<blockquote><p>“{e(q['text'])}”</p></blockquote>
<div class="turn"><div class="face front">{pack(f["shape"], "front")}<b>{e(r["label"])}</b></div>
<div class="face back">{pack(f['shape'], 'back')}<dl><dt>{'등록 이름' if is_number(p) else '제품'}</dt><dd>{e(r['reg_name'])}</dd><dt>{'제조업소' if is_number(p) else '제조업자'}</dt><dd>{e(r['maker'])}</dd></dl></div></div></figure>"""
    qa, qb, s = p["quote_a"], p["quote_b"], p["slug"]
    src = lambda q: f'{e(q["ai"])}, 측정 주 {q["week"]}'
    link = gr_q(qa["q"], "GenRank 원문")
    by = f'<b>AI가 한 답에서 둘을 이렇게 소개했습니다.</b> {src(qa)} · {link}' if p["one_answer"] else f'<b>AI가 둘을 저마다 이렇게 소개했습니다.</b> 왼쪽 {src(qa)}, 오른쪽 {src(qb)} · {link}'
    if p["both"]:
        fact = f'둘을 한 답에서 함께 권한 AI 답은 <b>{cell(f"pairs.{s}.both")}편</b>, 그 가운데 {"만든 곳이" if is_number(p) else "제조업자가"} 같다고 말한 답은 <b>{cell(f"pairs.{s}.said")}편</b>입니다.'
    else:
        fact = f'AI는 둘을 저마다 권했고, 한 답에 함께 나온 것은 <b>{cell(f"pairs.{s}.both")}편</b>입니다.'
    kin = f'두 제품의 번호는 모두 <b>{e(p["maker"])}</b>의 번호로 시작합니다.' if is_number(p) else f'두 제품의 상품고시에 화장품제조업자가 모두 <b>{e(p["maker"])}</b>{ro(p["maker"])[len(p["maker"]):]} 적혀 있습니다. 어느 공장인지는 적혀 있지 않습니다.'
    homes = two_homes(p, near=False) if is_number(p) else []
    bags = bag_check(p) if is_number(p) else ""
    warn = f'<details class="twin"><summary>이름이 비슷한 다른 제품이 올라 있는 곳</summary>{"".join(f"<p>{x}</p>" for x in homes)}</details>' if homes else ""
    price = f'<p class="cap note">{e(p["price_note"])}</p>' if p["price_note"] else ""
    go = f'<a class="btn" href="{url("check/")}">내 손에 든 둘도 맞대기</a>' if is_number(p) else f'<a class="btn" href="{url("where/")}#cosmetic">상자에서 제조업자 줄 찾기</a>'
    a, b = names(p)
    h = f"h{level}"
    return f"""<section class="stage" data-pair="{e(s)}" aria-label="{e(josa(a, '과와'))} {e(b)} 맞대기">
<p class="hook">{e(p['hook'])}</p>
<p class="by">{by}</p>
<div class="packs">{one('a')}{one('b')}{seal()}</div>
<div class="act"><button type="button" class="meet">뒷면 맞대기</button></div>
{price}
{digits(p)}
<div class="verdict">
<p class="talk"><span class="a">{e(p['line_a'])}</span><span class="b">{e(p['line_b'])}</span></p>
<{h} tabindex="-1">형제입니다. {'같은 곳에 올라 있는 제품입니다' if is_number(p) else '제조업자가 같은 회사로 적혀 있습니다'}</{h}>
<p class="now"><b>이제 이렇게 고르세요</b></p>
{todo(f)}
{bags}
<p>{kin} {fact}</p>{f"<p>{e(p["price_note"])}</p>" if p["price_note"] else ""}
<p class="honest">{HONEST}</p>
{match_rows(p)}{warn}
<p class="next">{go}<button type="button" class="ghost watch" data-watch="{e(s)}" data-both="{p["both"]}">이 쌍 담아 두기</button>{f'<a href="{pair_url(s)}">이 쌍 자세히</a>' if more else ""}<button type="button" class="link apart">다시 떼어 놓기</button></p>
<p class="small" role="status"></p>
</div>
</section>"""


def crop(r, key=None):
    """뒷면 사진의 번호 줄. 앞 11자리에 붉은 테두리. 번호가 둘이면 이 봉지가 나온 곳(소비기한 옆 글자)이나 key에 맞는 쪽만 두른다."""
    also, boxes = r["also"], [r["box"]]
    if also:
        boxes = [also["box"]] if key == also["no"] or not key and r["bag"] == "F2" else [r["box"]] if key else [r["box"], also["box"]]
    alt = f"{r['name']} 뒷면의 품목보고번호 줄, {r['no']} {r['tail']}" + (f", 또 하나의 번호 {also['no']} {also['tail']}" if also else "")
    marks = "".join(f'<i style="left:{x}%;width:{w}%"></i>' for x, w in boxes)
    return f'<div class="crop">{photo(r["crop"], alt)}{marks}</div>'


def proof_of(r, key=None):
    two = ""
    if r["also"]:
        two = f' 번호가 두 곳(F1, F2) 것으로 함께 찍혀 있고, <a href="{url("where/")}#f2">소비기한 옆 글자</a>가 그 봉지가 나온 곳입니다.'
        two += f' 사진 속 봉지는 {r["bag"]}입니다.' if r["bag"] else ""
    return f'<figure class="proof">{crop(r, key)}<figcaption>{e(r["name"])} 실물 뒷면, {SHOT}.{two}</figcaption></figure>'


def f2_steps():
    """번호가 둘 찍힌 봉지를 읽는 차례. 사진 속 봉지는 F2에서 나왔다."""
    r = load()["real"][0]
    return f"""<div class="steps"><figure>{crop(r)}<figcaption>1. 번호가 둘입니다. 앞이 F1, 뒤가 F2입니다.</figcaption></figure>
<figure class="half"><div class="crop">{photo('date-yondu-hanu.webp', '소비기한 2028.04.13 뒤에 F2가 찍힌 사진')}<i style="left:82.5%;width:11.5%;top:63%;bottom:2%"></i></div><figcaption>2. 소비기한 바로 뒤 글자가 F2입니다. 이 봉지의 번호는 F2 쪽, <b class="num">{r['also']['no']}</b> {r['also']['tail']}입니다.</figcaption></figure></div>"""


def kin_data():
    """맞대기와 알림이 쓰는 번호표. HTML 안에 함께 넣어, 매장에서 전파가 약해도 바로 견준다."""
    d = load()
    nos, listed = {}, {}
    for r in json.loads((ROOT / "data" / "foods" / "records.json").read_text(encoding="utf-8"))["rows"]:
        listed.setdefault(r["no"], {})[r["tail"]] = [r["name"], ""]
    for m in d["members"].values():
        for r in m["regs"]:
            if r["no"]:
                listed.setdefault(r["no"], {})[r["tail"]] = [r["reg_name"], m["name"]]  # 뒤 번호: [등록 이름, AI가 부르는 상표]
    for k, fam in d["families"].items():
        if fam["number"]:
            says = [{"name": s["name"], "tails": s["on"][k], "text": s["text"], "ai": s["ai"], "week": s["week"], "url": gr_q_url(s["q"])} for s in d["says"] if k in s["on"]]
            nos[k] = {"maker": fam["maker"], "company": fam["company"], "hf": field(member(fam["members"][0]["id"])["field"])["by_product"], "regs": listed.get(k, {}), "members": [{"name": x["name"], "n": x["n"]} for x in fam["members"]], "says": says}
    for k, maker in d["extra_numbers"].items():
        nos.setdefault(k, {"maker": maker, "company": d["companies"].get(k, ""), "hf": k in HEALTH_EXTRA, "regs": listed.get(k, {}), "members": [], "says": []})
    pairs = {s: {"name": ", ".join(names(p)), "both": p["both"], "now": p["now"]} for s, p in d["pairs"].items()}
    return '<script type="application/json" id="kin">' + json.dumps({"nos": nos, "pairs": pairs}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"


def checker(level=2):
    """번호 두 개를 넣는 칸. 안내 문구는 모두 여기 첫 HTML에 있고 app.js는 골라 보이기만 한다."""
    box = lambda s, t: f"""<div class="no {s}"><label for="no-{s}">{t}</label><input id="no-{s}" data-side="{s}" inputmode="numeric" autocomplete="off" placeholder="20…" aria-describedby="err-{s}"><div class="live" aria-hidden="true"></div><p class="err" id="err-{s}" role="alert"></p><p class="row pick" id="pick-{s}" hidden></p></div>"""
    side = lambda s, t, ph: f'<fieldset class="{s}"><legend>{t}</legend><label>이름<input name="n{s}" maxlength="20" placeholder="{ph}"></label><label>값(원)<input name="p{s}" inputmode="numeric" maxlength="9"></label><label><span class="amount">개수</span><input name="c{s}" inputmode="decimal" maxlength="9"></label></fieldset>'
    # 번호 칸에 name이 없고 단추가 꺼져 있어, app.js가 늦거나 안 와도 번호가 주소에 붙어 서버로 가지 않는다. app.js가 단추를 켠다
    return f"""<form class="check" id="check" novalidate>
<h{level}>지금 매대라면,<br>손에 든 둘을 맞대 보세요</h{level}>
<p>뒷면 작은 글씨 표에서 <b>품목보고번호</b>(영양제는 품목제조신고번호)를 찾아 <b>앞 11자리</b>를 넣습니다. <a href="{url('where/')}">사진으로 위치 보기</a></p>
{box('a', '왼손 제품의 번호')}{box('b', '오른손 제품의 번호')}
<p class="small">치는 동안 칸 아래에 같은 자리는 붉게, 갈라진 자리는 노랗게 나옵니다. 갈라지면 번호가 다른 것입니다. 회사까지 보려면 끝까지 치세요.</p>
<p class="row"><button type="submit" autocomplete="off" disabled>맞대기</button><button type="button" class="ghost" id="sample" autocomplete="off" disabled>예시 번호로 해 보기</button></p>
<p class="small" id="wait">맞대기를 준비하고 있습니다. 번호는 미리 넣어도 됩니다. 오래 걸리면 눈으로 견주세요. 앞 11자리가 모두 같으면 같은 곳에 올라 있는 제품입니다.</p>
<noscript><p class="banner">스크립트가 꺼져 있어 계산은 못 합니다. 눈으로 보셔도 됩니다. 앞 11자리가 모두 같으면 같은 곳에 올라 있는 제품입니다.</p></noscript>
</form>
<section class="result" id="result" aria-live="polite" hidden></section>
<form class="price" id="price" hidden novalidate>
<h3>값도 견줘 보기</h3>
<p>두 포장에 똑같이 적혀 있는 단위 하나를 고르고, 값과 양을 넣습니다.</p>
<fieldset class="units"><legend>무엇으로 견줄까요</legend><label><input type="radio" name="by" value="개" checked>개수</label><label><input type="radio" name="by" value="g">g</label><label><input type="radio" name="by" value="ml">ml</label></fieldset>
<div class="row which" id="which" hidden></div>
{side('a', '왼손', '예: 빨간 봉지')}{side('b', '오른손', '예: 노란 봉지')}
<p class="was" id="was" hidden></p>
<p class="unit" id="unit" role="status"></p>
<p class="small" id="over" role="status"></p>
<p class="row"><button type="button" id="keep">형제 수첩에 적기</button><button type="button" class="ghost" id="share">결과 보내기</button></p>
<p id="kept" role="status"></p>
</form>
<div id="msgs" hidden>
<p data-m="empty">번호를 넣어 주세요. 앞 11자리면 됩니다.</p>
<p data-m="short">11자리가 안 됩니다. 지금 {{n}}자리입니다. 뒷면 번호를 앞에서부터 그대로 넣으세요.</p>
<p data-m="barcode">바코드 숫자(880…)로 보입니다. 바코드로는 만든 곳을 알 수 없습니다. 뒷면 표의 ‘품목보고번호’를 찾아 주세요.</p>
<p data-m="year">이 번호는 보통 19나 20으로 시작합니다. 다른 줄의 번호가 아닌지 봐 주세요.</p>
<p data-m="two">번호가 두 개 들어왔습니다. 소비기한 옆 글자와 같은 쪽을 골라 주세요.</p>
<p data-m="long">숫자가 너무 깁니다. 지금 {{n}}자리입니다. 이 번호는 길어야 15자리입니다. 한 줄만 넣어 주세요.</p>
<p data-m="unknown">아직 자료에 없는 번호입니다. 틀린 번호라는 뜻은 아닙니다. 업소 이름은 식품안전나라에서 제품 이름으로 찾을 수 있습니다.</p>
<p data-m="price">값과 양은 0보다 큰 숫자로 넣어 주세요. 1kg은 1000g, 1L는 1000ml입니다.</p>
<p data-m="fix">값을 고친 뒤에 적을 수 있습니다.</p>
<p data-m="mixed">단위가 섞였습니다. 지금은 ‘{{by}}’로 견주는 중입니다. 양쪽 모두 {{by}} 숫자를 넣거나, 위에서 단위를 바꿔 주세요.</p>
<p data-m="near">{{no}}{{ro}} 시작하는 번호로 올라 있는 제품 가운데 AI가 권한 것들입니다. 내 손의 것이 어느 제품인지는 뒤 번호까지 넣어야 압니다.</p>
<p data-m="mine">{{who}}: AI가 이 이름의 제품을 소개한 말입니다.</p>
<p data-m="nosay">{{who}}: 이 제품을 소개한 AI 문장은 아직 자료에 없습니다.</p>
<div data-m="todo"><p class="now"><b>이제 이렇게 고르세요</b></p>{todo()}</div>
<div data-m="todo-health"><p class="now"><b>이제 이렇게 고르세요</b></p>{todo(health=True)}</div>
<p data-m="same">같은 제품입니다. 하나당 값과 소비기한만 견주면 됩니다.</p>
<p data-m="cousin">회사는 같습니다. 원재료명 앞쪽 다섯 가지와 하나당 값을 견주세요.</p>
<p data-m="cousin-health">회사는 같습니다. 기능성분의 하루 양과 하루치 값을 견주세요.</p>
<p data-m="apart">번호로는 다른 곳입니다. 제조업소 이름을 한 번 더 보고, 값과 원재료로 고르세요.</p>
<p data-m="apart-health">번호로는 다른 곳입니다. 제조업소 이름을 한 번 더 보고, 기능성분의 하루 양과 하루치 값으로 고르세요.</p>
<p data-m="maybe">번호는 다릅니다. 회사가 같은지는 아직 모릅니다. 두 포장의 제조업소 이름을 견줘 보고, 값과 원재료로 고르세요.</p>
<p data-m="which">같은 번호로 적어 둔 쌍이 있습니다. 같은 제품이면 고르세요. 아니면 이름을 새로 적습니다.</p>
<p data-m="over">수첩에 있는 쌍입니다. 새 값을 적으면 {{day}}에 적은 값은 지난번 값으로 남습니다.</p>
<p data-m="overblank">수첩에 있는 쌍입니다. 아직 적은 값은 없습니다.</p>
<p data-m="less">뒤 번호 없이 적어 둔 쌍이 있습니다. 같은 제품이면 고르세요. 적어 둔 값이 이어지고, 이번에 넣은 뒤 번호도 함께 남습니다.</p>
<p data-m="half">아직 적지 않았습니다. {{side}} {{what}} 비어 있습니다. 값과 양을 둘 다 넣어야 하나에 얼마인지 적을 수 있습니다.</p>
<p data-m="overday">오늘 이미 적은 쌍입니다. 새 값을 적으면 오늘 적은 값을 고칩니다.</p>
<p data-m="needname">뒤 번호가 없거나 두 번호가 같으면 이름으로 가립니다. 수첩에 적으려면 이름을 넣어 주세요.</p>
<p data-m="name">아직 적지 않았습니다. 이 칸에 이름을 넣어 주세요. 앞 11자리만으로는 어느 제품인지 가릴 수 없습니다.</p>
<p data-m="samename">아직 적지 않았습니다. 번호도 이름도 같습니다. 두 이름을 서로 다르게 적어 주세요.</p>
<p data-m="full">수첩이 가득 찼습니다. 수첩에서 안 보는 쌍을 지운 뒤 적어 주세요.</p>
<p data-m="honest">{HONEST}</p>
<a data-m="food" href="{FOOD_VIEW}">식품안전나라에서 찾기</a>
</div>"""


def week_strip(f):
    """주마다 형제가 함께 나온 답 수. 네모 하나가 답 한 편."""
    cols = "".join(f'<li><span class="bar" aria-hidden="true">{"<i class=on></i>" * w["sib"]}{"<i></i>" * (w["n"] - w["sib"])}</span><b>{cell(f"fields.{f["id"]}.by_week.{k}.sib")}편</b><span>{int(k[5:7])}/{int(k[8:])}</span></li>' for k, w in f["by_week"].items())
    return f'<ol class="strip" aria-label="측정 주마다 형제가 함께 나온 답 수">{cols}</ol><p class="small">네모 하나가 AI 답 한 편, 붉은 네모가 형제를 함께 권한 답입니다. 2026-12-06 측정 주부터 답한 AI가 줄어 앞뒤 주를 바로 견줄 수는 없습니다.</p>'


def pair_line(s):
    p = load()["pairs"][s]
    a, b = names(p)
    key = f'<b class="num">{p["key"]}</b>' if is_number(p) else f'<b>{e(p["maker"])}</b>'
    return f'<li class="pairline"><a href="{pair_url(s)}"><span class="a">{e(a)}</span><span class="b">{e(b)}</span></a><p>{key} · {f"한 답에 함께: 지금까지 {cell(f"pairs.{s}.both")}편, 이번 주 {cell(f"pairs.{s}.now")}편" if p["both"] else "한 답에 함께 나온 적 없음"} · {gr_q(p["quote_a"]["q"], "GenRank 원문")}</p></li>'


def headline(f):
    i = f["id"]
    number = f["rule"] == "number"
    what = "같은 번호로 올라 있는" if number else "제조업자가 같은 회사로 적혀 있는"
    more = f'({f["pack"]}에 따라 번호가 다를 수 있는 이름 포함). 맛 이름이 같은 다른 등록까지 보면, 두 제품 모두 번호가 하나뿐인 답은 <b>{cell(f"fields.{i}.sole")}편</b>입니다. 그래서 내 {f["pack"]}의 번호를 봐야 합니다.' if number and not f["by_product"] else "."
    return f'{e(josa(f["name"], "을를"))} 추천한 AI 답 {cell(f"fields.{i}.n")}편 중 <b>{cell(f"fields.{i}.sib")}편</b>이 {what} 두 제품을 서로 다른 선택지로 권했습니다{more} 같다고 말한 답은 <b>{cell(f"fields.{i}.said")}편</b>입니다.'


def product_note(f):
    """건강기능식품은 제품까지 말한 답만 센다는 말과, 그래서 뺀 답의 수."""
    if not f["by_product"]:
        return ""
    i = f["id"]
    return f'<p class="twin"><b>상표가 아니라 제품으로 셌습니다.</b> 같은 상표도 제품마다 만든 곳이 다릅니다. 상표만 말해 제품을 특정할 수 없는 이름이 있던 답은 {cell(f"fields.{i}.brand_only")}편, 제품 이름은 있지만 등록 기록과 아직 잇지 못한 이름이 있던 답은 {cell(f"fields.{i}.unlinked")}편입니다. 이런 이름은 형제로 세지 않았습니다.</p>'


def htfs_note():
    """공공데이터포털에서 받은 자료가 있을 때만 그 말을 한다."""
    h = load()["htfs"]
    if not h["n"]:
        return ""
    return f'<li><b>공공데이터.</b> <a href="https://www.data.go.kr/data/15056760/openapi.do">식약처 건강기능식품정보</a>에서 AI 답에 나온 상표의 등록 제품 {cell("htfs.n")}개를 받아(받은 날 {h["fetched"]}) 손으로 적은 건강기능식품 번호 {cell("htfs.rows")}개와 맞댔고, {cell("htfs.same")}개가 이름과 번호까지 같았습니다.</li>'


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


def build_market():
    d, li = load(), []
    for i, r in enumerate(d["real"]):
        n = f'이 상표를 추천한 AI 답 {cell(f"real.{i}.n")}편' if r["member"] else f'이 제품을 추천한 AI 답 {cell(f"real.{i}.n")}편. 번호 읽는 법을 보이려고 넣었습니다'
        n += '. 사진 속 봉지는 소비기한 옆 글자가 F2여서 붉은 테두리가 F2 번호에 있습니다' if r["bag"] else ''
        rows = reading(r["no"], r["tail"], r["maker"], r["match"][0])
        if r["also"]:
            rows += reading(r["also"]["no"], r["also"]["tail"], r["also"]["maker"], r["match"][1])
        li.append(f"""<li><h2>{e(r['name'])}</h2><div class="look"><figure>{photo(r['front'], r['name'] + ' 앞면 사진')}</figure>
<div>{crop(r)}<table class="read"><tbody>{rows}<tr><th scope="row">파는 곳</th><td>{e(r['seller'])}<span>{r['kind']}</span></td></tr></tbody></table><p class="small">{n}</p></div></div></li>""")
    body = f"""<section class="paper lead"><h1 class="t2">마트에서 직접 뒤집어 봤습니다</h1>
<p class="big">국물 제품 {cell('totals.real')}가지의 앞면과 뒷면을 {SHOT}했습니다. 앞 11자리가 같은 제품끼리는 포장에 적힌 만든 곳도 같았습니다.</p>
<p>{cell('totals.real_matched')}가지는 식품안전나라에서 조회한 같은 업소의 번호와도 앞 11자리가 같았습니다. 번호 전체 길이는 13자리에서 15자리로 제품마다 다릅니다.</p>
<ul class="market">{''.join(li)}</ul>
<p class="honest">{HONEST}</p><p><a class="btn" href="{url('check/')}">내 손에 든 둘 맞대기</a></p></section>
<section class="paper"><h2>같은 상표, 다른 곳</h2>{same_brand()}</section>"""
    page("market/", f"국물 제품 {d['totals']['real']}가지의 뒷면 번호를 직접 읽은 기록 | {NAME}", f"샘표 연두링, 청정원 맛선생, 백설 1분링 등 {d['totals']['real']}가지의 앞뒤 사진과 품목보고번호, 만든 곳을 식품안전나라 조회 기록과 맞댄 표.", body, og="og/market.png")


def same_brand():
    """같은 상표인데 만든 곳이 다른 실물 한 쌍."""
    d = load()
    return f"""<div class="duo"><figure>{photo('matseon-hwangtae.webp', '청정원 맛선생 국물내기 한알 황태 앞면 사진')}<figcaption><b>맛선생 한알</b> <b class="num">20240683424</b> (주)선제</figcaption></figure><figure>{photo('matseon-teabag.webp', '청정원 맛선생 멸치국물내기 티백 앞면 사진')}<figcaption><b>맛선생 티백</b> <b class="num">19800347002</b> 대상 기흥공장</figcaption></figure></div>
<p>상표가 같아도 만든 곳은 다를 수 있습니다. AI가 추천한 것은 한알 쪽(답 {cell('members.matseon.n')}편)이고, 티백을 추천한 답은 {cell('real.3.n')}편입니다. 티백은 파는 회사인 대상이 제 공장에서 만들고, 한알은 (주)선제가 만듭니다. 백설 1분링은 포장에 파는 회사가 만든 곳으로 적혀 있습니다(<b class="num">19910144038</b>). 사진 {SHOT}.</p>"""


def contrast():
    """한 답 안에서 한쪽은 균형 최고, 한쪽은 비싼 편으로 소개된 형제 한 쌍. 인용, 견준 제품, 번호가 모두 같은 제품을 가리킨다."""
    p = next(p for p in load()["pairs"].values() if (p["a"], p["b"]) == ("yondu", "haetong"))
    return f"""<div class="quotes"><blockquote class="a"><p>“{e(p['quote_a']['text'])}”</p></blockquote><blockquote class="b"><p>“{e(p['quote_b']['text'])}”</p></blockquote></div>
<p>{e(p['quote_a']['ai'])}, 측정 주 {p['quote_a']['week']}, 한 답 안의 두 줄입니다. 두 제품 모두 번호가 <b class="num">{p['key']}</b>로 시작합니다. {gr_q(p['quote_a']['q'], 'GenRank 원문')}</p>
{match_rows(p)}
<p>값은 AI가 그 주에 적은 것이라 지금 값과 다를 수 있습니다. AI의 소개가 잘못됐다는 뜻도 아닙니다. 배합이 다르면 맛도 값도 다릅니다. <a href="{pair_url(p['slug'])}">이 쌍 맞대기</a></p>"""


def versus():
    """생수와 코인육수를 나란히. 숫자는 모두 자료에서 온다."""
    return f'생수를 추천한 답은 {cell("fields.water.n")}편 중 <b>{cell("fields.water.same_all")}편</b>이 같은 수원지나 같은 공장 이야기를 꺼냈습니다. 코인육수를 추천한 답은 {cell("fields.coin.n")}편 중 {cell("fields.coin.sib")}편이 같은 번호로 올라 있는 둘을 권했고, 같은 곳이라고 말한 답은 <b>{cell("fields.coin.said")}편</b>입니다.'


def others_said():
    """생수 말고 센 분야에서 같은 말이 몇 편 나왔는지."""
    fs = [field(i) for i in ("coin", "collagen", "probiotics", "sunscreen")]
    if not any(f["same_all"] for f in fs):
        return f'같은 낱말로 셌을 때 코인육수, 콜라겐, 유산균, 선크림은 모두 {cell("fields.coin.same_all")}편이었습니다.'
    return "같은 낱말로 셌을 때 " + ", ".join(f'{e(josa(f["name"], "은는"))} {cell(f"fields.{f["id"]}.same_all")}편' for f in fs) + "이었습니다."


def build_index():
    d = load()
    coin, now = d["fields"]["coin"], d["now"]
    first = next(p for p in d["pairs"].values() if (p["a"], p["b"]) == ("yondu", "haetong"))
    faces = {f["id"]: (first["slug"] if f["id"] == "coin" else f["pairs"][0]) for f in d["fields"].values() if f["pairs"]}
    faces = dict(sorted(faces.items(), key=lambda x: x[0] == "probiotics"))  # 함께 나온 답이 없는 유산균은 맨 뒤
    chips = "".join(f'<li><a href="{field_url(field(i))}" data-stage="{e(s)}"{" aria-current=true" if i == "coin" else ""}>{e(field(i)["name"].replace("먹는 ", ""))}</a></li>' for i, s in faces.items())
    spare = "".join(f'<template data-for="{e(s)}">{stage(d["pairs"][s])}</template>' for s in faces.values())
    pairs = "".join(pair_line(s) for s in now["pairs"])
    left = f'<p>지난주에는 있었고 이번 주에는 빠진 쌍: {", ".join(f"""<a href="{pair_url(s)}">{e(" × ".join(names(d["pairs"][s])))}</a>""" for s in now["left"])}</p>' if now["left"] else ""
    fresh = f'<p><b>새로 나타난 쌍:</b> {", ".join(e(" × ".join(names(d["pairs"][s]))) for s in now["fresh"])}</p>' if now["fresh"] else ""
    rows = "".join(f'<li><a href="{field_url(f)}">{e(f["name"])}</a><span>{f"답 {cell(f"fields.{f["id"]}.n")}편 중 형제 {cell(f"fields.{f["id"]}.sib")}편" if f["rule"] != "none" else f"답 {cell("fields.water.n")}편 중 AI가 이야기를 꺼냄 {cell("fields.water.same_all")}편"}</span></li>' for f in d["fields"].values())
    body = f"""<div class="hero">
<h1>AI가 따로 권한 둘, <br>사기 전에 맞대 보세요</h1>
<div id="again" class="againbox" hidden></div>
<div id="stage-box">{stage(first)}</div>
<p class="plain">출생의 비밀이라 불렀지만 숨긴 것이 아니라 뒷면에 적혀 있습니다. 봉지 그림은 직접 그렸고, 값은 AI가 그 주에 적은 것입니다. 이 두 제품은 실물이 아니라 등록 기록으로 견줬습니다.</p>
<h2 class="other">다른 분야도 맞대 보기</h2>
<ul class="chips" id="chips">{chips}</ul>
{spare}
</div>
<section class="paper fact"><h2>답 {cell('fields.coin.n')}편 중 {cell('fields.coin.sib')}편이 형제를 함께 권했습니다</h2>
<p class="big">{headline(coin)}</p>
<p class="versus">{versus()}</p>
<p>{basis(coin)}. {gr_q(coin['questions'][0], '“' + e(d['questions'][coin['questions'][0]]['text']) + '” 원문 보기')}</p></section>
<section class="paper" id="mine">{checker()}</section>
<section class="paper" id="back"><h2>장 볼 때마다 다시 여세요</h2>
<ul class="why"><li><b>매대 앞에서:</b> <a href="{url('note/')}">수첩</a>에 적어 둔 지난 값과 오늘 값을 견줍니다. 올랐는지 내렸는지 바로 나옵니다.</li>
<li><b>새 측정 주가 나왔을 때:</b> AI가 이번 주에 함께 권한 형제가 바로 아래에 새로 나옵니다.</li>
<li><b>담아 둔 쌍이 달라졌을 때:</b> 다시 열면 맨 위에 무엇이 달라졌는지 나옵니다.</li></ul>
<h3>{d['latest_week']} 측정 주에 함께 불린 형제</h3>
{fresh}<ul class="pairs">{pairs}</ul>{left}</section>
<section class="paper"><h2>마트에서 뒤집어 본 실물</h2>
<p>샘표 연두링 한우와 야채 봉지입니다. 한 이름이 두 곳에 올라 있어 번호도 둘입니다.</p>
{f2_steps()}
<p>같은 이름의 봉지도 F1에서 나왔으면 F1 번호를 봅니다. 그래서 이름이 아니라 내 봉지의 번호를 맞대야 합니다. {SHOT}. <a href="{url('market/')}">국물 제품 {cell('totals.real')}가지의 사진과 번호</a></p></section>
<section class="paper" id="fields"><h2>분야별 형제</h2><ul class="fields">{rows}</ul></section>
{kin_data()}"""
    page("", f"{NAME}: AI가 따로 권한 두 제품, 뒷면 번호를 맞대 보니 형제", f"양손에 든 두 봉지, 고르기 직전에 뒷면 번호를 맞대 봅니다. 코인육수를 추천한 AI 답 {coin['n']}편 중 {coin['sib']}편이 같은 번호로 올라 있는 두 제품을 서로 다른 선택지로 권했고, 같다고 말한 답은 {coin['said']}편입니다.", body, cls="home")


def build_check():
    page("check/", f"내 손에 든 두 제품, 형제인지 맞대기 | {NAME}", "식품과 건강기능식품 뒷면의 품목보고번호 앞 11자리를 두 개 넣으면 같은 곳에 올라 있는 제품인지 바로 나옵니다. 알당·g당 값도 견주고 형제 수첩에 적어 둡니다.",
         f'<section class="paper lead">{checker(1)}</section>{kin_data()}', og="og/check.png")


def build_note():
    body = f"""<section class="paper cert lead"><h1 class="doc">형제 수첩</h1>
<p>맞대 본 쌍과 값, 담아 둔 쌍이 이 브라우저에만 쌓입니다. 다음 장날 새 값을 적으면 지난번보다 올랐는지 나옵니다.</p>
<div id="changes" class="againbox" hidden></div>
<div id="watching"></div>
<div id="book"><p class="empty">아직 적은 쌍이 없습니다. 매대에서 두 제품의 번호를 맞대고 [형제 수첩에 적기]를 누르면 여기에 쌓입니다. 쌍 쪽의 [이 쌍 담아 두기]도 여기로 옵니다.</p></div>
<p class="row"><a class="btn" href="{url('check/')}">새로 맞대기</a><button type="button" class="ghost" id="book-share" hidden>수첩 보내기</button></p>
<div class="wipe" id="wipe" hidden><button type="button" class="ghost" id="wipe-ask">수첩 모두 지우기</button><div id="wipe-sure" hidden><p><b>적어 둔 쌍과 값이 모두 사라집니다.</b></p><p class="row"><button type="button" id="wipe-yes">지우기</button><button type="button" class="ghost" id="wipe-no">그만두기</button></p></div></div>
<noscript><p class="banner">스크립트가 꺼져 있어 수첩을 열 수 없습니다.</p></noscript></section>{kin_data()}"""
    page("note/", f"내 형제 수첩 | {NAME}", "맞대 본 두 제품과 그때의 알당·g당 값을 이 브라우저에만 적어 두는 수첩입니다.", body, og="og/note.png", index=False)


def build_where():
    body = f"""<section class="paper lead"><h1 class="t2">번호는 뒷면 표의 이 줄에 있습니다</h1>
<p>포장을 뒤집어 작은 글씨 표를 찾습니다. 줄 이름은 제품마다 조금씩 다릅니다.</p>
<div class="wheres">
<figure>{where_svg('food')}<figcaption><b>국물, 과자, 즉석식품</b> ‘품목보고번호’ 또는 ‘품목제조보고번호’ 줄. 앞 11자리가 만든 곳, 뒤가 제품의 번호입니다.</figcaption></figure>
<figure>{where_svg('health')}<figcaption><b>콜라겐, 유산균 같은 건강기능식품</b> ‘품목제조신고번호’ 줄. 역시 앞 11자리만 봅니다.</figcaption></figure>
<figure id="cosmetic">{where_svg('cosmetic')}<figcaption><b>선크림 같은 화장품</b> 번호가 없습니다. ‘화장품제조업자’ 옆 회사 이름을 봅니다.</figcaption></figure>
</div></section>
<section class="paper"><h2>실물 {cell('totals.real')}가지로 읽어 보기</h2>
<div class="steps">{''.join(proof_of(r) for r in load()['real'][2:5])}</div>
<p>번호 전체 길이는 13자리에서 15자리로 저마다 달라도, 앞 11자리는 만든 곳마다 같았습니다. <a href="{url('market/')}">사진과 번호 모두 보기</a></p></section>
<section class="paper" id="f2"><h2>번호가 두 개 찍혀 있으면 소비기한 옆을 보세요</h2>
{f2_steps()}
<div class="steps"><figure>{photo('maker-yondu-hanu.webp', '제조업소 줄. F1 빅마마씨푸드(주)F1, F2 빅마마씨푸드(주)F2, 유통전문판매업소 샘표식품주식회사')}<figcaption>3. 제조업소 줄에 F1과 F2가 어디인지 나옵니다.</figcaption></figure></div>
<p>사진은 샘표 연두링 한우와 야채, {SHOT}.</p></section>
<section class="paper"><h2>같은 상표, 다른 곳</h2>{same_brand()}
<h2>번호가 안 보이면</h2>
<ul><li>수입 제품과 생수에는 이 번호가 없거나 체계가 다릅니다. 생수는 ‘수원지’와 ‘제조원’ 줄을 보세요.</li><li>880으로 시작하는 13자리는 바코드입니다. 만든 곳을 알려 주지 않습니다.</li><li>뜯어서 버렸다면 식품안전나라에서 제품 이름으로 찾을 수 있습니다. <a href="{FOOD_VIEW}">식품 찾기</a> · <a href="{HF_VIEW}">건강기능식품 찾기</a></li></ul>
<p><a class="btn" href="{url('check/')}">번호 두 개 맞대기</a></p></section>"""
    page("where/", f"품목보고번호 앞 11자리는 뒷면 어디에 있나 | {NAME}", "식품의 품목보고번호, 건강기능식품의 품목제조신고번호, 화장품제조업자가 포장 뒷면 어디에 적혀 있는지 직접 찍은 사진과 그린 그림으로 봅니다. 번호가 F1, F2 두 개일 때 읽는 법도 있습니다.", body, og="og/where.png")


def said_n(fam, i):
    """그 번호에 올라 있는 제품을 말한 답의 수. 상표만 말했을 뿐 제품까지 말한 답이 없으면 그렇게 적는다."""
    return f'AI 답 {cell(f"families.{fam["key"]}.members.{i}.n")}편' if fam["members"][i]["n"] else "AI는 상표만 말함"


def cert_rows(f):
    """분야 안의 가족 표. 번호(또는 회사)마다 한 칸, 형제가 많은 차례."""
    d, out = load(), []
    here = lambda fam: [m for m in fam["members"] if member(m["id"])["field"] == f["id"]]
    fams = sorted((x for x in d["families"].values() if here(x)), key=lambda x: (-len({member(m["id"])["brand"] for m in here(x)}), x["key"]))
    for fam in fams:
        kids = here(fam)
        li = "".join(f'<li><b>{e(k["name"])}</b> <span>{said_n(fam, fam["members"].index(k))} · {gr_entity(k["gr"], k["name"])}</span></li>' for k in kids)
        kin = len({member(k["id"])["brand"] for k in kids}) > 1
        out.append(f'<tr{" class=kin" if kin else ""}><th scope="row"><a class="num" href="{family_url(fam["key"])}">{e(fam["key"])}</a><span>{e(fam["maker"])}</span></th><td><ul>{li}</ul></td></tr>')
    return "".join(out)


def pending_list(items):
    return "".join(f'<li><b>{e(x["names"])}</b><p>{e(x["why"])} <span class="small">필요한 것: {e(x["need"])}</span></p></li>' for x in items)


def build_field(f):
    d, i = load(), f["id"]
    qs = "".join(f'<li><a href="{q_url(q)}">“{e(d["questions"][q]["text"])}”</a> <span class="small">답 {cell(f"questions.{q}.n")}편 · {gr_q(q, "GenRank 원문")}</span></li>' for q in f["questions"])
    crumb = f'<p class="crumb"><a href="{url()}#fields">분야별 형제</a></p>'
    if i == "water":
        body = f"""<article class="paper lead">{crumb}<h1 class="t2">생수에서는 AI가 같은 수원지 이야기를 꺼냈습니다</h1>
<p class="big">생수를 추천한 AI 답 {cell('fields.water.n')}편 중 <b>{cell('fields.water.same_all')}편</b>이 “같은 수원지”나 “같은 공장” 이야기를 꺼냈고, {cell('fields.water.source_all')}편이 수원지나 제조원 이야기를 했습니다. 답에 나온 낱말로 센 값입니다.</p>
<p>어느 상표끼리 같은지는 말하지 않고 라벨에서 확인하라고만 한 답도 여기 들어 있습니다.</p><p>{basis(f)}. {others_said()} AI가 못 하는 말은 아닙니다. 우리가 센 다섯 분야에서는 생수에서만 나왔습니다.</p>
<h2>병에서 볼 곳</h2><p>{e(f['where'])}. 생수는 한 상표를 여러 곳이 나눠 담기도 해서, 병을 보기 전에는 형제라고 말하지 않습니다. 그래서 여기에는 쌍을 싣지 않았습니다.</p>
<h2>AI에게 물은 말</h2><ul class="qs">{qs}</ul></article>"""
        page(f"f/{f['slug']}/", f"생수, 같은 수원지라고 AI가 말한 답 {f['same_all']}편 | {NAME}", f"생수를 추천한 AI 답 {f['n']}편 중 {f['same_all']}편은 같은 수원지나 같은 공장 이야기를 꺼냈습니다. 코인육수와 콜라겐, 유산균, 선크림에서는 {d['fields']['coin']['same_all']}편이었습니다.", body, og=f"og/f/{f['slug']}.png")
        return
    more = ""
    if i == "coin":
        c = d["cousins"][0]
        more = f'<h2>번호는 다른데 회사가 같은 사이</h2><p>{e(josa(member(c["a"])["name"], "과와"))} {e(josa(member(c["b"])["name"], "은는"))} 둘 다 놀이터컴퍼니에 올라 있지만 번호가 둘로 나뉩니다(<b class="num">20210352084</b>, <b class="num">20250565377</b>). 사촌쯤 됩니다. AI가 둘을 함께 권한 답은 {cell("cousins.0.both")}편입니다. 번호가 다르다고 곧 남남은 아닙니다.</p><h2>같은 상표, 다른 곳</h2>{same_brand()}'
    pend = [x for x in d["pending"] if x["field"] == i]
    fact = headline(f) if f["sib"] else f'{e(josa(f["name"], "을를"))} 추천한 AI 답 {cell(f"fields.{i}.n")}편에서 형제가 한 답에 함께 나온 것은 {cell(f"fields.{i}.sib")}편입니다. AI는 둘을 저마다 따로 권했습니다.'
    lead = next((s for s in f["pairs"] if d["pairs"][s]["a"] == "yondu"), f["pairs"][0])
    body = f"""<article class="paper cert lead">{crumb}<h1 class="doc">{e(f['name'])} 가족관계</h1>
<p class="big">{fact}</p><p>{basis(f)}</p>{product_note(f)}
<table class="kins"><caption>{'번호 앞 11자리' if f['rule'] == 'number' else '화장품제조업자'}로 묶은 AI 추천 제품</caption><tbody>{cert_rows(f)}</tbody></table>
<p class="honest">{HONEST}</p></article>
<section class="paper"><h2>맞대 볼 쌍 {cell(f'fields.{i}.pair_count')}개</h2><ul class="pairs">{''.join(pair_line(s) for s in f['pairs'])}</ul></section>
{stage(d['pairs'][lead])}
<section class="paper"><h2>주마다 몇 편이었나</h2>{week_strip(f)}{more}
<h2>포장에서 볼 곳</h2><p>{e(f['where'])}. <a href="{url('where/')}{'' if f['rule'] == 'number' else '#cosmetic'}">사진과 그림으로 보기</a></p>
<h2>AI에게 물은 말</h2><ul class="qs">{qs}</ul>
{f'<h2>아직 확인 중</h2><p>근거가 모자라 형제라고 하지 않았고 숫자에도 넣지 않았습니다.</p><ul class="pend">{pending_list(pend)}</ul>' if pend else ''}</section>"""
    page(f"f/{f['slug']}/", f"{f['name']} 형제 {f['pair_count']}쌍: AI가 권한 제품을 만든 곳으로 묶기 | {NAME}", f"AI가 추천한 {josa(f['name'], '을를')} {'뒷면 번호 앞 11자리' if f['rule'] == 'number' else '화장품제조업자'}로 묶었습니다. 답 {f['n']}편 중 {f['sib']}편이 형제를 함께 권했습니다.", body, og=f"og/f/{f['slug']}.png")


def build_pair(p):
    f, s = field(p["field"]), p["slug"]
    a, b = names(p)
    ma, mb = member(p["a"]), member(p["b"])
    rows = "".join(f'<tr><th scope="row">{r["week"]}<span>{e(r["ai"])}</span></th><td>{e(r["a"]["name"])} <span class="small">{cell(f"pairs.{s}.rows.{i}.a.rank")}번째</span></td><td>{e(r["b"]["name"])} <span class="small">{cell(f"pairs.{s}.rows.{i}.b.rank")}번째</span></td><td>{gr_q(r["q"], "원문")}</td></tr>' for i, r in enumerate(p["rows"]))
    base = f'{basis(f)} {cell(f"fields.{f["id"]}.n")}편에서 셌습니다.'
    answers = f"""<h2>둘을 함께 권한 답 {cell(f'pairs.{s}.both')}편</h2><p>{base} 몇 번째는 그 답 안에서 이름이 나온 차례이고 품질 순위가 아닙니다.</p>
<div class="scroll" tabindex="0" role="region" aria-label="함께 권한 답 표"><table class="answers"><thead><tr><th>측정 주와 AI</th><th>{e(a)}</th><th>{e(b)}</th><th>GenRank</th></tr></thead><tbody>{rows}</tbody></table></div>""" if p["rows"] else f"<h2>한 답에 함께 나온 적은 없습니다</h2><p>{base} {e(josa(a, '은는'))} {cell(f'members.{p["a"]}.n')}편, {e(josa(b, '은는'))} {cell(f'members.{p["b"]}.n')}편에 따로 나왔습니다.</p>"

    def reg(m):
        out = ""
        for r in m["regs"]:
            src = r["source"] or url("market/")
            note = f'<span>{r["checked"]}{". " + e(r["note"]) if r.get("note") else ""}</span>'
            no = f'<b class="num">{r["no"]}</b> {r["tail"]}' if r["no"] else ""
            named = "등록 이름" if r["no"] else "상품고시의 이름"
            out += f'<tr{" class=kin" if (r["no"] or p["key"]) == p["key"] else ""}><th scope="row">{e(r["label"])}<span>{named}: {e(r["reg_name"])}</span></th><td>{no}<span>{e(r["maker"])}</span></td><td><a href="{e(src)}">{LEVEL[r["level"]]}</a>{note}</td></tr>'
        return out
    who = "".join(f'<li><b>{e(m["name"])}</b>: 파는 쪽 {e(m["seller"]) if m["seller"] else "확인 중"}{f" <span class=small>({e(m["seller_note"])})</span>" if m["seller_note"] else ""} · {gr_entity(m["gr"], m["name"])}</li>' for m in (ma, mb))
    homes = "".join(f"<li>{x}</li>" for x in two_homes(p)) if is_number(p) else ""
    others = [x for x in f["pairs"] if x != s]
    body = f"""<div class="hero"><p class="crumb"><a href="{field_url(f)}">{e(f['name'])} 가족관계</a></p><h1 class="t2">{e(josa(a, '과와'))} {e(b)}</h1>{stage(p, more=False)}</div>
<section class="paper">{answers}</section>
<section class="paper"><h2>무엇으로 확인했나</h2>
<div class="scroll" tabindex="0" role="region" aria-label="등록 기록 표"><table class="regs"><thead><tr><th>제품</th><th>{'번호와 업소' if is_number(p) else '제조업자'}</th><th>근거</th></tr></thead><tbody>{reg(ma)}{reg(mb)}</tbody></table></div>
<ul class="who">{who}</ul>
{f'<h3>{f["pack"]}마다 다를 수 있는 까닭</h3><ul>{homes}</ul>' if homes else ''}
<p><a href="{family_url(p['key'])}">{'이 번호' if is_number(p) else '이 회사'}에 딸린 AI 추천 제품 모두 보기</a></p></section>
<section class="paper"><h2>형제라고 흠은 아닙니다</h2>
<p>잘 만드는 곳에 여러 브랜드가 맡기는 것은 흔한 일이고, 숨긴 것도 아니라 포장 뒷면에 적혀 있습니다. 다만 AI의 소개에는 그 말이 없으니 고를 때 직접 봅니다. {f'같은 이름도 다른 곳에서 만들 수 있으니 <a href="{url("check/")}">내 {f["pack"]}의 번호</a>를 보세요.' if is_number(p) else f'상자의 화장품제조업자 줄이 <a href="{url("where/")}#cosmetic">어디 있는지 보기</a>'}</p>
{f'<h2>{e(f["name"])}의 다른 형제</h2><ul class="pairs">{"".join(pair_line(x) for x in others)}</ul>' if others else ''}</section>"""
    what = f"번호 앞 11자리가 {ro(p['key'])}" if is_number(p) else f"화장품제조업자가 {ro(p['maker'])}"
    count = f"AI가 둘을 한 답에서 함께 권한 것은 {p['both']}편, 같다고 말한 답은 {p['said']}편." if p["both"] else "AI는 둘을 저마다 따로 권했습니다."
    page(f"pair/{s}/", f"{josa(a, '과와')} {b}, {'번호 앞 11자리가 같습니다' if is_number(p) else '제조업자가 같은 회사로 적혀 있습니다'} | {NAME}", f"{josa(a, '과와')} {b}: {what} 같습니다. {count} {"등록 이름과 출처, 포장마다 다를 수 있는 까닭까지." if homes else "등록 이름과 출처까지." if is_number(p) else "제품마다 상품고시의 출처까지."}", body, og=f"og/pair/{s}.png")


def look_first(f, key=""):
    """그 분야에서 손에 든 것을 볼 다음 자리. 번호가 없는 분야에서는 번호 칸으로 보내지 않는다."""
    if f["rule"] == "number":
        return f'<a class="btn" href="{url("check/")}#a={key}">이 번호와 맞대기</a>' if key else f'<a class="btn" href="{url("check/")}">내 손에 든 둘 맞대기</a>'
    if f["rule"] == "company":
        return f'<a class="btn" href="{url("where/")}#cosmetic">상자에서 제조업자 줄 찾기</a>'
    return f'{e(f["where"])}을 봅니다. <a href="{field_url(f)}">생수에서 볼 곳</a>'


def build_question(q):
    d, f, s = load(), field(q["field"]), q["slug"]
    li = []
    for i, t in enumerate(q["top"]):
        made = f'<a href="{family_url(t["place"])}">{e(d["families"][t["place"]]["maker"])}</a>' if t["place"] else ""
        if t["member"]:
            keys = [k for k, fam in d["families"].items() if t["member"] in [x["id"] for x in fam["members"]]]
            made = "<br>".join(f'<a href="{family_url(k)}">{e(d["families"][k]["maker"])}</a>' for k in keys)  # 두 곳에 올라 있으면 둘 다
        li.append(f'<tr{" class=kin" if made else ""}><th scope="row">{e(t["name"])}<span>{gr_entity(t["slug"], t["name"])}</span></th><td>{cell(f"questions.{s}.top.{i}.n")}편</td><td>{made or "아직 모름"}</td></tr>')
    kin = f'이 질문의 답 {cell(f"questions.{s}.n")}편 중 <b>{cell(f"questions.{s}.sib")}편</b>이 형제를 함께 권했습니다.' if f["rule"] != "none" else f'이 질문의 답은 {cell(f"questions.{s}.n")}편입니다. 생수는 <a href="{field_url(f)}">AI가 같은 수원지 이야기를 꺼낸 분야</a>라 따로 다룹니다.'
    body = f"""<article class="paper lead"><p class="crumb"><a href="{field_url(f)}">{e(f['name'])}</a></p><h1 class="t2">“{e(q['text'])}”</h1>
<p class="big">{kin}</p>
<p>{q['weeks'][0]} ~ {q['weeks'][-1]}, {cell(f'questions.{s}.week_count')}주 동안 AI {cell(f'questions.{s}.ais')}종에게 물었습니다. {gr_q(s)}</p>
<h2>AI가 꺼낸 이름과 만든 곳</h2><p>이름 {cell(f'questions.{s}.names')}가지 가운데 만든 곳을 확인한 것은 {cell(f'questions.{s}.known')}가지입니다. 많이 나온 차례로 앞쪽만 적습니다. 나온 횟수는 품질 순위가 아닙니다. 만든 곳이 둘이면 {f["pack"]}마다 다를 수 있습니다.{" 상표만 말한 답도 여기서는 셉니다. 분야 쪽은 제품 이름까지 말한 답만 세어 수가 더 적을 수 있습니다." if f["by_product"] else ""}</p>
<table class="names"><thead><tr><th>이름</th><th>나온 답</th><th>만든 곳</th></tr></thead><tbody>{''.join(li)}</tbody></table>
<p class="honest">{HONEST}</p>
<p>{look_first(f)}</p></article>"""
    page(f"q/{s}/", f"“{q['text']}”에 AI가 꺼낸 제품과 만든 곳 | {NAME}", f"“{q['text']}” AI 답 {q['n']}편에 나온 이름 {q['names']}가지와, 지금까지 확인한 만든 곳.", body, og=f"og/q/{s}.png")


def build_family(fam):
    d, key = load(), fam["key"]
    rows = "".join(f'<tr><th scope="row">{e(m["name"])}<span>{e(", ".join(m["labels"]))}</span></th><td class="keep">{e(field(member(m["id"])["field"])["name"])}</td><td>{said_n(fam, i)}<span>{gr_entity(m["gr"], m["name"])}</span></td></tr>' for i, m in enumerate(fam["members"]))
    pairs = [s for s, p in d["pairs"].items() if p["key"] == key]
    kin = [k for k, c in d["companies"].items() if fam["company"] and c == fam["company"] and k != key]
    links = ", ".join(f'<a class="num" href="{family_url(k)}">{k}</a>' if k in d["families"] else f'<b class="num">{k}</b>' for k in kin)
    alone = fam["size"] == 1
    real = "".join(proof_of(r, key) for r in d["real"] if key in (r["no"], (r["also"] or {}).get("no")))
    body = f"""<article class="paper cert lead"><h1 class="doc">가족관계</h1>
<dl class="head"><dt>{'번호 앞 11자리' if fam['number'] else '화장품제조업자'}</dt><dd class="num">{e(key)}</dd><dt>등록된 이름</dt><dd>{e(fam['maker'])}</dd></dl>
<table class="names"><caption>AI가 추천한 제품 가운데 여기에 올라 있는 것</caption><tbody>{rows}</tbody></table>
<p>{'아직 다른 상표의 형제를 찾지 못했습니다. 이 번호로 시작하는 다른 제품을 보시면 맞대 보세요.' if alone else f'서로 다른 상표 {cell(f"families.{key}.size")}개가 여기에 올라 있습니다.'}</p>
{f'<p>같은 회사의 다른 번호: {links}</p>' if links else ''}{f'<div class="steps">{real}</div>' if real else ''}
<p class="honest">{HONEST}{'' if fam['number'] else ' 화장품은 회사 이름까지만 적혀 있어 어느 공장인지는 알 수 없습니다.'}</p>
<p class="small">출처: <a href="{e(fam['source'])}">{'식품안전나라 공개 조회 화면' if fam['number'] else '판매 페이지 상품고시'}</a>, 2026-12-24 확인. {'등록이 남아 있다고 지금도 여기서 만든다는 뜻은 아닙니다.' if fam['number'] else '지금 파는 상자에는 다르게 적혀 있을 수 있습니다.'}</p>
<p>{look_first(field(member(fam["members"][0]["id"])["field"]), key)}</p></article>
{f'<section class="paper"><h2>형제 쌍</h2><ul class="pairs">{"".join(pair_line(s) for s in pairs)}</ul></section>' if pairs else ''}"""
    who = ", ".join(m["name"] for m in fam["members"])
    title = f"{ro(key)} 시작하는 번호: {fam['maker']}" if fam["number"] else f"화장품제조업자 {fam['maker']}의 AI 추천 제품"
    page(f"family/{key}/", f"{title} | {NAME}", f"{'품목보고번호 앞 11자리가 ' + key + '인' if fam['number'] else '화장품제조업자가 ' + fam['maker'] + '인'} AI 추천 제품: {who}.", body, og=f"og/family/{key}.png")


def build_found():
    d = load()
    coin = d["fields"]["coin"]
    rows = "".join(f'<tr><th scope="row"><a href="{field_url(f)}">{e(f["name"])}</a><span>{cell(f"fields.{f["id"]}.week_count")}주</span></th><td>{cell(f"fields.{f["id"]}.n")}편</td><td>{cell(f"fields.{f["id"]}.sib") + "편" if f["rule"] != "none" else "세지 않음"}</td><td>{cell(f"fields.{f["id"]}.same_all")}편</td></tr>' for f in d["fields"].values())
    body = f"""<article class="paper lead"><h1 class="t2">AI 답 {cell('totals.answers')}편과 뒷면 번호를 맞대어 찾은 것</h1>
<h2>1. 서로 다른 선택지인데 번호 앞자리가 같았습니다</h2><p class="big">{headline(coin)}</p><p>{basis(coin)}. 콜라겐은 {cell('fields.collagen.n')}편 중 {cell('fields.collagen.sib')}편, 선크림은 회사 이름까지만 견줘 {cell('fields.sunscreen.n')}편 중 {cell('fields.sunscreen.sib')}편입니다. 어느 답도 만든 곳이 같다는 말은 하지 않았습니다.</p>{week_strip(coin)}
<h2>2. 한 답 안에서 한쪽은 균형 최고, 한쪽은 비싼 편이었습니다</h2>
{contrast()}
<h2>3. 생수에서는 AI가 같은 수원지 이야기를 꺼냈습니다</h2><p>같은 낱말로 다섯 분야를 모두 셌습니다. AI가 못 하는 말은 아닙니다. 우리가 센 다섯 분야에서는 생수에서만 나왔습니다.</p>
<table class="names four"><thead><tr><th>분야</th><th>AI 답</th><th>형제를 함께 권한 답</th><th>“같은 공장·수원지”를 말한 답</th></tr></thead><tbody>{rows}</tbody></table>
<h2>4. 이름만으로는 모르고, 내 봉지를 봐야 합니다</h2><p>마트에서 찍은 샘표 연두링 봉지에는 F1과 F2 번호가 함께 있었고, 소비기한 옆 글자는 F2였습니다. 해통령 육수한알 진한맛도 두 곳에 올라 있습니다. 시크릿코인은 세 회사에 올라 있습니다. 같은 이름의 두 봉지가 다른 곳에서 나왔을 수 있습니다. <a href="{url('where/')}#f2">읽는 법</a> · <a href="{url('check/')}">번호 맞대기</a></p>
{same_brand()}
<h2>아직 형제라고 하지 않은 것</h2><p>근거가 모자라 숫자에 넣지 않았습니다.</p><ul class="pend">{pending_list(d['pending'])}</ul>
<p class="honest">{HONEST}</p></article>"""
    page("found/", f"AI 답 {d['totals']['answers']}편과 뒷면 번호를 맞대어 찾은 것 | {NAME}", f"코인육수 답 {coin['n']}편 중 {coin['sib']}편이 같은 번호로 올라 있는 둘을 함께 권했습니다. 생수에서는 AI가 같은 수원지 이야기를 꺼냈습니다. 세는 방법과 원문 링크.", body, og="og/found.png")


def build_about():
    d = load()
    coin = d["fields"]["coin"]
    body = f"""<article class="paper lead"><h1 class="t2">자료와 방법, 그리고 모르는 것</h1>
<h2>AI 답</h2><p><a href="https://www.genrank.com">GenRank.com</a> API v2로 받은 질문 {cell('totals.questions')}개, 답 {cell('totals.answers')}편, AI {cell('totals.ais')}종입니다. 코인육수는 {cell('fields.coin.week_count')}주({span(coin)}), 나머지는 {cell('fields.sunscreen.week_count')}주({span(d['fields']['sunscreen'])})입니다. 한 주에 답한 AI는 {cell('fields.coin.ai_min')}~{cell('fields.coin.ai_max')}종입니다.</p>
<h2>만든 곳, 어떻게 확인했나</h2><ul>
<li><b>실물 포장.</b> 국물 제품 {cell('totals.real')}가지의 뒷면을 {SHOT}했습니다. 샘표 연두링의 F1 번호는 식품안전나라에서 본 빅마마씨푸드(주)F1의 번호와 앞 11자리가 같았습니다. <a href="{url('market/')}">사진 보기</a></li>
<li><b>등록 기록.</b> <a href="{FOOD_VIEW}">식품안전나라 식품 조회</a>와 <a href="{HF_VIEW}">건강기능식품 조회</a> 화면에서 제품 이름으로 찾아 업소와 번호를 적었습니다(2026-12-24). 해통령, 샘표 연두, 시크릿코인은 조회 화면에 나온 줄을 저장소의 data/foods/records.json에 그대로 남겼습니다.</li>
<li><b>상품고시.</b> 화장품은 판매 페이지의 상품고시에 적힌 화장품제조업자를 읽었습니다(2026-12-24).</li>{htfs_note()}</ul>
<h2>형제라고 하는 기준</h2><ul><li>상표가 다르고, 번호 앞 11자리가 같을 때. 화장품은 제조업자 회사 이름이 같을 때(공장은 모릅니다).</li><li>한 회사가 가진 자매 상표로 확인되면 뺍니다.</li><li>“함께 권했다”는 GenRank가 답마다 뽑아 둔 추천 항목에 두 제품이 다 있을 때입니다.</li><li>건강기능식품은 같은 상표도 제품마다 만든 곳이 다르므로, AI가 제품 이름까지 말해 번호를 가릴 수 있을 때만 셉니다.</li><li>코인육수는 규칙이 더 느슨합니다. ‘해통령 육수한알’, ‘시크릿코인’처럼 여러 곳에 올라 있는 이름도, 그 가운데 한 곳의 번호가 같으면 셉니다. 그래서 {cell('fields.coin.sib')}편을 둘로 나눠 적습니다. ‘연두 비법육수링’과 ‘연두링’처럼 줄 이름만 다르고 맛 이름이 같은 등록까지 함께 보면, 두 제품 모두 번호가 하나뿐인 답은 {cell('fields.coin.sole')}편입니다. 나머지는 봉지에 따라 번호가 다를 수 있는 이름이 들어 있는 답입니다.</li><li>“그 말을 했다”는 답에 제조원, 위탁 생산, OEM, 같은 공장·회사·수원지, 또는 그 업소 이름이 있을 때입니다. 낱말로 세므로 돌려 말한 것은 놓칠 수 있습니다.</li><li>시크릿코인을 “빅마마 이혜정의 시크릿코인”이라고 부른 답이 여럿 있습니다. 만든 업소 이름과 겹치는 말이지만, 해통령이나 샘표 연두와 같은 곳이라고 한 답은 없어서 세지 않았습니다.</li></ul>
<h2>모르는 것과 한계</h2><ul>
<li><b>실물을 본 것은 일부입니다.</b> 샘표 연두링, 청정원 맛선생, 백설 1분링만 봉지를 봤고 해통령과 시크릿코인을 비롯한 나머지는 등록 기록만 봤습니다. 등록이 남아 있어도 지금은 다른 곳에서 만들 수 있습니다.</li>
<li><b>한 제품이 여러 곳에 올라 있기도 합니다.</b> 시크릿코인은 세 회사에, 해통령 육수한알 진한맛과 샘표 연두링은 한 회사의 여러 업소에 올라 있습니다. 같은 두 제품도 봉지에 따라 번호가 다를 수 있습니다.</li>
<li><b>등록 이름에는 상표가 없을 때가 많습니다.</b> 국물의신과 동원, 삼분육수와 밀라이트, 스페셜핏과 고려은단은 제품 이름이 같다는 근거로 이었습니다.</li>
<li><b>앞 11자리 규칙은 관찰입니다.</b> 조회 화면의 여섯 업소 276줄과 실물 {cell('totals.real')}가지에서 같은 업소면 앞자리가 같았고, 식품첨가물 1줄만 달랐습니다. 규칙을 적은 공식 문서는 찾지 못했습니다.</li>
<li><b>같은 업소가 같은 제품을 뜻하지 않습니다.</b> 원료, 배합, 등급은 여기 자료로 알 수 없습니다. 무엇을 사라고 권하지 않습니다.</li>
<li>콜라겐과 유산균 답의 효능 이야기는 판단하지 않습니다.</li></ul>
<h2>이 화면이 저장하는 것</h2><p>맞댄 번호와 값은 이 브라우저에만 남습니다. 주소에도 적지 않고 서버로 보내지 않습니다. [결과 보내기]로 만든 주소에는 번호가 들어가지만 # 뒤에 적혀 있어, 받은 사람이 열어도 서버로 가지 않습니다. 방문자를 세는 도구도 없습니다. 한 번 연 화면은 인터넷이 끊겨도 다시 열립니다.</p>
<h2>사진과 그림</h2><p>포장 사진은 {SHOT}한 것이고 매대, 손, 가격표를 지웠습니다. 사람 이름이 적힌 줄은 싣지 않았습니다. 봉지와 도장, 번호 위치 그림은 직접 그린 SVG입니다. 제품 이름과 상표는 각 회사의 것입니다.</p>
<h2>고칠 곳을 찾으셨다면</h2><p>뒷면 사진이 가장 좋은 증거입니다. 저장소의 data/makers.json이 만든 곳을 적은 파일이고, 고치면 모든 쪽의 숫자가 다시 계산됩니다.</p></article>"""
    page("about/", f"자료와 방법, 그리고 모르는 것 | {NAME}", "GenRank AI 답과 식품안전나라 등록 기록, 직접 찍은 뒷면 사진을 어떻게 이었는지, 형제라고 부르는 기준과 아직 모르는 것.", body, og="og/about.png")


def build_404():
    page("404.html", f"없는 주소입니다 | {NAME}", "찾는 쪽이 없습니다. 첫 화면이나 맞대기 화면으로 가세요.", f"""<section class="paper lead"><h1 class="t2">이 주소로 등록된 쪽이 없습니다</h1><p>주소가 바뀌었거나 잘못 적혔습니다. 찾던 제품이 있으면 번호로 바로 맞대 보세요.</p><p class="row"><a class="btn" href="{url('check/')}">번호 두 개 맞대기</a><a href="{url()}">첫 화면</a></p></section>""", og="og/404.png", index=False)


def build_offline():
    """인터넷이 없을 때, 받아 두지 않은 쪽 대신 서비스 워커가 보여 준다."""
    page("offline.html", f"받아 두지 않은 쪽입니다 | {NAME}", "인터넷이 끊겼거나 답이 없어 이 쪽을 열지 못했습니다. 받아 둔 맞대기와 수첩은 그대로 됩니다.", f"""<section class="paper lead"><h1 class="t2">이 쪽은 받아 두지 않았습니다</h1><p>인터넷이 끊겼거나 답이 너무 늦고, 전에 연 적도 없는 쪽입니다. 연결되면 같은 주소를 다시 여세요. 맞대기와 수첩, 번호 위치는 지금도 됩니다.</p><p class="row"><a class="btn" href="{url('check/')}">번호 두 개 맞대기</a><a href="{url('note/')}">수첩</a><a href="{url('where/')}">번호 위치</a></p></section>""", og="og/404.png", index=False)
