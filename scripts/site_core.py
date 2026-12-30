"""사이트를 만드는 데 함께 쓰는 것: 자료 읽기, 조사, 주소, 쪽 틀.

모든 쪽은 page(주소, 제목, 설명, 본문, og=공유 그림)로 만든다. 쪽마다 <title>, description, canonical, og:title, og:description, og:image를 따로 적는다.
자료에서 온 숫자는 cell("fields.coin.sib")처럼 자료 안의 자리를 적은 칸에 넣는다. check_site.py가 그 자리를 다시 찾아가 값을 맞댄다.
"""
import html
import json
import os
import re
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site"
SRC = ROOT / "src"
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")
BASE = os.environ.get("BASE", "").rstrip("/")
NAME = "출생의 비밀"
GR = "https://www.genrank.com/ko-kr"
FOOD_VIEW = "https://www.foodsafetykorea.go.kr/portal/specialinfo/searchInfoProduct.do?menu_grp=MENU_NEW04&menu_no=2815"
HF_VIEW = "https://www.foodsafetykorea.go.kr/portal/healthyfoodlife/searchHomeHF.do?menu_grp=MENU_NEW01&menu_no=2823"
HONEST = "같은 곳에 올라 있다고 같은 제품은 아닙니다. 원료와 배합, 등급은 브랜드마다 다를 수 있습니다."
SHOT = "2026-12-24 직접\u00a0촬영"
ARROW = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 16 17 7M9.5 6.5h8v8"/></svg>'  # 바깥(GenRank.com)으로 나가는 링크의 표시


def out_text(text):
    """바깥 링크의 글. 화살표가 혼자 다음 줄로 떨어지지 않게 마지막 낱말과 묶는다."""
    head, _, last = text.rpartition(" ")
    return f'{e(head)} <span class="nb">{e(last)}{ARROW}</span>'


def e(text, quote=True):
    """HTML에 넣을 글. 한 글자로 된 ㈜는 굵게 쓰면 옆 글자와 겹쳐 보이는 글꼴이 많아 (주)로 적는다."""
    return html.escape(str(text), quote).replace("㈜", "(주)")


_data = None


def load():
    global _data
    if _data is None:
        _data = json.loads((ROOT / "data" / "siblings.json").read_text(encoding="utf-8"))
    return _data


_scan = None


def scan_facts():
    """뒷면 번호로 찾는 쪽(/scan/)의 숫자. totals는 data/scan/totals.json에서 센 값, top은 AI가 권한 제품이 많이 모인 업소 다섯 곳(scan_join.together가 묶은 수), wide는 둘이나 세 업소에 이어진 이름의 수, houses는 AI가 권한 제품이 있는 업소 전부(이름으로 맞춘 것에 가족 자료를 더함), homes는 그 업소마다의 수(상표가 둘 이상이면 found에 scan_join.finding의 수), found는 상표가 둘 이상 모인 업소의 수와 그 가운데 업소 이름을 적은 답이 하나도 없는 업소의 수."""
    global _scan
    if _scan is None:
        import scan_join as join
        items, top = join.items(), []
        for h, x in sorted(join.recommended().items(), key=lambda x: (-len(x[1]), x[0]))[:5]:
            home, q = join.homes()[h], x[0]["q"][0][0]
            top.append({"no": h, "name": home["name"], "area": home["area"], "n": home["n"], "ai": len(x), "items": [{"slug": y["names"][0][0], "name": y["names"][0][1]} for y in x], "ask": {"slug": q, "text": join.question(q)}})
        rec, homes = join.recommended(), join.homes()
        each = {h: {"n": homes[h]["n"], "ai": len(x), "said": [y["kin"][0] if y["kin"] else None for y in x]} for h, x in rec.items()}  # /home/{번호}/마다의 수
        finds = {h: f for h in rec if (f := join.finding(h))}
        for h, f in finds.items():
            each[h]["found"] = {"brands": len(f["brands"]), "told": f["told"], "named": f["named"]}
        _scan = {"found": {"homes": len(finds), "unnamed": sum(not f["named"] for f in finds.values())}, "totals": join.read("totals.json"), "top": top, "houses": len(rec), "homes": each, "wide": sum(len({r[2] for r in x["regs"]}) > 1 for x in items["items"].values())}
    return _scan


def at(path):
    """자료 안의 자리. at("fields.coin.sib") → 12. scan.으로 시작하면 /scan/의 자료(scan_facts)를 본다."""
    v = {"scan": scan_facts()} if path.startswith("scan.") else load()
    for k in path.split("."):
        v = v[int(k)] if isinstance(v, list) else v[k]
    return v


def cell(path):
    return f'<span data-f="{e(path)}">{at(path):,}</span>'


def last_of(word):
    """조사를 정할 마지막 글자. 끝에 붙은 괄호는 소리 내어 읽지 않으므로 그 앞을 본다."""
    return re.sub(r"[^가-힣A-Za-z0-9]", "", re.sub(r"\s*\([^()]*\)\s*$", "", word) or word)[-1:]


