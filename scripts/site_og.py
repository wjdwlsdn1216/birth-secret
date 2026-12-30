"""공유용 그림(og:image). 화면과 같은 글꼴, 색, 봉지 그림으로 그려 static/og/에 두고 다시 쓴다. 매주 바뀌는 숫자는 넣지 않는다. 업소 쪽의 상표 수만 예외라, 그림에 적은 글을 static/og_text.json에 남겨 두고 글이 달라지면 다시 그린다.

그릴 때만 Playwright와 Pillow가 필요하다. 그림을 지우고 build_site.py를 돌리면 없는 것만 새로 그린다.
"""
import base64
import io
import json
import shutil

import scan_join
from site_art import back, front, ic, ring, seal, shut, wordmark
from site_core import OUT, ROOT, SRC, e, load

STORE = ROOT / "static" / "og"
TEXTS = ROOT / "static" / "og_text.json"  # 업소 쪽 그림 → 그 그림에 적은 글
LOOK = """html{font-size:16px}body{padding:0;width:1200px;height:630px;overflow:hidden;background:var(--paper)}
.og{display:grid;grid-template-columns:650px 550px;height:630px}.og .l{padding:50px 20px 44px 60px;display:flex;flex-direction:column;min-width:0}.og .wm svg{height:46px;width:auto}
.og .t{margin:auto 0}.og h1{font-size:60px;line-height:1.26;letter-spacing:-.04em;word-break:keep-all}.og h1.s{font-size:48px}.og h1.xs{font-size:40px}.og .p{font-size:27px;line-height:1.5;color:var(--soft);margin-top:16px;font-weight:500}
.og .f{font-size:21px;color:var(--soft)}.og .r{background:var(--bench);position:relative;display:flex;align-items:flex-end;justify-content:center;padding-bottom:74px}.og .r::after{content:"";position:absolute;left:0;right:0;bottom:52px;height:24px;background:var(--ink)}
.og .r>*{position:relative;z-index:1}.og .two{display:flex;gap:14px}.og .two>span{display:block;width:232px}.og .two>span:first-child{rotate:-1.5deg}.og .two>span:nth-child(2){rotate:1.5deg}.og .stamp{position:absolute;z-index:3;width:180px;left:50%;translate:-50% 0;bottom:14px;--slip:#FBFAF6;rotate:-8deg}
.og .stamp svg{width:180px;height:180px}.og .digits{margin-top:26px;width:560px}.og .digits li{font-size:38px;padding:9px 0}.og .tags{margin-top:26px;width:560px}.og .tag{padding:14px 18px 16px}.og .nm{font-size:22px}.og .won{font-size:50px}.og .won small{font-size:22px}
.og .shot{height:430px;width:auto;filter:drop-shadow(0 10px 10px #1f1b1630)}.og .big{align-self:center;margin-bottom:-20px;color:var(--ink)}.og .big .ic{width:250px;height:250px;stroke-width:1.1}
.og .r.photo{padding:0;align-items:center}.og .r.photo::after{display:none}.og .r.photo .ph{width:500px}.og .r.photo .ring path{stroke-width:5}.og .born{align-self:center;margin:0;color:var(--seal);rotate:-8deg;--slip:#FBFAF6}.og .born svg{width:330px;height:330px}.og .nos{display:flex;gap:4px;margin-top:26px;width:560px}.og .nos li{flex:1;text-align:center;font-size:40px;font-weight:700;line-height:1;padding:14px 0;background:var(--sealbg);color:var(--seal);border-radius:4px}.og .find{font-size:33px;line-height:1.42;color:var(--ink);font-weight:700;margin-top:22px;word-break:keep-all}.og .find b{color:var(--seal)}.og .plate{font-size:52px;padding:26px 34px;border-radius:6px 6px 0 0}.og .plate small{font-size:25px}"""


def uri(path, kind):
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"


def text(h1, sub="", extra=""):
    size = "" if len(h1.replace("<br>", "")) < 20 else "s" if len(h1) < 32 else "xs"
    return f'<h1 class="{size}">{h1}</h1>{f"<p class=p>{sub}</p>" if sub else ""}{extra}'


def digits(key):
    row = "".join(f"<li>{c}</li>" for c in key)
    return f'<div class="digits"><ol class="ra">{"".join(f"<li class=same>{c}</li>" for c in key)}</ol><ol class="rb">{row}</ol></div>'


