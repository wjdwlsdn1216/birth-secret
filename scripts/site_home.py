"""AI가 권한 제품이 있는 업소마다 주소 하나씩: /home/{업소 번호 11자리}/, 그리고 그 목록 /home/.

/scan/의 결과는 # 뒤의 번호를 보고 스크립트가 그린다. 같은 내용을 스크립트 없이도 읽히게 빌드 때 HTML로 적는다.
자료는 비추기 조각과 똑같이 scan_join.recommended()에서 온다. 화면의 수는 scan_facts()["homes"]의 자리(data-f)로 적고, check_site.py의 check_homes가 인용, 이름, 링크를 자료와 맞댄다.
"""
import re

import scan_join as join
import site_scan
from site_art import ic, seal
from site_core import NAME, cell, e, family_url, gr_entity, gr_q, gr_q_url, home_url, load, out_text, page, scan_facts, section, url

TIED = "상표가 달라도, 등록 기록에는 같은 업소입니다. 맛과 배합은 저마다 다릅니다."
RANK = "AI가 권한 것은 품질이나 판매 순위가 아닙니다."
FIRST, OTHERS, NEAR = 3, 6, 4  # 바로 보이는 AI가 권한 제품, 보이는 한 지붕의 다른 제품과, 같은 질문에서 이름이 나온 집의 수
PICTURE = re.compile("\\s*[\U0001F000-\U0001FAFF\u2600-\u27BF]\uFE0F?\\s*")


def quote(text):
    """답에 섞인 그림 글자는 줄임표로 바꾼다. 낱말은 그대로 둔다."""
    return PICTURE.sub(" … ", text).strip()


def others(h):
    """한 지붕의 다른 제품 [(이름, 유형)]. AI가 권한 제품과 이어진 등록은 빼고, 이름이 같은 것은 한 번만."""
    linked, out = {join.plain0(t) for x in join.recommended()[h] for t in x["regs"]}, {}
    for name, no, kind, _, ai in join.homes()[h]["items"]:
        name = " ".join(name.split())
        if name and no.startswith(h) and not ai and join.plain0(no[11:]) not in linked:
            out.setdefault(name, join.items()["kinds"][kind])
    return list(out.items())


def elsewhere(h, x):
    """이 이름이 등록된 다른 업소의 번호. 포장마다 번호가 다를 수 있다는 단서에 쓴다."""
    book, d = join.items()["items"], join.siblings()
    out = {r[2] for s, _ in x["names"] if s in book for r in book[s]["regs"]}
    if x["kin"]:
        out |= {r["no"] for m in d["families"][h]["members"] if m["gr"] == x["names"][0][0] and m["name"] == x["names"][0][1] for r in d["members"][m["id"]]["regs"] if r["no"]}
    return sorted(out - {h})


def near(h):
    """첫 제품의 질문에서 이름이 나온 다른 집."""
    rec, ask = join.recommended(), join.recommended()[h][0]["q"][0][0]
    out = [(k, [x["names"][0][1] for x in got if any(q[0] == ask for q in x["q"])]) for k, got in rec.items() if k != h]
    return ask, sorted((x for x in out if x[1]), key=lambda x: (-len(x[1]), join.homes()[x[0]]["name"], x[0]))[:NEAR]


def place(no):
    """다른 업소로 가는 글. 쪽이 있으면 링크로."""
    fam = load()["families"].get(no)
    name = join.homes()[no]["name"] if no in join.homes() else fam["maker"] if fam else ""
    text = f'{e(name)} <span class="num">{no}</span>'
    return f'<a href="{home_url(no) if no in join.recommended() else family_url(no)}">{text}</a>' if no in join.recommended() or fam else f"<span>{text}</span>"


def answer(q):
    slug, ai, text, week = q
    said = f"<blockquote>“{e(quote(text))}”</blockquote>" if text else '<p class="small">답에는 이름만 나와 옮길 문장이 없습니다.</p>'
    return f'<div class="ask" data-gr><p class="asked">“{e(join.question(slug))}” 물음에 {e(ai)}({week} 주)</p>{said}<p class="src">{gr_q(slug)}</p></div>'