def josa(word, pair):
    """받침에 맞는 조사를 붙인다. josa("해통령", "과와") → "해통령과", josa("T.O.P", "과와") → "T.O.P와" """
    last = last_of(word)
    if "가" <= last <= "힣":
        return word + (pair[0] if (ord(last) - 0xAC00) % 28 else pair[1])
    if last.isdigit():
        return word + (pair[0] if last in "013678" else pair[1])
    return word + (pair[0] if last.lower() in tuple("lmnr") else pair[1])  # 로마자는 글자 이름으로: 엘, 엠, 엔, 알만 받침이 있다


def ro(word):
    """으로/로. 받침이 없거나 ㄹ이면 '로'. ro("20040020016") → "20040020016으로" """
    last = last_of(word)
    if "가" <= last <= "힣":
        return word + ("로" if (ord(last) - 0xAC00) % 28 in (0, 8) else "으로")
    return word + ("으로" if last.lower() in tuple("036mn") else "로")


# ── 주소
def url(path=""):
    return f"{BASE}/{quote(path)}"


def pair_url(slug):
    return url(f"pair/{slug}/")


def field_url(f):
    return url(f"f/{f['slug']}/")


def q_url(slug):
    return url(f"q/{slug}/")


def family_url(key):
    return url(f"family/{key}/")


def home_url(no=""):
    """AI가 권한 제품이 있는 업소의 쪽. 번호가 없으면 그 목록."""
    return url(f"home/{no}/" if no else "home/")


def gr_q_url(slug):
    """GenRank 원문 쪽의 주소. 링크 꼴이 바뀌면 여기와 gr_entity만 고친다."""
    return f"{GR}/q/{slug}"


def gr_q(slug, full=False):
    """질문 쪽 링크. 링크가 여럿 늘어선 곳에서는 full로 그 질문을 그대로 적어, 누르기 전에 어디로 가는지 알게 한다."""
    return f'<a class="gr" href="{gr_q_url(slug)}">{out_text(load()["questions"][slug]["text"] if full else "GenRank.com에서 이 질문 보기")}</a>'


def gr_entity_url(slug):
    return f"{GR}/e/{quote(slug)}"


def gr_both(q, slug, name):
    """질문 쪽과 상표 쪽으로 가는 링크를 한 줄에 나란히. 어디로 가는 링크인지는 앞에 한 번만 적고, 읽어 주는 기기에는 통째로 읽힌다."""
    one = lambda href, text: f'<a class="gr" href="{href}" aria-label="GenRank.com에서 {e(text)} 보기">{out_text(text)}</a>'
    return f'<p class="src gr-row"><span>GenRank.com</span>{one(gr_q_url(q), "이 질문")}{one(gr_entity_url(slug), name)}</p>'


def gr_entity(slug, name):
    """AI가 권한 이름마다 붙이는, 그 이름의 GenRank 쪽으로 가는 링크. slug는 API 답에 온 값 그대로다."""
    return f'<a class="gr" href="{gr_entity_url(slug)}">{out_text(f"GenRank.com에서 {name} 보기")}</a>'


def gr_category(key):
    """질문이 든 카테고리 쪽. key는 API 답의 question.categories 값이다."""
    return f'<a class="gr" href="{GR}/c/{key}">{out_text("GenRank.com에서 이 분야 보기")}</a>'


def sources(questions):
    """GenRank 답에서 센 수 옆에 붙이는, 그 수를 이루는 질문 쪽 링크 전부. 하나면 바로, 여럿이면 접어서. 접힌 것도 첫 HTML 안에 있다."""
    if len(questions) == 1:
        return f'<p class="src">{gr_q(questions[0])}</p>'
    return f'<details class="src"><summary>GenRank.com 질문 {len(questions)}개</summary><ul>{"".join(f"<li>{gr_q(q, True)}</li>" for q in questions)}</ul></details>'


def group(body, questions, cls=""):
    """GenRank 자료와 그 자료가 나온 쪽의 링크를 한 묶음(data-gr)에 넣는다. check_site.py가 묶음마다 링크가 있는지 본다."""
    return f'<div data-gr{f" class={cls}" if cls else ""}>{body}{sources(questions)}</div>'


def photo(file, alt, cls=""):
    """직접 찍은 사진. 크기를 미리 적어 화면이 밀리지 않게 한다."""
    w, h = webp_size(ROOT / "static" / "photos" / file)
    return f'<img src="{url("photos/" + file)}" alt="{e(alt)}" width="{w}" height="{h}" loading="{"eager" if "now" in cls else "lazy"}" decoding="async"{f" class={cls}" if cls else ""}>'


def webp_size(path):
    """WebP 머리글에서 가로세로를 읽는다(패키지 없이)."""
    b = path.read_bytes()[:40]
    if b[12:16] == b"VP8X":
        return int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1
    if b[12:16] == b"VP8 ":
        return int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF
    bits = int.from_bytes(b[21:25], "little")
    return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1