def scenes():
    """(파일, 왼쪽 글, 오른쪽 그림, 오른쪽 꼴)"""
    import site_pages as pages
    d = load()
    m = d["members"]

    def two(p, turned=False, stamp=False):
        shape = d["fields"][p["field"]]["shape"]
        labels = ("등록 이름", "제조업소") if d["families"][p["key"]]["number"] else ("제품", "화장품제조업자")
        one = lambda s: back(shape, s, p["reg_" + s]["reg_name"], p["reg_" + s]["maker"], labels) if turned else front(shape, s, *pages.brand_of(p, s))
        return f'<div class="two"><span>{one("a")}</span><span>{one("b")}</span></div>{f"<div class=stamp>{seal()}</div>" if stamp else ""}'
    shot = lambda name: f'<img class="shot" src="{uri(ROOT / "static/photos" / name, "image/webp")}">'
    icon = lambda name: f'<div class="big">{ic(name)}</div>'
    pairs = list(d["pairs"].values())
    first = pages.first_pair()
    of = lambda fid: pages.lead(d["fields"][fid]) if d["fields"][fid]["pairs"] else None
    real = next(r for r in d["real"] if r["crop"] == "label-matseon-hwangtae.webp")
    label = f'<div class="ph"><img src="{uri(ROOT / "static/photos" / real["crop"], "image/webp")}">{ring(real["box"])}</div>'
    yield "home.png", text("맥심 T.O.P 컵과<br>서울우유 커피타운,<br>등록 기록에는 같은 업소", f"AI가 한 답에서 따로 권한 커피 두 컵입니다. {e(first["quote_a"]["ai"])}, 측정 주 {first["quote_a"]["week"]}", digits(first["key"])), two(first, stamp=True), ""
    yield "check.png", text("손에 든 둘을<br>맞대 보세요", "뒷면 번호 앞 11자리", digits(first["key"])), two(first, turned=True, stamp=True), ""
    yield "scan.png", text("뒷면 번호만 비추면<br>만든 집이 나옵니다", "그 집의 다른 제품과, AI가 권한 제품까지"), f'<div class="ph"><img src="{uri(ROOT / "static/scan/yeonduring.webp", "image/webp")}"></div>', "photo"
    yield "play.png", text("형제가 만나면<br>산다", "형제를 찾은 사람이 커피를 삽니다."), f'<div class="two"><span>{front("coin", "a", "해통령", "육수한알")}</span><span>{shut("coin")}</span></div>', ""
    yield "note.png", text("내 수첩", "맞대 본 쌍과 그때 값을 적어 두면, 다음에 장 볼 때 올랐는지 나옵니다."), icon("note"), ""
    yield "where.png", text("번호는<br>뒷면에 있습니다", "작은 글씨 표의 ‘품목보고번호’ 줄"), label, "photo"
    yield "market.png", text("마트에서 직접<br>뒤집어 봤습니다", "국물 제품의 앞면과 뒷면"), shot("yondu-hanu.webp"), ""
    yield "found.png", text("AI 답과 뒷면 번호를<br>맞대어 찾은 것"), two(first, stamp=True), ""
    yield "week.png", text("주마다<br>달라진 형제", "새 답이 나올 때마다 다시 셉니다."), icon("calendar"), ""
    yield "about.png", text("자료와 방법,<br>그리고 모르는 것"), label, "photo"
    yield "houses.png", text("AI가 권한 제품이<br>있는 집", "먹을거리를 물은 AI 답과 식품 등록 기록을 이었습니다."), f'<div class="big born">{seal("seal", "born")}</div>', ""
    for h in scan_join.recommended():
        v = scan_join.homes()[h]
        row = "".join(f'<li class="home">{c}</li>' for c in h)
        f = scan_join.finding(h)
        line = f'<p class="find">AI가 권한 {len(scan_join.recommended()[h])}개, 상표는 <b>{len(f["brands"])}가지</b>.<br>등록 기록에는 같은 업소입니다.</p>' if f else '<p class="p">AI가 권한 제품이 있는 집</p>'
        yield f"home/{h}.png", text(e(v["name"]), e(v["area"]), f'<ol class="nos" style="--n:11">{row}</ol>{line}'), f'<div class="big born">{seal("seal", "born")}</div>', ""
    yield "404.png", text("이 주소로 등록된<br>쪽이 없습니다"), f'<div class="two"><span>{back("coin", "b", "아직 모름", "아직 모름")}</span></div>', ""
    for k, fam in d["families"].items():
        kind = "번호 앞 11자리" if fam["number"] else "화장품제조업자"
        yield f"family/{k}.png", text(f"{'번호' if fam['number'] else '제조업자'}가 같은 집", e(fam["maker"])), f'<div class="plate"><small>{kind}</small><b>{e(k)}</b></div>', ""
    for f in d["fields"].values():
        p = of(f["id"])
        if p:
            yield f"f/{f['slug']}.png", text(f"{e(f['name'])}<br>가족관계", "등록 번호로 묶은 AI 추천 제품" if f["rule"] == "number" else "제조업자가 같은 제품끼리"), shot("yondu-sagol.webp") if f["id"] == "coin" else two(p), ""
        else:
            yield f"f/{f['slug']}.png", text(e(f["name"]), "AI가 같은 수원지 이야기를 꺼냈습니다."), icon("bottle"), ""
    for q in d["questions"].values():
        p = of(q["field"])
        yield f"q/{q['slug']}.png", text(f"“{e(q['text'])}”", f"AI가 꺼낸 제품과 {'등록 업소' if load()['fields'][q['field']].get('judged') else '만든 곳'}"), two(p) if p else icon("bottle"), ""
    for p in pairs:
        a, b = (e(m[p[x]]["name"]) for x in "ab")
        yield f"pair/{p['slug']}.png", text(f"{a},<br>{b}", "번호 앞 11자리가 같습니다." if len(p["key"]) == 11 and p["key"].isdigit() else f"제조업자가 모두 {e(p['maker'])}", digits(p["key"]) if p["key"].isdigit() else ""), two(p, stamp=True), ""


