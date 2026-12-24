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
HONEST = "같은 곳에서 만들었다고 같은 제품은 아닙니다. 원료와 배합, 등급은 브랜드마다 다를 수 있습니다."
SHOT = "2026-12-24 직접 촬영"
STORE_FAIL = "이 브라우저는 저장이 막혀 있거나 자리가 없습니다. 맞대기는 그대로 되지만 수첩에는 남지 않습니다."
OLD_WEEK = "새 측정을 두 주 넘게 받지 못했습니다. 지금 보이는 것은 마지막으로 받은 주의 자료입니다."
e = html.escape
_data = None


def load():
    global _data
    if _data is None:
        _data = json.loads((ROOT / "data" / "siblings.json").read_text(encoding="utf-8"))
    return _data


def at(path):
    """자료 안의 자리. at("fields.coin.sib") → 12"""
    v = load()
    for k in path.split("."):
        v = v[int(k)] if isinstance(v, list) else v[k]
    return v


def cell(path):
    return f'<span data-f="{e(path)}">{at(path):,}</span>'


def josa(word, pair):
    """받침에 맞는 조사를 붙인다. josa("해통령", "과와") → "해통령과" """
    last = re.sub(r"[^가-힣A-Za-z0-9]", "", word)[-1:]
    if "가" <= last <= "힣":
        return word + (pair[0] if (ord(last) - 0xAC00) % 28 else pair[1])
    if last.isdigit():
        return word + (pair[0] if last in "013678" else pair[1])
    return f"{word}{pair[0]}({pair[1]})"


def ro(word):
    """으로/로. 받침이 없거나 ㄹ이면 '로'. ro("20040020016") → "20040020016으로" """
    last = re.sub(r"[^가-힣A-Za-z0-9]", "", word)[-1:]
    if "가" <= last <= "힣":
        return word + ("로" if (ord(last) - 0xAC00) % 28 in (0, 8) else "으로")
    return word + ("으로" if last.isdigit() and last in "036" else "로")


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


def gr_q_url(slug):
    """GenRank 원문 쪽의 주소. 링크 꼴이 바뀌면 여기와 gr_entity만 고친다."""
    return f"{GR}/q/{slug}"


def gr_q(slug, text="GenRank에서 이 질문의 답 보기"):
    return f'<a class="gr" href="{gr_q_url(slug)}">{text}</a>'


def gr_entity(slug, name):
    """AI가 권한 이름마다 붙이는, 그 이름의 GenRank 쪽으로 가는 링크."""
    return f'<a class="gr" href="{GR}/e/{quote(slug)}"><span class="sr">{e(name)}, </span>GenRank에서 보기</a>'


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


def page(path, title, desc, body, og="og/home.png", cls="", index=True):
    d = load()
    canonical = f'<link rel="canonical" href="{SITE_URL}/{quote(path)}">\n<meta property="og:url" content="{SITE_URL}/{quote(path)}">\n' if SITE_URL else ""
    og_url = f"{SITE_URL}/{quote(og)}" if SITE_URL else url(og)
    nav = [("check/", "맞대기"), ("note/", "수첩"), ("where/", "번호 위치"), ("found/", "찾은 것")]
    links = "".join(f'<a href="{url(p)}"{" aria-current=page" if p == path else ""}>{t}</a>' for p, t in nav)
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
<meta name="theme-color" content="#d9e5dc">
<meta name="format-detection" content="telephone=no">
<link rel="icon" href="{url('assets/icon.svg')}" type="image/svg+xml">
<link rel="stylesheet" href="{url('assets/style.css')}">
<script>document.documentElement.className = "js"</script>
</head>
<body class="{cls}" data-base="{BASE}" data-week="{d['latest_week']}">
<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="top"><a class="mark" href="{url()}">출생의 비밀</a><nav aria-label="주 메뉴">{links}</nav></header>
<main id="main">
<p class="banner" id="store-warning" role="status" data-fail="{STORE_FAIL}" hidden></p>
<p class="banner" id="old-week" hidden>{OLD_WEEK}</p>
<p class="banner" id="offline" hidden>지금은 인터넷이 끊겨 있습니다. 전에 받아 둔 화면으로 맞대기는 그대로 됩니다.</p>
<p class="banner" id="kept-copy" role="status" hidden>인터넷이 느려 전에 받아 둔 화면을 먼저 보입니다. 연결이 나아진 뒤 다시 열면 새 화면이 나옵니다.</p>
{body}
</main>
<footer class="foot">
<p><b>출처: <a href="https://www.genrank.com">GenRank.com</a></b> (AI 답 원문과 추천 항목, 최근 측정 주 {d['latest_week']}) · <a href="{FOOD_VIEW}">식품안전나라</a> (제조 업소와 번호, 2026-12-24 확인) · 포장 사진 {SHOT}</p>
<p>{HONEST} AI가 이름을 꺼낸 횟수는 품질이나 판매 순위가 아닙니다. 서류 모양은 놀이용이며 실제 증명서가 아닙니다. 이 사이트는 여기 나오는 회사들과 관계가 없습니다.</p>
<p class="footlinks"><a href="{url('about/')}">자료와 방법, 한계</a><a href="{url()}#fields">분야별 형제</a><a href="{url('found/')}">자료에서 찾은 것</a></p>
</footer>
<script src="{url('assets/app.js')}" defer></script>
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