def span(f):
    """측정 기간을 적는 말. 분모 옆에 늘 함께 쓴다."""
    return f'{f["weeks"][0]} ~ {f["weeks"][-1]}'


def section(body, cls="", ident=""):
    """쪽의 한 대목. 바탕색은 화면 끝까지, 글은 가운데 폭(.wrap) 안에."""
    return f'<section{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}{f" id={chr(34)}{ident}{chr(34)}" if ident else ""}><div class="wrap">{body}</div></section>'


def page(path, title, desc, body, og="og/home.png", cls="", index=True, tip="", scripts=(), styles=(), week="", checked="2026-12-24, 2026-12-26 확인"):
    """tip은 머리 오른쪽에 놓는 한 줄(첫 화면의 이번 주 띠). scripts와 styles는 그 쪽에서만 쓰는 파일. week와 checked는 발에 적는 측정 주와 등록 기록을 본 날."""
    from site_art import ic, seal
    import site_scan
    d = load()
    canonical = f'<link rel="canonical" href="{SITE_URL}/{quote(path)}">\n<meta property="og:url" content="{SITE_URL}/{quote(path)}">\n' if SITE_URL else ""
    og_url = f"{SITE_URL}/{quote(og)}" if SITE_URL else url(og)
    nav = [("scan/", "비추기", "scan"), ("check/", "맞대기", "match"), ("play/", "놀이", "cup"), ("note/", "수첩", "note"), ("found/", "발견", "found")]
    links = "".join(f'<a href="{url(p)}"{" aria-current=page" if p == path else ""}>{ic(i)}<span>{t}</span></a>' for p, t, i in nav)
    robots = "" if index else '<meta name="robots" content="noindex">\n'
    doc = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{robots}{canonical}<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME}">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{og_url}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#FBFAF6">
<meta name="format-detection" content="telephone=no">
<link rel="alternate" type="application/rss+xml" title="{NAME}: 주마다 달라진 형제" href="{url('feed.xml')}">
<link rel="icon" href="{url('assets/icon.svg')}" type="image/svg+xml">
<link rel="preload" href="{url('assets/title.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{url('assets/style.css')}">{"".join(f'<link rel="stylesheet" href="{url("assets/" + x)}">' for x in styles)}
<script>document.documentElement.className = "js"</script>
</head>
<body class="{cls}" data-base="{BASE}" data-week="{d['latest_week']}" data-scan="{site_scan.VERSION}" data-upto="{site_scan.upto()}">
<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="top"><div class="wrap"><a class="mark" href="{url()}"><img src="{url('assets/wordmark.svg')}" alt="출생의 비밀" width="157" height="32"></a>{tip}<nav class="nav" aria-label="주 메뉴">{links}</nav></div></header>
<main id="main">
<div class="wrap tell"></div>
{body}
</main>
<footer class="foot"><div class="wrap">
<p class="s"><b>출처: <a href="https://www.genrank.com">GenRank.com</a></b> (AI 답 원문과 추천 항목, 최근 측정 주 {week or d['latest_week']}).</p>
<p class="s">번호와 제조 업소는 <a href="{FOOD_VIEW}">식품안전나라</a> ({checked}), 포장 사진은 {SHOT}.</p>
<details class="know"><summary>알아둘 것</summary><p>{HONEST} AI가 이름을 꺼낸 횟수는 품질이나 판매 순위가 아닙니다. 형제 확인서는 놀이용이며 실제 증명서가 아닙니다. 이 사이트는 여기 나오는 회사들과 관계가 없습니다.</p></details>
<p class="footlinks"><a href="{url('where/')}">번호 위치</a><a href="{url('about/')}">방법과 한계</a><a href="{url('found/')}#fields">분야별 형제</a><a href="{url('home/')}">AI가 권한 제품이 있는 집</a><a href="{url('week/')}">주별 기록</a><a href="{url('market/')}">직접 찍은 사진</a></p>
</div></footer>
<template id="bits">{ic("out", "out")}{ic("note", "note")}{ic("match", "match")}{seal()}</template>
<script src="{url('assets/app.js')}" defer></script>{"".join(f'<script src="{url("assets/" + x)}" defer></script>' for x in scripts)}
</body>
</html>
"""
    head, rest = doc.split("<body", 1)  # 날짜가 줄 끝에서 갈라지지 않게 묶는다
    rest = re.sub(r"(<script.*?</script>)|(>[^<]*)", lambda m: m.group(1) or re.sub(r"\b(\d{4}-\d\d-\d\d)\b", r"<time>\1</time>", m.group(2)), rest, flags=re.S)
    doc = f"{head}<body{rest}"
    target = OUT / path
    if not path or path.endswith("/"):
        target = target / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(re.sub(r" · ", "\u00a0· ", doc), encoding="utf-8", newline="\n")