def draw(todo):
    from PIL import Image
    from playwright.sync_api import sync_playwright
    css = (SRC / "style.css").read_text(encoding="utf-8").replace("url(title.woff2)", f'url({uri(ROOT / "static/fonts/title.woff2", "font/woff2")})')
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1200, "height": 630}, reduced_motion="reduce")
        for name, left, right, cls in todo:
            pg.set_content(f'<!doctype html><html lang="ko"><style>{css}{LOOK}</style><body><div class="og"><div class="l"><div class="wm">{wordmark()}</div><div class="t">{left}</div><p class="f">출처: GenRank.com, 식품안전나라</p></div><div class="r {cls}">{right}</div></div>')
            pg.evaluate("Promise.all([document.fonts.ready, ...[...document.images].map(i => i.decode())])")
            tall = pg.evaluate("(() => { const l = document.querySelector('.l'); return Math.max(l.scrollHeight - 630, l.scrollWidth - 650); })()")
            if tall > 0:
                print(f"공유 그림 {name}: 글이 {tall}px 넘침")
            path = STORE / name
            path.parent.mkdir(parents=True, exist_ok=True)
            Image.open(io.BytesIO(pg.screenshot())).convert("RGB").quantize(160).save(path, optimize=True)
        b.close()


def og_images():
    """보관해 둔 그림을 복사하고, 없는 것과 적을 글이 달라진 것만 새로 그린다. 그릴 도구가 없는 곳(매주 도는 작업)에서는 home.png로 대신한다."""
    rows, had = list(scenes()), json.loads(TEXTS.read_text(encoding="utf-8")) if TEXTS.exists() else {}
    want = {name: left for name, left, *_ in rows if name.startswith("home/")}
    todo, lost = [r for r in rows if not (STORE / r[0]).exists() or had.get(r[0]) != want.get(r[0])], []
    if todo:
        try:
            draw(todo)
            print(f"공유 그림 {len(todo)}개를 새로 그림")
            TEXTS.write_text(json.dumps(want, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
        except Exception as err:  # 도구가 없거나 브라우저가 안 뜬다
            print(f"새 공유 그림 {len(todo)}개를 그리지 못해 home.png로 대신함: {err}")
            lost = [name for name, *_ in todo]
    shutil.copytree(STORE, OUT / "og", dirs_exist_ok=True)
    for name in lost:  # 보관본을 옮긴 뒤에 덮는다. 낡은 수가 적힌 그림이 남지 않게
        (OUT / "og" / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(STORE / "home.png", OUT / "og" / name)