def said(h, i, x):
    slug, name = x["names"][0]
    first, *rest = x["q"]
    more = f'<details class="src"><summary>다른 답 {len(rest)}개</summary>{"".join(map(answer, rest))}</details>' if rest else ""
    names = lambda soft: list(dict.fromkeys(n for t, n in x["regs"].items() if bool(x["kin"] and t in x["named"]) == soft))
    listed = lambda v: e(", ".join(v[:3])) + (f" 등 {len(v)}개" if len(v) > 3 else "")
    sure, soft = names(False), names(True)
    if x["kin"]:
        told = f'{x["kin"][1]} 주부터 {x["kin"][2]} 주까지 AI 답 {cell(f"scan.homes.{h}.said.{i}")}편에 나왔습니다. 번호를 확인한 등록 제품: {listed(sure)}' + (f". 이름만 맞춰 이은 등록 제품: {listed(soft)}" if soft else "")
    else:
        told = f"이름이 맞는 등록 제품: {listed(sure)}"
    also = [n for _, n in x["names"][1:] if n != name]
    away = elsewhere(h, x)
    return f"""<li data-gr><h3>{e(name)}</h3>{answer(first)}{more}<p class="small">{told}{f". 답에 나온 다른 이름: {e(', '.join(also))}" if also else ""}</p>
{f'<div class="small away"><p>같은 이름이 다른 업소에도 등록돼 있습니다. 손에 든 포장의 번호를 보세요.</p><p class="links">{"".join(map(place, away))}</p></div>' if away else ""}<p class="src">{gr_entity(slug, name)}</p></li>"""


def picks(h, got):
    """AI가 권한 제품. 셋까지 바로 보이고 나머지는 이름을 적은 줄 아래에 접는다. 접힌 것도 첫 HTML에 있다."""
    rows = [said(h, i, x) for i, x in enumerate(got)]
    if len(got) <= FIRST + 1:
        return f'<ul class="said">{"".join(rows)}</ul>'
    return f'<ul class="said">{"".join(rows[:FIRST])}</ul><details class="rest-picks"><summary>{e(", ".join(x["names"][0][1] for x in got[FIRST:FIRST + 2]))}{f" 그 밖에 {len(got) - FIRST - 2}개" if len(got) > FIRST + 2 else ""}</summary><ul class="said">{"".join(rows[FIRST:])}</ul></details>'


def build_house(h):
    v, got, t = join.homes()[h], join.recommended()[h], scan_facts()["totals"]
    n, ai = cell(f"scan.homes.{h}.n"), cell(f"scan.homes.{h}.ai")
    names = [x["names"][0][1] for x in got]
    top = ", ".join(names[:2]) + (" 등" if len(names) > 2 else "")
    verdict = f"한 지붕에 등록된 제품 {n}개, 그 가운데 AI가 권한 제품은 {ai}개입니다." if v["n"] > 1 else f"이 업소에 등록된 제품은 {n}개이고, AI가 그 제품을 권했습니다."
    kin = others(h)
    rows = lambda part: f'<ul class="under kin">{"".join(f"<li><b>{e(a)}</b><span class=small>{e(k)}</span></li>" for a, k in part)}</ul>'
    old = f'<p class="small">가장 오래된 등록은 {v["old"][1][:4]}년 ‘{e(" ".join(v["old"][0].split()))}’, 가장 최근은 {v["new"][1][:4]}년 ‘{e(" ".join(v["new"][0].split()))}’입니다.</p>' if "old" in v and "new" in v and v["old"][0] != v["new"][0] else ""
    roof = f"""<section class="roofmates"><h2>한 지붕의 다른 제품</h2>{rows(kin[:OTHERS])}{f'<details class="rest-of"><summary>더 보기</summary>{rows(kin[OTHERS:])}</details>' if len(kin) > OTHERS else ""}{old}</section>""" if kin else ""
    fam = load()["families"].get(h)
    family = f'<p class="links"><a href="{family_url(h)}">이 번호로 묶은 가족 보기</a></p>' if fam and fam["number"] else ""
    ask, close = near(h)
    beside = f"""<div class="close" data-gr><h2>같은 물음에서 <br>이름이 나온 집</h2><p class="small">“{e(join.question(ask))}”에 AI가 권한 제품이 등록된 다른 업소입니다.</p><ul class="under">{"".join(f'<li><a href="{home_url(k)}">{e(join.homes()[k]["name"])}</a><span class="small">{e(", ".join(x[:3]))}</span></li>' for k, x in close)}</ul><p class="src">{gr_q(ask)}</p></div>""" if close else ""
    digits = "".join(f'<li class="home">{c}</li>' for c in h)
    weeks = sorted({q[3] for x in got for q in x["q"]} | {w for x in got if x["kin"] for w in x["kin"][1:]})
    when = f"{weeks[0]}~{weeks[-1]}" if len(weeks) > 1 else weeks[0]
    body = f"""<section class="record-wrap"><div class="wrap"><div class="sheet-col"><p class="crumb"><a href="{home_url()}">AI가 권한 제품이 있는 집</a></p>
<article class="birth" data-gr><header><div><p class="kicker">이 번호의 집</p><h1>{e(v["name"])}</h1>{f'<p class="small where">{e(v["area"])}</p>' if v["area"] else ""}</div>{seal("stamp quiet", "born")}</header>
<div class="roof"><ol class="nos" style="--n:11" aria-hidden="true">{digits}</ol><p class="small">품목보고번호 앞 11자리 <span class="num">{h}</span></p></div>
<p class="verdict-line">{verdict}</p>
<section><h2>AI가 권한 제품</h2>{picks(h, got)}<p class="honest">{RANK}</p></section>
{roof}
<p class="honest">{TIED if v["n"] > 1 else "맛과 배합은 제품마다 다릅니다."}</p>
<p class="small from">출처: GenRank.com {when} 주, 식품안전나라 등록 기록({t["fetched"]} 받음).</p>{family}</article></div>
<div class="todo-side"><h2>손에 든 제품도 <br>이 집일까요?</h2><p class="small">뒷면 품목보고번호의 앞 11자리가 위와 같으면 같은 업소에 등록된 제품입니다.</p><p class="acts"><a class="btn go" href="{url("scan/")}#shoot">{ic("scan")}번호 비추기</a><a class="btn ghost" href="{url("scan/")}#no={h}">이 집 번호로 열기</a></p>{beside}</div></div></section>"""
    page(f"home/{h}/", f"{top}의 등록 업소 {v['name']}, 번호 {h} | {NAME}", f"{', '.join(names[:3])}{' 등' if len(names) > 3 else ''} AI가 권한 제품이 {v['name']}{'(' + v['area'] + ')' if v['area'] else ''}에 등록돼 있습니다. 한 지붕의 등록 제품 {v['n']:,}개, AI의 말과 물음, 측정 주, 출처까지. 번호 앞 11자리 {h}.", body, og=f"og/home/{h}.png", cls="house", styles=("scan.css",), week=site_scan.upto(), checked=f"{t['fetched']} 받음")


def build_houses():
    """목록. 모인 제품이 많은 집부터."""
    rec, homes, t = join.recommended(), join.homes(), scan_facts()["totals"]
    order = sorted(rec, key=lambda h: (-len(rec[h]), homes[h]["name"], h))
    row = lambda h: f'<li><a href="{home_url(h)}">{e(homes[h]["name"])}</a><span class="small">{e(homes[h]["area"]) + ". " if homes[h]["area"] else ""}{e(", ".join(x["names"][0][1] for x in rec[h][:4]))}{f" 그 밖에 {len(rec[h]) - 4}개" if len(rec[h]) > 4 else ""}</span></li>'
    asks = sorted({q[0] for got in rec.values() for x in got for q in x["q"]}, key=join.question)
    body = section(f"""<div class="flow text" data-gr><h1>AI가 권한 제품이 <br>있는 집</h1><p>먹을거리를 물은 AI 답에 나온 제품을 등록 기록과 이었습니다. 그 제품이 등록된 업소 <b>{cell("scan.houses")}곳</b>마다 쪽이 하나씩 있습니다. AI가 권한 제품, AI의 말과 물음, 한 지붕의 다른 제품이 나옵니다.</p>
<p class="acts"><a class="btn go" href="{url("scan/")}#shoot">{ic("scan")}번호 비추기</a></p>
<p class="small">{t["week"]} 주의 답에서 이름을 맞춰 찾은 업소 {cell("scan.totals.homes_ai")}곳에, 번호를 확인한 <a href="{url("found/")}#fields">가족 자료</a>의 업소를 더한 수입니다. {RANK}</p>
<details class="src"><summary>이름이 나온 GenRank.com 질문 {len(asks)}개</summary><ul>{"".join(f'<li><a class="gr" href="{gr_q_url(q)}">{out_text(join.question(q))}</a></li>' for q in asks)}</ul></details></div>""", "first")
    many, one = [h for h in order if len(rec[h]) > 1], [h for h in order if len(rec[h]) == 1]
    body += section(f'<h2>둘 이상 모인 집</h2><ul class="under houses">{"".join(map(row, many))}</ul>', "band") + section(f'<h2>하나가 있는 집</h2><ul class="under houses">{"".join(map(row, one))}</ul><p class="honest gap">{TIED}</p>')
    page("home/", f"AI가 권한 제품이 있는 집, 등록 업소 {len(rec)}곳 | {NAME}", f"AI가 권한 식품이 등록된 업소 {len(rec)}곳의 목록입니다. 집마다 AI가 권한 제품과 AI의 말, 한 지붕의 다른 제품, 출처를 적은 쪽이 있습니다.", body, og="og/houses.png", cls="house", styles=("scan.css",), week=site_scan.upto(), checked=f"{t['fetched']} 받음")
