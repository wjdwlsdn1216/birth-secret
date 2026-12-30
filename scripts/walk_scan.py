"""walkthrough.py가 부르는, 뒷면 번호 비추기(/scan/)의 시험. 가짜 카메라에 직접 찍은 뒷면 사진을 물려 정말로 읽힌 뒤 결과까지 가는지 본다.

카메라 시험에는 photos_raw/(저장소에 없음)와 FFmpeg(imageio-ffmpeg)가 필요하다. 없으면 그 가지를 건너뛰고 몇 가지를 건너뛰었는지 적는다.
python scripts/walk_scan.py    펼친 글과 출처의 주가 맞는지만 본다(weeks). 어긋나면 1을 돌려준다
"""
import json
import subprocess
import sys
import tempfile
import threading
from collections import Counter
from pathlib import Path

from scan_join import finding, homes, recommended
from serve import SITE, Handler, serve
from site_core import BASE
from site_scan import made

TWO, TEABAG = "2018059649858,2022085736419", "19800347002603"
CAMERA = 27  # 카메라가 있어야 하는 시험의 수


def video(folder):
    """번호가 둘인 연두링 봉지의 번호 줄이 틀 안에 오게 놓은 4:3 영상."""
    import imageio_ffmpeg
    from PIL import Image, ImageOps

    from read_score import cases
    src, (x, y, w, h), _ = next(c for c in cases() if "sagol" in c[0])
    W, H = 1280, 960
    k = W * .92 * .84 / w
    im = ImageOps.exif_transpose(Image.open(Path(__file__).resolve().parent.parent / "photos_raw" / src)).convert("RGB")
    left, top = x + w / 2 - W / 2 / k, y + h / 2 - H / 2 / k
    im.transform((W, H), Image.Transform.AFFINE, (1 / k, 0, left, 0, 1 / k, top), Image.Resampling.BICUBIC).save(folder / "back.png")
    out = folder / "back.mjpeg"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-loop", "1", "-i", str(folder / "back.png"), "-t", "2", "-r", "10", "-c:v", "mjpeg", "-q:v", "3", "-pix_fmt", "yuvj420p", str(out)], check=True)
    return out


WEEKS = """() => { const all = [...document.querySelectorAll('.said .asked, .said p.small')].flatMap((x) => x.textContent.match(/20\\d\\d-\\d\\d-\\d\\d/g) || []).sort(), from = document.querySelector('.birth .from').textContent.match(/20\\d\\d-\\d\\d-\\d\\d/g); return [all[0], all.at(-1), from[0], from.at(-1)]; }"""


def weeks(root):
    """펼친 글에 적힌 주와 출처 줄의 주가 맞는지, AI가 권한 제품이 있는 가족 번호 전부와 그 밖의 업소 셋에서 본다. 어긋난 곳을 돌려준다. 시험(test_all.py)이 다음 주를 흉내 낸 사이트에서 돌린다."""
    from playwright.sync_api import sync_playwright
    every = recommended()
    kin = [h for h, got in every.items() if any(x["kin"] for x in got)]
    out, last = [], ""
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block").new_page()
        if BASE:  # 배포할 때처럼 앞에 저장소 이름이 붙은 사이트
            pg.route(f"**{BASE}/**", lambda r: r.continue_(url=r.request.url.replace(BASE, "", 1)))
        for h in kin + [h for h in every if h not in kin][:3]:
            pg.goto("about:blank")
            pg.goto(f"{root}{BASE[1:] + '/' if BASE else ''}scan/#no={h}")
            pg.wait_for_selector(".birth .from")
            a, z, first, end = pg.evaluate(WEEKS)
            last = max(last, end)
            if (a, z) != (first, end):
                out.append(f"{h}: 펼친 글 {a}~{z}, 출처 {first}~{end}")
        pg.goto(f"{root}{BASE[1:] + '/' if BASE else ''}note/")
        if pg.locator("#finds").get_attribute("data-week") != last:
            out.append(f"수첩이 아는 주가 {last}가 아님")
        b.close()
    print(f"업소 {len(kin) + 3}곳의 펼친 글과 출처의 주를 견줌. 가장 최근 {last}. 어긋남 {len(out)}")
    return out


def label(folder, name, text, size, turn=0, shine=0):
    """번호 한 줄이 적힌 표를 그린 사진. 숫자 줄의 가운데 자리(비율)도 돌려준다. shine이 있으면 끝의 그만큼 자리를 흰빛으로 덮는다."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    W, H = size
    im = Image.new("RGB", size, "#e9e4d8")
    d, px = ImageDraw.Draw(im), round(W * .62 / len(text) / .56)
    font = ImageFont.truetype(str(next(f for f in map(Path, ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/Library/Fonts/Arial.ttf")) if f.is_file())), px)
    x, y = W * .5, H * .3
    d.text((x, y), text, fill="#222", font=font, anchor="mm")
    if shine:
        one, end, light = d.textlength(text, font=font) / len(text), x + d.textlength(text, font=font) / 2, Image.new("L", size, 0)
        ImageDraw.Draw(light).ellipse((end - one * shine, y - px, end + one * 1.5, y + px), fill=255)
        im.paste("#fff", mask=light.filter(ImageFilter.GaussianBlur(px * .08)))
    im.rotate(turn, center=(x, y), fillcolor="#e9e4d8", resample=Image.Resampling.BICUBIC).save(folder / name, quality=92)
    return folder / name, x / W, y / H


def scan_flow(pw, b, ok, shot, root, phone):
    """건너뛴 시험의 수를 돌려준다."""
    text = lambda pg, s: " ".join(pg.locator(s).first.inner_text().split())
    page, folder = root + "scan/", made()
    ver = f"scan/{folder.name}/"
    errors = []

    def fresh(browser=b, width=390, height=844, script="", **more):
        c = browser.new_context(viewport={"width": width, "height": height}, **{**phone, "service_workers": "block", **more})
        pg = c.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        if script:
            pg.add_init_script(script)
        pg.goto(page)
        return c, pg
    born = lambda pg, ms=90000: pg.locator(".birth").wait_for(timeout=ms)
    inside = lambda pg, s, bottom: (lambda x: x["y"] >= 0 and x["y"] + x["height"] <= bottom)(pg.locator(s).first.bounding_box())
    wide = lambda pg: pg.evaluate("document.documentElement.scrollWidth - innerWidth")
    hashed = lambda pg: pg.evaluate("location.hash")
    TEA = ("대상(주)기흥공장", "멸치국물내기")
    which = lambda pg: (text(pg, ".birth h2"), text(pg, ".birth .got b"))  # 크게 적힌 만든 집, 작게 적힌 읽은 제품

    def to(pg, no):
        pg.goto("about:blank")
        pg.goto(page + "#no=" + no)
        born(pg)
        pg.wait_for_timeout(400)

    def put(pg, v):
        """번호 넣기 칸에 넣고 찾는다."""
        if not pg.locator("#no").is_visible():
            pg.locator("#type").tap()
        pg.locator("#no").fill(v)
        pg.locator("#hand .go").tap()

    def back(pg):
        pg.get_by_role("button", name="처음으로").tap()
    SAVE = "Object.defineProperty(navigator, 'connection', { value: { saveData: true } });"

    # 처음 화면과 번호 넣기
    Handler.asked = []
    c, pg = fresh(script=SAVE)
    ok("비추기: 처음 화면에서 [번호 비추기]와 [번호 넣기]가 메뉴 위로 다 보임", inside(pg, "#shoot", 782) and inside(pg, "#type", 782) and inside(pg, "#view", 782))
    ok("비추기: 아래 메뉴의 [비추기]가 켜져 있음", text(pg, ".nav [aria-current]") == "비추기")
    ok("비추기: 번호 위치로 가는 링크", pg.get_by_role("link", name="번호가 어디 있나요?").get_attribute("href").endswith("/where/"))
    pg.wait_for_timeout(3500)
    ok("비추기: 데이터 절약을 켠 사람에게는 읽는 도구를 미리 받지 않음", not any("/vendor/" in x for x in Handler.asked))
    ok("비추기: 기기 밖으로 보내지 않는다고 적음", "이 기기 안에서만" in text(pg, ".safe"))
    pg.locator("#type").tap()
    ok("번호 넣기: 숫자판이 뜨는 칸", pg.locator("#no").get_attribute("inputmode") == "numeric" and pg.evaluate("document.activeElement.id") == "no")
    for v, want in (("", "비어 있습니다"), ("1980034", "지금 7자리"), ("8801007325224", "바코드 숫자로 보입니다"), ("1" * 20, "너무 깁니다")):
        put(pg, v)
        ok(f"번호 넣기: ‘{v[:13]}’ → {want}", want in text(pg, "#no-told"))
    Handler.asked = []
    put(pg, "19800347002-603")
    born(pg)
    pg.wait_for_timeout(700)
    ok("번호 전체: 만든 집이 제목이고 제품 이름은 확인 줄: " + ", ".join(which(pg)), which(pg) == TEA and text(pg, ".kicker") == "이 제품을 만든 집" and text(pg, ".birth .got").startswith("넣은 번호의 제품: ") and "경기도 용인시 기흥구" in text(pg, ".birth .where") and TEA[1] in text(pg, ".checkup .roof"))
    px = pg.evaluate("Object.fromEntries(['.birth h2', '.verdict-line', '.birth .got b'].map((s) => [s, parseFloat(getComputedStyle(document.querySelector(s)).fontSize)]))")
    most = pg.evaluate("Math.max(...[...document.querySelectorAll('.birth *')].filter((x) => x.checkVisibility() && x.textContent.trim()).map((x) => parseFloat(getComputedStyle(x).fontSize)))")
    ok(f"결과: 만든 집이 가장 크고 판정이 그다음, 제품 이름은 가장 작음 {list(px.values())}", px[".birth h2"] == most and px[".birth h2"] > px[".verdict-line"] > px[".birth .got b"])
    ok("결과: 판정과 출처까지 첫 화면 안: " + text(pg, ".verdict-line"), "AI가 권한" in text(pg, ".verdict-line") and "GenRank.com 2026-12-27 주" in text(pg, ".from") and inside(pg, ".from", pg.locator(".dock").bounding_box()["y"]) and pg.evaluate("scrollY") == 0)
    dock, nav = pg.locator(".dock").bounding_box(), pg.locator(".nav").bounding_box()
    ok("결과: 휴대폰 맨 아래에는 [다른 제품 비추기]와 [담기] 한 줄뿐이고 메뉴는 맨 위", abs(dock["y"] + dock["height"] - 844) < 2 and dock["height"] < 80 and nav["y"] + nav["height"] < 120 and pg.locator("#next-one").is_visible() and pg.locator("#keep-it").is_visible())
    ok("결과: AI 답에서 찾은 집은 숨김", not pg.locator("#tops").is_visible())
    ok("결과: 탭 제목이 만든 집과 제품 이름: " + pg.title(), pg.title().startswith(", ".join(TEA)))
    ok("결과: 등록 도장이 찍힘", pg.locator(".birth .stamp").is_visible())
    long = pg.locator(".birth").bounding_box()["height"]
    ok(f"결과: 접은 기록 칸 {long:.0f}px, 쪽 {pg.evaluate('document.documentElement.scrollHeight')}px", long < 1400 and pg.evaluate("document.documentElement.scrollHeight") < 2 * 844 + 900)  # 지금 할 일 칸(값 넷)이 들어온 뒤의 높이
    ok("결과: AI가 권한 제품의 이름이 펼치기 전에도 보이고, 한 지붕의 다른 제품이 그 아래", "투움바" in text(pg, ".picks summary") and pg.locator(".kin li:visible").count() == 3 and pg.locator(".picks").bounding_box()["y"] < pg.locator(".do-now").bounding_box()["y"] < pg.locator(".roofmates").bounding_box()["y"])
    pg.locator(".fold summary", has_text="AI가 권한 제품").tap()
    ok("결과: AI 이름, 답의 한 줄, 이은 등록명, 주", all(x in text(pg, ".said") for x in ("Gemini 3.5 Flash-Lite", "투움바 파스타 소스나 로제 소스가", "이름이 맞는 등록 제품", "청정원투움바파스타소스", "2026-12-27 주")))
    ok("결과: AI가 권한 것마다 질문과 상표의 GenRank.com 링크", pg.evaluate("[...document.querySelectorAll('.said > li')].every(x => x.querySelector('a[href*=\"/ko-kr/q/\"]') && x.querySelector('a[href*=\"/ko-kr/e/\"]'))"))
    sizes = sum((SITE / x.split("?")[0].lstrip("/")).stat().st_size for x in Handler.asked if ver in x)
    ok(f"한 번 찾을 때 받은 조각 {sizes:,}바이트", 0 < sizes <= 300_000)
    ok("찾은 번호가 서버로 가지 않음", not any(TEABAG in x or "19800347002" in x for x in Handler.asked))
    ok("주소에 번호가 남음", hashed(pg) == "#no=" + TEABAG)
    shot(pg, "scan-result")
    # 번호 고치기, 담기, 그림
    pg.get_by_role("button", name="번호 고치기").tap()
    ok("번호 고치기: 읽은 번호가 채워진 칸으로", pg.locator("#no").input_value() == TEABAG and pg.evaluate("document.activeElement.id") == "no")
    pg.locator("#hand .go").tap()
    born(pg)
    pg.locator("#keep-it").tap()
    pin = pg.evaluate("JSON.parse(localStorage.getItem('kin:scan'))[0].pin")
    ok("담기: 담은 날, 그때의 주와 개수", "담았습니다" in text(pg, ".dock .told") and pin["week"] == "2026-12-27" and pin["n"] == 2 and len(pin["names"]) == 2 and len(pin["day"]) == 10)
    pg.locator("#draw-it").tap()
    pg.locator(".todo-side figure img").wait_for()
    alt = pg.locator(".todo-side figure img").get_attribute("alt")
    ok("출생 기록 그림: " + alt[:40], all(x in alt for x in TEA) and "출처: GenRank.com" in alt and pg.evaluate("document.querySelector('.todo-side figure img').naturalWidth") == 1080)
    pg.evaluate("() => { Object.defineProperty(navigator, 'canShare', { value: () => true }); Object.defineProperty(navigator, 'share', { value: (x) => { window.sent = x.files?.[0].type || x.url; return Promise.resolve(); } }); }")
    pg.get_by_role("button", name="그림 보내기", exact=True).tap()
    ok("그림 보내기: 공유 창에 그림을 넘김", pg.evaluate("window.sent") == "image/png")
    pg.evaluate("() => { Object.defineProperty(navigator, 'share', { value: undefined }); Object.defineProperty(navigator, 'clipboard', { value: { writeText: (x) => { window.sent = x; return Promise.resolve(); } } }); }") if pg.evaluate("Object.getOwnPropertyDescriptor(navigator, 'share').configurable") else None
    back(pg)
    ok("처음으로: 담은 것이 지난 기록에 남고 탭 제목도 돌아옴", pg.locator("#shoot").is_visible() and "멸치국물내기" in text(pg, "#mine") and "담음" in text(pg, "#mine") and "멸치국물내기" not in pg.title())
    pg.go_back()
    born(pg)
    ok("뒤로 가면 결과가 다시 열리고 담은 것도 그대로", which(pg) == TEA and pg.locator("#keep-it").get_attribute("aria-pressed") == "true")
    # 수첩의 '담아 둔 집'. 수첩에 적어도 모르는 칸이 지워지지 않는다
    pg.evaluate("() => { const v = JSON.parse(localStorage.getItem('kin:scan')); v[0].pin.week = '2026-12-20'; v[0].pin.names = ['지난주에만 있던 이름', ...v[0].pin.names.slice(1)]; localStorage.setItem('kin:scan', JSON.stringify(v)); localStorage.setItem('kin:book', JSON.stringify({ later: { a: 1 } })); }")
    pg.goto(root)
    pg.locator(".nav .badge").wait_for()
    ok("메뉴의 [수첩]에 달라진 집의 수: " + text(pg, ".nav .badge"), text(pg, ".nav .badge").startswith("1"))
    ok("수첩 저장이 모르는 칸을 지우지 않음", pg.evaluate("JSON.parse(localStorage.getItem('kin:book')).later?.a") == 1)
    pg.goto(root + "note/")
    pg.locator("#finds .moved").wait_for()
    ok("수첩: 담아 둔 집, 담은 날, 주가 바뀌어 달라진 것: " + text(pg, "#finds .moved"), all(x in text(pg, "#finds") for x in ("담아 둔 집", "멸치국물내기", "대상(주)기흥공장", "에 담음", "새로 나온 이름", "빠진 이름: 지난주에만 있던 이름")))
    pg.wait_for_function("JSON.parse(localStorage.getItem('kin:scan'))[0].pin.seen === document.body.dataset.upto")
    pg.goto(root)
    pg.wait_for_timeout(500)
    ok("수첩에서 본 뒤에는 수가 사라짐", pg.locator(".nav .badge").count() == 0)
    pg.goto(root + "note/")
    pg.get_by_role("link", name="멸치국물내기 다시 열기").tap()
    born(pg)
    ok("수첩: 다시 열기", hashed(pg) == "#no=" + TEABAG)
    pg.goto(root + "note/")
    pg.get_by_role("button", name="멸치국물내기 빼기").tap()
    ok("수첩: 빼기", pg.locator("#finds > ul").count() == 0)
    # 가족 자료만 새 주가 된 뒤: 펼친 글과 출처의 주가 같고, 앞 주에 담은 집은 수첩에서 견준다
    def later(route):
        r = route.fetch()
        x = r.json()
        for h in x.values():
            for m in h.get("m", []):
                if "c" in m:
                    m["c"][2] = m["q"][0][3] = "2027-01-03"
        route.fulfill(response=r, json=x)
    pg.route("**/scan/*/h/*.json", later)
    pg.goto("about:blank")
    to(pg, TWO.split(",")[0])
    a, z, first, end = pg.evaluate(WEEKS)
    ok(f"가족 자료만 새 주가 되어도 출처의 주가 펼친 글과 같음: {first}~{end}", (a, z) == (first, end) and end == "2027-01-03")
    pg.unroute("**/scan/*/h/*.json")
    # 번호로 확인한 등록과 이름으로만 이은 등록, 위치가 여러 곳인 업소
    pg.goto("about:blank")
    to(pg, "20200401439")
    ok("번호를 확인한 등록과 이름만 맞춰 이은 등록을 나눠 적음", any("번호를 확인한 등록 제품: " in x and "이름만 맞춰 이은 등록 제품: " in x for x in pg.locator(".said > li").all_text_contents()))
    to(pg, "20130174451")
    ok("위치가 여러 곳으로 적힌 업소는 하나로 단정하지 않음: " + text(pg, ".birth .where"), "경상북도 영천시, 대구광역시 달서구 등 3곳" in text(pg, ".birth .where"))
    # 여러 꼴로 넣은 번호
    one, two = TWO.split(",")
    for v, want in ((f"F1) {one}", one), (f"F1) {one} / F2) {two}", TWO), (f"F1: {one}\u3000F2: {two}", TWO), (f"품목보고번호 {one[:11]}-{one[11:]}", one)):
        pg.goto("about:blank")
        pg.goto(page)
        put(pg, v)
        born(pg)
        ok(f"번호 넣기: ‘{v}’", hashed(pg) == "#no=" + want)
    pg.goto("about:blank")
    pg.goto(page)
    put(pg, f"{one}, 12345678901234")
    born(pg)
    ok("둘 가운데 하나만 등록이면 찾은 것을 보이고 못 찾은 번호를 알림", hashed(pg) == "#no=" + one and "12345678901234: 앞 11자리로 등록된 업소가 없습니다" in text(pg, ".birth"))
    # 앞 11자리만, AI가 권한 제품이 없는 집, 가족 자료가 있는 집, 없는 번호
    to(pg, "20100543066")
    ok("앞 11자리만: 업소와 AI가 권한 제품 12개, 뒷번호 칸", "오케이에프음료" in text(pg, ".birth h2") and "12개" in text(pg, ".verdict-line") and "뒷번호까지 넣으면" in text(pg, ".tailbox"))
    # 찾은 것: 업소 이름 바로 아래. 수는 자료와 같고, 상표가 하나뿐인 집에는 없다
    f = finding("20100543066")
    say = text(pg, ".finding")
    ok("찾은 것: " + text(pg, ".finding .find"), all(x in say for x in (f"상표가 {len(f['brands'])}가지", f"권한 답 {f['told']}편", f"적은 답은 {f['named']}편", "상표는 달라도, 등록 기록에는 같은 업소입니다", f["call"])) and "이름의 첫 낱말이 다르면" not in say and pg.evaluate("document.querySelector('.birth header').nextElementSibling.className") == "finding" and inside(pg, ".finding .find", pg.locator(".dock").bounding_box()["y"]))
    pg.locator(".finding .how summary").tap()
    ok("찾은 것: 세는 법은 접혀 있고, 펴면 규칙과 상표 전부", all(x in text(pg, ".finding .how") for x in ("이름의 첫 낱말이 다르면", *f["brands"])))
    ok("뒷번호를 모르면 칸 이름과 담기 단추가 그렇게 말함", text(pg, ".price-now .a b") == "손에 든 제품(뒷번호 미확인)" and text(pg, "#keep-it") == "이 집 담기")
    ok("보기 결과는 진짜 결과가 나오면 물러남", not pg.locator("#example").count())
    # 지금 할 일: AI가 권한 제품 하나를 골라 그 자리에서 100ml 값을 견주고, 담으면 값이 함께 남는다
    set4 = lambda *v: [pg.locator(f".price-now [data-n={n}]").fill(x) for n, x in zip(("pa", "ca", "pb", "cb"), v)]
    ok("지금 할 일: 견줄 제품이 AI가 권한 것 전부", pg.locator("#now-with option").all_text_contents() == [x["names"][0][1] for x in recommended()["20100543066"]] and pg.locator("[name=now-by]:checked").input_value() == "ml")
    pg.locator("#now-with").select_option("환타 제로 상큼 피치")
    set4("1500", "500", "1200", "")
    ok("지금 할 일: 용량이 비면 고를 쪽을 말하지 않음", text(pg, ".price-now .pick") == "" and "용" not in text(pg, ".price-now .pick"))
    set4("1500", "500", "1200", "300")
    ok("지금 할 일: " + text(pg, ".price-now .pick"), text(pg, ".price-now .pick") == "손에 든 제품이 100ml에 100원 쌉니다." and "100ml에 손에 든 제품 300원, 환타 제로 상큼 피치 400원" in text(pg, ".price-now .sum"))
    set4("1500", "500", "900", "300")
    ok("지금 할 일: 같은 값이면 싼 쪽을 말하지 않음", text(pg, ".price-now .pick") == "둘은 100ml에 같은 값입니다.")
    set4("1500", "0", "900", "300")
    ok("지금 할 일: 0은 받지 않음", text(pg, ".price-now .pick") == "" and "0보다 큰" in text(pg, ".price-now .sum"))
    set4("2000", "250", "900", "300")
    pg.locator("#keep-it").tap()
    pay = pg.evaluate("JSON.parse(localStorage.getItem('kin:scan'))[0].pay")
    ok("지금 할 일: 담으면 넣은 값도 함께 남음", "값도 함께 담았습니다" in text(pg, ".dock .told") and (pay["a"], pay["b"], pay["by"], pay["nb"]) == (8, 3, "ml", "환타 제로 상큼 피치"))
    pg.goto(root + "note/")
    ok("수첩: 담은 집에 그때 값", "손에 든 제품(뒷번호 미확인): 100ml에 800원" in text(pg, "#finds") and "환타 제로 상큼 피치: 100ml에 300원" in text(pg, "#finds"))
    to(pg, "20100543066")
    ok("다시 열면 고른 제품과 양이 채워져 있고 지난 값을 말함", pg.locator("#now-with").input_value() == "환타 제로 상큼 피치" and pg.locator("[data-n=ca]").input_value() == "250" and pg.locator("[data-n=pa]").input_value() == "" and "지난번" in text(pg, ".price-now .sum"))
    pg.goto(page + "#no=20080395120774")
    born(pg)
    ok("제품까지 알면 칸 이름이 그 제품: " + text(pg, ".price-now .a b"), text(pg, ".price-now .a b") == text(pg, ".birth .got b") != "" and text(pg, "#keep-it") == "담기" and "서울우유 커피타운" not in pg.locator("#now-with option").all_text_contents())
    # 업소 쪽의 같은 칸
    pg.goto(root + "home/20080395120/")
    ok("업소 쪽: 값 칸은 비어 있고 견줄 제품은 AI가 권한 것 전부", pg.locator("#now-with option").all_text_contents() == [x["names"][0][1] for x in recommended()["20080395120"]] and pg.locator(".price-now [data-n]").evaluate_all("(v) => v.every((x) => !x.value)"))
    pg.locator("#now-with").select_option("맥심 T.O.P")
    set4("1500", "500", "1200", "300")
    ok("업소 쪽: 비추기 결과와 같은 셈: " + text(pg, ".price-now .pick"), text(pg, ".price-now .pick") == "손에 든 제품이 100ml에 100원 쌉니다." and "맥심 T.O.P 400원" in text(pg, ".price-now .sum"))
    pg.locator("[name=now-by][value=g]").check(force=True)
    ok("업소 쪽: g으로 바꾸면 100g 값", "100g에" in text(pg, ".price-now .pick") and "용량(g)" in text(pg, ".price-now .a"))
    pg.goto(page)
    ok("비추기 전에는 보기 결과가 글로 보임", all(x in text(pg, "#example") for x in ("비추면 이렇게 나옵니다", "(주)서울에프엔비 횡성지점", "지금 할 일")))
    to(pg, "20100543066")
    pg.locator("#keep-it").tap()  # 뒤의 지난 기록 시험에 끼지 않게 뺀다
    ok("인용이 빈 답은 까닭을 적고, 인용에 기호가 남지 않음", pg.evaluate("[...document.querySelectorAll('.birth .ask')].every(x => { const q = x.querySelector('blockquote'); return q ? q.textContent.length > 4 && !/&\\w+;|\\(\\[|\\|/.test(q.textContent) : x.textContent.includes('옮길 문장이 없습니다'); })"))
    lone = next((h, v) for h, v in homes().items() if h not in recommended() and v["n"] > 60 and v["area"] and v.get("old") and v["items"][0][1].startswith(h))
    to(pg, lone[1]["items"][0][1])
    say = text(pg, ".verdict-line")
    ok("권한 제품이 없는 집: 있는 것부터 말함: " + say, "등록돼 있습니다" in say and "이 제품 말고도" in say and "없습니다" not in say and "가장 오래된 등록은" in text(pg, ".birth") and "아직 이어지지 않았습니다" in text(pg, ".birth") and inside(pg, ".from", pg.locator(".dock").bounding_box()["y"]))
    first = lone[1]["items"][0][0].split()
    kin = pg.locator(".kin li:visible a").all_text_contents()
    ok("권한 제품이 없는 집: 한 지붕의 다른 제품 다섯이 펼치지 않아도 보임: " + ", ".join(kin), len(kin) == 5 and " ".join(first) not in kin and all(any(" ".join(i[0].split()) == k for i in lone[1]["items"]) for k in kin))
    ok("권한 제품이 없는 집: 찾은 것 줄은 없고, 다른 제품과 맞대기로 이어 줌", not pg.locator(".finding").count() and "AI가 권한 것은 없습니다" in text(pg, ".do-now") and "/check/#a=" in pg.locator(".do-now a").get_attribute("href"))
    part = text(pg, ".rest-of summary") == f"더 보기 등록 제품 {lone[1]['n']:,}개 가운데 일부"  # 펼치기 전부터 보여야 한다
    pg.locator(".rest-of summary").tap()
    ok("권한 제품이 없는 집: 나머지는 펼치면 나오고, 일부라고 적음", pg.locator(".kin li:visible").count() > 5 and part)
    pg.locator(".rest-of summary").tap()
    shot(pg, "scan-plain")
    for no, least in ((lone[1]["items"][0][1], 3), (TEABAG, 0), ("19800347002", 0)):  # 작은 휴대폰에서도 첫 화면에 만든 집, 판정, 그리고 한 지붕의 제품이나(권한 것이 없는 집) AI가 권한 제품의 이름(있는 집)
        pg.set_viewport_size({"width": 375, "height": 667})
        to(pg, no)
        low = pg.locator(".dock").bounding_box()["y"]
        seen = pg.evaluate("(low) => [...document.querySelectorAll('.kin li')].filter((x) => x.checkVisibility() && x.getBoundingClientRect().bottom <= low).length", low)
        ok(f"375x667 {no}: 첫 화면에 만든 집, 판정, 한 지붕의 제품 {seen}개", inside(pg, ".birth h2", low) and inside(pg, ".verdict-line", low) and (seen >= least if least else inside(pg, ".picks summary", low)))
    pg.set_viewport_size({"width": 390, "height": 844})
    single = next(h for h, v in homes().items() if v["n"] == 1 and h not in recommended() and v["items"][0][1].startswith(h))
    to(pg, homes()[single]["items"][0][1])
    ok("제품이 하나뿐인 집: 그렇게 말하고 빈 목록이나 같은 업소라는 말을 두지 않음", "이것 하나입니다" in text(pg, ".verdict-line") and not pg.locator(".roofmates").count() and "같은 업소" not in text(pg, ".birth"))
    # AI가 권한 제품이 한 지붕의 다른 제품에 또 나오지 않는다. 가족 자료에서 온 것이 있는 업소 전부와, 번호가 둘인 봉지
    pieces, twice, both = {}, [], []
    for f in (folder / "h").glob("*.json"):
        pieces |= json.loads(f.read_text(encoding="utf-8"))
    bare = lambda t: t.lstrip("0") or "0"
    for no in [h for h, v in pieces.items() if any("c" in m for m in v.get("m", []))] + [TWO]:
        to(pg, no)
        for h in {x[:11] for x in no.split(",")}:
            named = {bare(r[1]) for m in pieces[h].get("m", []) for r in m["r"]}
            both += [h for i in pieces[h]["i"] if not i[3] and bare(i[1]) in named]  # 표시가 없어 예전에는 두 번 나오던 것
            twice += [h + t for t in pg.evaluate("(h) => [...document.querySelectorAll('.kin a')].map((a) => a.hash.slice(4)).filter((x) => x.startsWith(h)).map((x) => x.slice(11))", h) if bare(t) in named]
    ok(f"AI가 권한 제품은 한 지붕의 다른 제품에 또 나오지 않음(걸러야 할 것이 있는 업소 {len(set(both))}곳) {twice[:3] or ''}", both and not twice)
    ok("업소가 둘이면 두 업소가 같다는 말로 읽히지 않게 적음", "번호 앞 11자리가 같은 제품끼리는" in text(pg, ".birth") and "같은 업소입니다" not in text(pg, ".birth"))
    # 이름이 같은 두 업소, 받아 둔 것이 몇 개 안 되는 업소, 0이 붙은 같은 번호, 이름이 빈 등록
    seen = {}
    for h, v in pieces.items():
        if v["c"] > 1 and "m" not in v:
            seen.setdefault(v["n"], []).append(h)
    pair = next(x for x in seen.values() if len(x) > 1)[:2]
    to(pg, ",".join(pair))
    heads = pg.locator(".roofmates h3").all_inner_texts()
    ok("이름이 같은 두 업소는 번호로 가름: " + text(pg, ".birth h2"), all(h in text(pg, ".birth h2") for h in pair) and len(heads) == len(set(heads)) == 2)
    back(pg)
    ok("지난 기록: 업소가 둘이면 등록 제품 수를 더함", f"등록 제품 {sum(pieces[h]['c'] for h in pair):,}개" in text(pg, "#mine li"))
    few = next(h for h, v in pieces.items() if len(v["i"]) <= 3 and len(v["i"]) < v["c"] and "m" not in v)
    to(pg, few)
    ok(f"받아 둔 것이 적은 업소({few}): 일부라고 바로 보임", pg.locator(".rest-of").count() == 0 and f"등록 제품 {pieces[few]['c']}개 가운데 일부입니다" in text(pg, ".roofmates .part"))
    pg.goto("about:blank")
    pg.goto(page)
    put(pg, f"{TEABAG} / {TEABAG[:11]}-0603 / {TEABAG[:11]}")
    born(pg)
    ok("603과 0603, 앞 11자리를 함께 넣어도 한 제품", hashed(pg) == "#no=" + TEABAG and pg.locator(".checkup .roof").count() == 1)
    pg.goto("about:blank")
    pg.goto(page + f"#no={TEABAG[:11]}0603")
    born(pg)
    pg.wait_for_timeout(300)
    was = pg.evaluate("history.length")
    ok("0이 붙은 주소로 열면 바른 주소로 바뀌고 뒤로 갈 자리가 늘지 않음", hashed(pg) == "#no=" + TEABAG and was == pg.evaluate("history.length") and pg.evaluate("performance.getEntriesByType('navigation')[0].type") == "navigate")
    blank = next((h, i) for h, v in pieces.items() for i in v["i"] if not i[0].strip())
    to(pg, blank[0] + blank[1][1])
    good = text(pg, ".birth .got b") == "이름이 적히지 않은 등록" and not pg.locator(".tailbox").count()
    to(pg, blank[0])
    pg.locator(".rest-of summary").tap()
    ok("이름이 빈 등록: 없는 번호라고 하지 않고, 빈 링크를 두지 않음", good and "이름이 적히지 않은 등록" in pg.locator(".kin a").all_inner_texts() and all(x.strip() for x in pg.locator(".kin a").all_inner_texts()))
    to(pg, lone[1]["items"][0][1])
    if pg.locator(".fold", has_text="있는 업소").count():
        pg.locator(".fold summary", has_text="있는 업소").tap()
        pg.locator(".fold", has_text="있는 업소").locator(".under a").first.tap()
        pg.wait_for_function("(document.querySelector('.verdict-line')?.textContent || '').includes('AI가 권한')")
    ok("같은 유형의 다른 집으로 가면 AI가 권한 제품이 있음", pg.locator(".said > li").count() >= 1)
    to(pg, "20240683424161")
    ok("번호 끝까지 읽어 조각에 없는 제품도 이름이 나옴: " + ", ".join(which(pg)), which(pg)[0] == "(주)선제" and "황태" in which(pg)[1])
    to(pg, one)
    fam = root + f"family/{one[:11]}/"
    names = pg.evaluate("[...document.querySelectorAll('.said h4')].map(x => x.textContent)")
    ok("가족 자료가 있는 집: 같은 제품과 답 수: " + ", ".join(names), set(names) == {"해통령", "샘표 연두", "시크릿코인"} and all(x in pg.locator(".said").text_content() for x in ("AI 답 38편", "AI 답 6편", "AI 답 12편")))
    ok("여러 주의 답을 센 집은 출처에 첫 주부터 적음: " + text(pg, ".from"), "2026-10-25~2026-12-27 주" in text(pg, ".from"))
    pg.get_by_role("link", name="이 번호로 묶은 가족 보기").tap()
    pg.wait_for_url(fam)
    ok("가족 쪽에서 비추기 결과로 돌아가는 길", all(n in pg.locator("main").inner_text() for n in names) and pg.locator(f"a[href$='/scan/#no={one[:11]}']").count() == 1)
    to(pg, "1980034700299999")
    ok("업소는 맞고 뒷번호가 없는 번호: 그렇게 적고 다시 넣게 함", "99999로 등록된 제품은 이 기록에 없습니다" in text(pg, ".tailbox") and "업소까지만 보입니다" in text(pg, ".birth .got"))
    pg.locator(".tailbox input").fill("88888")
    pg.get_by_role("button", name="제품 확인").tap()
    ok("뒷번호가 틀리면 까닭", "88888로 등록된 제품이 없습니다" in text(pg, ".tailbox [role=status]"))
    pg.locator(".tailbox input").fill("603")
    pg.get_by_role("button", name="제품 확인").tap()
    pg.wait_for_function("document.querySelector('.birth .got b')?.textContent === '멸치국물내기'")
    ok("뒷번호를 넣으면 제품이 나옴", hashed(pg) == "#no=" + TEABAG)
    pg.goto("about:blank")
    pg.goto(page + "#no=12345678901234")
    pg.locator("#no-told.err").wait_for()
    ok("등록에 없는 번호: 까닭이 칸 바로 아래에", "등록된 업소가 없습니다" in text(pg, "#no-told") and pg.locator("#no").input_value() == "12345678901234" and 0 <= pg.locator("#no-told").bounding_box()["y"] - pg.locator("#no").bounding_box()["y"] - pg.locator("#no").bounding_box()["height"] < 20 and not pg.locator("#help").is_visible())
    shot(pg, "scan-none")
    put(pg, "20040020008-2397")
    pg.wait_for_function("document.querySelector('#no-told').textContent.includes('건강기능식품의 번호')")
    pg.locator("#no-told a").tap()
    pg.wait_for_url("**/family/20040020008/")
    ok("건강기능식품 번호: 그 번호의 가족 쪽으로", True)
    pg.goto("about:blank")
    pg.goto(page + "#no=20080395120")
    pg.get_by_role("link", name="이 집의 쪽 열기").tap()
    pg.wait_for_url("**/home/20080395120/")
    ok("결과에서 그 업소의 쪽으로: " + text(pg, "h1"), pg.locator(".said blockquote").count() > 0 and pg.locator('a[href$="/family/20080395120/"]').count() == 1)
    pg.get_by_role("link", name="이 집 번호로 열기").tap()
    pg.locator("#record .birth").wait_for()
    ok("업소의 쪽에서 비추기 결과로", hashed(pg) == "#no=20080395120")
    c.close()

    # 보기 제품: 미리 읽어 둔 결과를 바로, 원하면 정말 읽는다. 도구는 한가할 때 미리 받는다
    c, pg = fresh(script="window.moved = 0; new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.moved += e.value; }).observe({ type: 'layout-shift', buffered: true });")
    pg.wait_for_function("() => performance.getEntriesByType('resource').some(x => x.name.includes('eng.traineddata'))", timeout=15000)
    ok("비추기: 읽는 도구는 화면이 뜬 뒤 한가할 때 미리 받음", True)
    pg.locator("#try").tap()
    born(pg, 5000)
    pg.wait_for_timeout(800)
    moved = pg.evaluate("window.moved")
    ok(f"보기 제품: 바로 결과가 나오고 미리 읽어 둔 것이라고 적음. 화면 밀림 {moved:.3f}", hashed(pg) == "#no=" + TEABAG and "미리 읽어 둔 결과" in text(pg, ".birth .banner") and text(pg, ".birth .got").startswith("보기 제품: ") and moved < .1)
    ok("결과: 읽은 번호 줄 사진과 견주라는 말", pg.locator(".proof canvas").is_visible() and "포장의 번호와 같은지 견주세요" in text(pg, ".proof"))
    shot(pg, "scan-sample")
    Handler.asked = []
    pg.get_by_role("button", name="이 사진을 지금 읽혀 보기").tap()
    pg.wait_for_function("document.querySelector('#scope').dataset.state === 'sample'")
    ok("읽는 중: 초점이 [그만두기]에", pg.evaluate("document.activeElement.id") == "stop")
    born(pg)
    # 읽는 손질: steady가 정말 쓴 (손질, 각도)를 적어 두고, 늘여 읽은 그림이 제 모양과 제자리로 돌아오는지 본다
    tries = pg.evaluate("""async ([src, cx, cy, w]) => {
      const im = new Image(); im.src = src; await im.decode();
      const W = w / .8, box = { x: cx - W / 2, y: cy - W / 12, w: W, h: W / 6 }, next = scanRead.nine(box), log = [];
      await scanRead.steady(im, (i, t) => {
        if (!i) { const add = t.add; t.add = (f, r) => { log.push([r.way, Math.round(r.turn * 100)]); add(f, r); }; t.decide = () => null; Object.defineProperty(t, 'hits', { get: () => 1 }); }
        return next(i);
      }, 9);
      const fat = scanRead.WAYS.find((x) => x[2] > 1), out = [];
      for (const way of fat ? [fat, [fat[0], fat[1], 1]] : []) {
        const r = await scanRead.look(im, box, way), at = { x0: r.raw.width * .2, x1: r.raw.width * .8, y0: r.raw.height * .6, y1: r.raw.height * .9 }, cut = scanRead.snip(r, at), a = scanRead.around(r, at);
        const whole = scanRead.snip(r, { x0: 0, y0: 0, x1: r.raw.width, y1: r.raw.height });
        out.push({ raw: r.raw.width / r.raw.height, whole: whole.width / whole.height, cut: cut.width / cut.height, x: a.x + a.w / 2, y: a.y + a.h / 2, w: a.w });
      }
      return { log, out, H: box.h };
    }""", [pg.evaluate("JSON.parse(document.querySelector('#scan-set').textContent).samples.teabag.src"), 496, 814, 445])
    ok(f"읽는 손질: 아홉 번의 (손질, 각도) 짝이 모두 다름 {tries['log'][:2]}…", len(tries["log"]) == 9 == len({tuple(x) for x in tries["log"]}))
    long, flat = tries["out"]
    ok(f"읽는 손질: 늘여 읽은 줄도 오려 보일 때는 원래 모양 (가로세로 비 {long['raw']:.1f} → {long['whole']:.1f}, 그냥 읽은 것 {flat['whole']:.1f})", long["raw"] > flat["raw"] * 1.5 and abs(long["whole"] / flat["whole"] - 1) < .03)
    ok(f"읽는 손질: 늘여 읽어도 번호 줄의 자리가 같음 (세로 {long['y']:.1f}, {flat['y']:.1f})", all(abs(long[k] - flat[k]) < tries["H"] * .03 for k in "xyw"))
    ok("보기 제품: 정말 읽어도 같은 번호", hashed(pg) == "#no=" + TEABAG and "1980034700" in pg.evaluate("scanState().words") and not pg.locator(".birth .banner").count() and pg.locator(".proof canvas").count() == 1)
    back(pg)
    pg.locator("[data-sample=yeonduring]").tap()
    born(pg)
    pg.get_by_role("button", name="이 사진을 지금 읽혀 보기").tap()
    pg.wait_for_function("document.querySelector('#scope').dataset.state === 'sample'")
    born(pg)
    ok("번호가 둘인 봉지: 정말 읽어 둘 다 나옴", set(hashed(pg)[4:].split(",")) == set(TWO.split(",")) and text(pg, ".kicker") == "번호에 적힌 집 2곳" and all(x in text(pg, ".birth h2") for x in ("빅마마씨푸드(주)F1", "빅마마씨푸드(주)F2")) and all(x in text(pg, ".birth") for x in ("번호가 둘이면", "빅마마씨푸드(주)F1", "빅마마씨푸드(주)F2")) and pg.locator(".proof canvas").count() == 2)
    # 사진으로: 같은 조각을 사진인 척 올린다
    ok("사진으로: 카메라만 뜨지 않게 고르기 창을 막지 않음", pg.locator("#file").get_attribute("capture") is None)
    back(pg)
    pg.locator("#file").set_input_files(str(SITE / "scan" / "teabag.webp"))
    born(pg)
    ok("사진으로: 짚지 않아도 훑어서 찾음", hashed(pg) == "#no=" + TEABAG)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for name, size in (("3:4", (1500, 2000)), ("9:16", (1440, 2560)), ("4:3", (2000, 1500))):  # 세로로 긴 사진에서도 짚은 자리가 어긋나지 않는다
            f, fx, fy = label(tmp, "tall.jpg", TEABAG, size)
            back(pg)
            pg.locator("#file").set_input_files(str(f))
            pg.wait_for_function("document.querySelector('#scope').dataset.state === 'photo'")
            v = pg.locator("#view").bounding_box()
            same = abs(v["width"] / v["height"] - size[0] / size[1]) < .01
            pg.locator("#view").scroll_into_view_if_needed()
            v = pg.locator("#view").bounding_box()
            pg.touchscreen.tap(v["x"] + v["width"] * fx, v["y"] + v["height"] * fy)
            a = pg.evaluate("(() => { const a = document.querySelector('#aim').getBoundingClientRect(), v = document.querySelector('#view').getBoundingClientRect(); return v.width ? [(a.left + a.width / 2 - v.left) / v.width, (a.top + a.height / 2 - v.top) / v.height] : null; })()")
            born(pg)
            ok(f"사진으로 {name}: 통째로 보이고, 짚은 자리에 틀이 가서 읽음", same and (a is None or (abs(a[0] - fx) < .02 and abs(a[1] - fy) < .02)) and hashed(pg) == "#no=" + TEABAG)
        # 업소까지만: 등록되지 않은 뒷번호가 찍힌 사진
        back(pg)
        pg.locator("#file").set_input_files(str(label(tmp, "part.jpg", "1980034700299999", (1500, 1100), 3)[0]))
        born(pg)
        ok("업소까지만 읽히면 제품을 말하지 않고 뒷번호를 사람이 고르게 함", hashed(pg) == "#no=19800347002" and text(pg, ".kicker") == "업소까지만 찾았습니다" and "포장을 보고 골라 주세요" in text(pg, ".tailbox") and "‘번호 확인’에서 고릅니다" in text(pg, ".birth .got") and pg.locator(".proof canvas").count() == 1)
        shot(pg, "scan-part")
        # 빛이 번호 끝을 덮은 사진: 남은 숫자로 다른 제품을 말하지 않는다
        back(pg)
        pg.locator("#file").set_input_files(str(label(tmp, "shine.jpg", TEABAG, (1500, 1100), 0, 2)[0]))
        born(pg)
        ok("번호 끝이 빛에 날아가면 업소까지만", hashed(pg) == "#no=19800347002" and text(pg, ".kicker") == "업소까지만 찾았습니다")
        # 번호가 둘인데 하나만 정해진 사진
        back(pg)
        pg.locator("#file").set_input_files(str(label(tmp, "more.jpg", TWO.split(",")[0] + " / 2099999999912", (2600, 1500))[0]))
        born(pg)
        ok("번호가 둘인데 하나만 정해지면 하나 더 있을 수 있다고 적음: " + hashed(pg), hashed(pg) == "#no=" + TWO.split(",")[0] and "번호가 하나 더 적혀 있을 수 있습니다" in text(pg, ".birth"))
    back(pg)
    pg.locator("#file").set_input_files(str(SITE / "og" / "note.png"))
    pg.wait_for_function("document.querySelector('#help').textContent.includes('짚으세요')", timeout=90000)
    ok("번호가 없는 사진: 짚어 보라고 안내", pg.locator("#small").is_visible() and pg.locator("#help button", has_text="번호 넣기").is_visible())
    pg.locator("#stop").tap()
    pg.locator("#file").set_input_files(files=[{"name": "a.jpg", "mimeType": "image/jpeg", "buffer": b"not a photo"}])
    pg.wait_for_function("document.querySelector('#help').textContent.includes('열리지 않습니다')")
    ok("사진이 아닌 파일: 까닭과, 바로 아래 다른 길", pg.locator("#pick").is_visible() and pg.locator("#type").is_visible())
    # 도구가 읽다가 죽으면 새로 켠다
    pg.evaluate("scanRead.warm().then((w) => { w.recognize = () => Promise.reject(new Error('죽음')); })")
    pg.evaluate("location.hash = '#try'")
    born(pg)
    pg.get_by_role("button", name="이 사진을 지금 읽혀 보기").tap()
    pg.locator("#help .go").wait_for()
    told = text(pg, "#help")
    pg.locator("#help .go").tap()
    born(pg)
    ok("도구가 읽다가 멈추면 까닭을 알리고, 다시 받기에서 새로 켜서 읽음", "번호 읽는 도구" in told and "읽다가 멈춤" in told and hashed(pg) == "#no=" + TEABAG)
    c.close()

    # 못 받을 때: 도구, 조각, 느린 망
    c, pg = fresh(script=SAVE)
    Handler.broken = {"eng.traineddata": 503}
    pg.locator("#file").set_input_files(str(SITE / "scan" / "teabag.webp"))
    pg.locator("#help .go").wait_for()
    ok("도구를 못 받음: 까닭과 다시 받기, 번호 넣기: " + text(pg, "#help p"), "번호 읽는 도구를 쓰지 못했습니다(응답 503)" in text(pg, "#help") and pg.locator("#help button", has_text="번호 넣기").is_visible())
    shot(pg, "scan-engine-fail")
    Handler.broken = {}
    pg.locator("#help .go").tap()
    born(pg)
    ok("다시 받으면 이어서 읽음", hashed(pg) == "#no=" + TEABAG)
    c.close()
    for name, bad, why in (("i.json", 500, "응답 500"), ("h/", "{깨진", "자료가 깨져 있음")):
        c, pg = fresh()
        Handler.broken = {ver + name: bad}
        put(pg, TEABAG)
        pg.locator("#help .go").wait_for()
        good = "등록 기록을 받지 못했습니다" in text(pg, "#help") and why in text(pg, "#help")
        Handler.broken = {}
        pg.locator("#help .go").tap()
        born(pg)
        ok(f"조각 {name}을 못 받음: {why}, 다시 받으면 결과", good and which(pg) == TEA)
        c.close()
    for how, bad in (("옛 조각이 사라짐", 404), ("색인에는 있는데 조각에 없음", '{"1": {}}')):
        c, pg = fresh()
        Handler.broken = {ver + "h/": bad}
        put(pg, TEABAG)
        pg.locator("#help .go").wait_for()
        ok(f"{how}: 없는 번호라고 하지 않고 새로 고치라고 함: " + text(pg, "#help p"), text(pg, "#help .go") == "새로 고치기" and "등록된 업소가 없습니다" not in text(pg, "#scope"))
        Handler.broken = {}
        c.close()
    c, pg = fresh(script=SAVE)
    Handler.slow = {ver + "h/": 23}
    put(pg, TEABAG)
    pg.wait_for_timeout(3600)
    ok("느린 망: 3초 뒤 느리다고 알림", "느립니다" in text(pg, "#now"))
    pg.locator("#help .go").wait_for(timeout=25000)
    good = "20초 동안 답이 없음" in text(pg, "#help")
    Handler.slow = {}
    pg.locator("#help .go").tap()
    born(pg)
    ok("20초 넘게 답이 없으면 그만두고, 다시 받으면 결과", good and which(pg) == TEA)
    c.close()
    # 끊겨도 지난 기록과 도구는 열린다
    c, pg = fresh(service_workers="allow", script=SAVE)
    pg.evaluate("navigator.serviceWorker.ready.then(() => new Promise(r => navigator.serviceWorker.controller ? r() : navigator.serviceWorker.addEventListener('controllerchange', r)))")
    Handler.asked = []
    pg.locator("#file").set_input_files(str(SITE / "scan" / "teabag.webp"))
    born(pg)
    ok("도구는 한 파일을 한 번만 받음", sorted(Counter(x for x in Handler.asked if "/vendor/" in x).values()) == [1] * 4)
    pg.wait_for_timeout(500)
    ok("도구는 따로 보관함: " + ", ".join(pg.evaluate("caches.keys()")), any(k.startswith("kin-tool-") for k in pg.evaluate("caches.keys()")))
    Handler.dead = True
    to(pg, TEABAG)
    ok("끊긴 뒤에도 지난 결과가 주소로 열림", which(pg) == TEA)
    back(pg)
    pg.locator("#file").set_input_files(str(SITE / "scan" / "teabag.webp"))
    try:
        born(pg)
        ok("끊긴 뒤에도 도구가 돌아 읽음", hashed(pg) == "#no=" + TEABAG)
    except Exception:
        ok("끊긴 뒤에도 도구가 돌아 읽음: " + text(pg, "#now") + text(pg, "#help"), False)
    Handler.dead = False
    c.close()

    # 카메라가 막혔거나 없거나, 쪽 안에서 켤 수 없는 브라우저
    for how, script, want in (("거절", "", "허용되지 않았습니다"), ("없음", "navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('', 'NotFoundError'))", "카메라를 찾지 못했습니다"), ("다른 앱이 씀", "navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('', 'NotReadableError'))", "다른 앱이 카메라를"), ("켤 수 없는 브라우저", "Object.defineProperty(navigator, 'mediaDevices', { value: undefined })", "쪽 안에서 카메라를 켜지 못합니다")):
        c, pg = fresh(script=script or "navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('', 'NotAllowedError'))")
        pg.locator("#shoot").tap()
        pg.locator("#help p").first.wait_for()
        ok(f"카메라 {how}: 까닭, 바로 아래 [사진으로]와 [번호 넣기]. 같은 단추가 둘 나오지 않음", want in text(pg, "#help") and all(pg.get_by_role("button", name=x, exact=True).count() == 1 for x in ("사진으로", "번호 넣기")))
        c.close()

    # 폭 넷에서 넘침과 누르는 칸
    for w, h in ((320, 640), (390, 844), (768, 1024), (1280, 800)):
        c, pg = fresh(width=w, height=h, **({"is_mobile": False, "has_touch": False} if w > 700 else {}))
        first = wide(pg)
        seen = pg.locator(".phone img").is_visible()
        pg.goto(page + "#no=" + TWO)
        born(pg)
        pg.wait_for_timeout(700)
        low = pg.evaluate("[...document.querySelectorAll('#record a, #record button, #record summary, #record input:not([type=radio])')].filter(x => x.offsetParent && x.getBoundingClientRect().height < 44).map(x => x.textContent)")
        ok(f"{w}px: 가로 넘침 없음, 누르는 칸 44px부터{', QR이 보임' if w >= 900 else ''} {low[:3] or ''}", first <= 0 and wide(pg) <= 0 and not low and seen == (w >= 900))
        shot(pg, f"scan-{w}")
        c.close()

    # 좁은 휴대폰에서 글자를 두 배로 키운 사람: 업소 이름이 두 줄을 넘지 않고 판정까지 첫 화면에
    huge = pw.chromium.launch(args=["--blink-settings=defaultFontSize=32"])
    c, pg = fresh(huge, width=320, height=640)
    for no in (TEABAG, lone[1]["items"][0][1]):
        to(pg, no)
        rows = pg.evaluate("(() => { const r = document.createRange(); r.selectNodeContents(document.querySelector('.birth h2')); return new Set([...r.getClientRects()].map((x) => Math.round(x.top))).size; })()")
        end = pg.locator(".verdict-line").bounding_box()
        ok(f"320x640 글자 200% {no}: 업소 이름 {rows}줄, 판정까지 첫 화면 ({end['y'] + end['height']:.0f} / {pg.locator('.dock').bounding_box()['y']:.0f})", rows <= 2 and inside(pg, ".verdict-line", pg.locator(".dock").bounding_box()["y"]) and pg.locator(".birth .stamp").count() == 1)
    shot(pg, "scan-320-big")
    huge.close()

    # 가짜 카메라
    skipped = 0
    with tempfile.TemporaryDirectory() as tmp:
        try:
            film = video(Path(tmp))
        except (ImportError, OSError) as err:
            print(f"건너뜀 비추기의 카메라 시험 {CAMERA}가지: {err}")
            film, skipped = None, CAMERA
        if film:
            cam = pw.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", f"--use-file-for-fake-video-capture={film}"])
            spy = "navigator.vibrate = (x) => { window.buzz = x; return true; };"
            Handler.slow = {"eng.traineddata": 4}
            c, pg = fresh(cam, script=spy + SAVE, permissions=["camera"])  # 미리 받지 않은 기기라야 받는 만큼이 보인다
            pg.locator("#shoot").tap()
            pg.wait_for_function("document.querySelector('#scope').dataset.state === 'live' && document.querySelector('#cam').videoWidth > 0")
            pg.wait_for_function("/\\d+%/.test(document.querySelector('#now').textContent)")
            ok("비추기: 그 자리에서 카메라가 켜지고 도구를 받는 만큼 알림: " + text(pg, "#now"), pg.locator("#cam").is_visible() and pg.locator("#load").is_visible())
            ok("비추기: 초점은 [그만두기]에, 카메라 자리에는 이름, 훑는 말은 읽어 주는 기기에 되풀이하지 않음", pg.evaluate("document.activeElement.id") == "stop" and "카메라 화면" in pg.locator("#view").get_attribute("aria-label") and not pg.locator("#now").get_attribute("role") and not pg.locator("#record").get_attribute("aria-live") and "카메라가 켜졌습니다" in pg.locator("#heard").text_content())
            ok("비추기: 틀과 안내, 화면 안에 다 보임", "품목보고번호 줄을 이 틀에" in text(pg, "#aim") and inside(pg, "#aim", 782) and inside(pg, "#stop", 782))
            ok("비추기: 손전등을 못 쓰는 기기에는 단추가 없음", not pg.locator("#torch").is_visible())
            shot(pg, "scan-live")
            Handler.slow = {}
            born(pg)
            ok("비추기: 영상에서 번호 둘을 읽어 결과로: " + hashed(pg), hashed(pg) == "#no=" + TWO and pg.locator(".proof canvas").count() == 2)
            ok("비추기: 찾으면 진동하고 카메라가 꺼짐", pg.evaluate("window.buzz") == 60 and pg.evaluate("document.querySelector('#cam').srcObject === null"))
            pg.locator("#keep-it").tap()
            ok("비추기: 담기", "담았습니다" in text(pg, ".dock .told"))
            pg.locator("#draw-it").tap()
            pg.locator(".todo-side figure img").wait_for()
            with pg.expect_download() as got:
                pg.get_by_role("link", name="그림 저장하기").tap()
            ok("비추기: 그림으로 저장: " + got.value.suggested_filename, got.value.suggested_filename.endswith(".png"))
            pg.get_by_role("button", name="다른 제품 비추기").tap()
            pg.wait_for_function("document.querySelector('#scope').dataset.state === 'live'")
            born(pg)
            ok("비추기: 다른 제품 비추기로 이어서 읽음", pg.evaluate("location.hash") == "#no=" + TWO)
            c.close()
            # 첫 화면에서 한 번 눌러 바로 카메라
            c, pg = fresh(cam, permissions=["camera"])
            pg.goto(root)
            pg.locator("#lens").tap()
            pg.wait_for_function("document.querySelector('#scope')?.dataset.state === 'live'")
            born(pg)
            ok("첫 화면의 [번호 비추기]: 바로 카메라가 켜지고 결과까지", hashed(pg) == "#no=" + TWO)
            c.close()
            # 바코드: 있는 기기를 흉내 낸다. 번호가 없는 화면에서, 틀 가운데에 크게 비춘 것만
            blank = pw.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
            codes = {k: v for f in sorted((folder / "b").glob("*.json"))[:60] for k, v in json.loads(f.read_text(encoding="utf-8")).items() if v[2] and v[0].startswith(v[2])}
            pick = lambda want: next((k, v) for k, v in codes.items() if want(v + [0] * (5 - len(v))))
            alive, ended, many = pick(lambda v: not v[3] and not v[4]), pick(lambda v: v[3]), pick(lambda v: not v[3] and v[4])
            seen = lambda code, w: f"window.BarcodeDetector = class {{ static async getSupportedFormats() {{ return ['ean_13']; }} async detect(v) {{ const w = v.videoWidth, h = v.videoHeight; return [{{ rawValue: '{code}', boundingBox: {{ x: w * {.5 - w / 2}, y: h * .35, width: w * {w}, height: h * .3 }} }}]; }} }};"

            def bar(browser, code, w=.6):
                c, pg = fresh(browser, permissions=["camera"], script=seen(code, w))
                pg.locator("#shoot").tap()
                return c, pg
            c, pg = bar(blank, alive[0])
            born(pg)
            ok(f"바코드: 가운데 크게 비추면 결과: {alive[1][1]}", hashed(pg).startswith("#no=" + alive[1][2]) and which(pg)[0] == " ".join(homes()[alive[1][2]]["name"].split()) and text(pg, ".birth .got").startswith("바코드의 제품: "))
            c.close()
            for how, (code, row), want in (("끝난 등록", ended, "끝난 것입니다"), ("살아 있는 등록이 여러 업소", many, "여러 곳에 등록")):
                c, pg = bar(blank, code)
                pg.wait_for_function("document.querySelector('#help').textContent.includes('바코드')", timeout=60000)
                ok(f"바코드 {how}: 업소를 말하지 않고 번호 줄을 비추라고 함: " + text(pg, "#help p"), want in text(pg, "#help") and "뒷면 번호 줄을 비추세요" in text(pg, "#help") and pg.locator("#scope").get_attribute("data-state") == "live" and not hashed(pg))
                c.close()
            c, pg = bar(blank, alive[0], .2)
            pg.wait_for_function("scanState().ready", timeout=60000)
            pg.wait_for_timeout(4000)
            ok("바코드: 구석에 작게 스친 것은 쓰지 않음", not hashed(pg))
            c.close()
            c, pg = bar(cam, alive[0])
            born(pg)
            ok("바코드와 번호가 함께 보이면 번호를 씀", hashed(pg) == "#no=" + TWO)
            c.close()
            c, pg = fresh(cam, permissions=["camera"], script="const caps = MediaStreamTrack.prototype.getCapabilities; MediaStreamTrack.prototype.getCapabilities = function () { return { ...caps.call(this), torch: true, zoom: { min: 1, max: 4 } }; }; MediaStreamTrack.prototype.applyConstraints = async (x) => { window.asked = JSON.stringify(x); };")
            Handler.slow = {"eng.traineddata": 4}
            pg.locator("#shoot").tap()
            pg.locator("#torch").wait_for()
            pg.locator("#torch").tap()
            ok("비추기: 손전등이 있으면 단추가 나오고 켜짐", '"torch":true' in pg.evaluate("window.asked") and text(pg, "#torch") == "손전등 끄기" and pg.locator("#zoom").is_visible())
            pg.locator("#zoom").tap()
            pg.wait_for_function("document.querySelector('#zoom').getAttribute('aria-pressed') === 'true'")
            ok("두 배로 보기: 렌즈가 키울 수 있으면 렌즈로 키우고 화면은 그대로", '"zoom":2' in pg.evaluate("window.asked") and pg.evaluate("document.querySelector('#cam').style.transform") == "")
            pg.locator("#stop").tap()
            ok("비추기: 그만두면 카메라가 꺼지고 처음 화면", pg.locator("#shoot").is_visible() and pg.evaluate("document.querySelector('#cam').srcObject === null"))
            Handler.slow = {}
            c.close()
            # 렌즈로 키우지 못하는 카메라: 화면에서 키우고, 읽는 자리도 그만큼 좁힌다
            c, pg = fresh(blank, permissions=["camera"], script="const caps = MediaStreamTrack.prototype.getCapabilities; MediaStreamTrack.prototype.getCapabilities = function () { const { zoom, ...rest } = caps.call(this); return rest; }; MediaStreamTrack.prototype.applyConstraints = async (x) => { window.asked = JSON.stringify(x); };")
            pg.locator("#shoot").tap()
            pg.wait_for_function("document.querySelector('#scope').dataset.state === 'live' && document.querySelector('#cam').videoWidth > 0")
            look = lambda: pg.evaluate("(() => { const v = document.querySelector('#cam'), b = scanRead.boxOf(v.videoWidth, v.videoHeight), m = new DOMMatrix(getComputedStyle(v).transform); return { x: b.x + b.w / 2, y: b.y + b.h / 2, w: b.w, h: b.h, W: v.videoWidth, H: v.videoHeight, by: m.a, tall: m.d }; })()")
            near = lambda a, b: abs(a - b) < .5
            pg.locator("#zoom").wait_for()
            was = look()
            pg.locator("#zoom").tap()
            pg.wait_for_function("document.querySelector('#zoom').getAttribute('aria-pressed') === 'true'")
            big = look()
            ok(f"두 배로 보기: 렌즈가 못 키우는 카메라에서도 단추가 있고, 영상이 두 배, 읽는 자리는 반 ({was['w']:.0f} → {big['w']:.0f})", was["by"] == 1 and big["by"] == big["tall"] == 2 and near(big["w"] * 2, was["w"]) and near(big["h"] * 2, was["h"]) and near(big["x"] - big["W"] / 2, (was["x"] - was["W"] / 2) / 2) and near(big["y"] - big["H"] / 2, (was["y"] - was["H"] / 2) / 2) and "zoom" not in (pg.evaluate("window.asked") or ""))
            pg.locator("#zoom").tap()
            pg.wait_for_function("document.querySelector('#zoom').getAttribute('aria-pressed') === 'false'")
            ok("두 배로 보기: 다시 누르면 원래대로", look() == was and text(pg, "#zoom") == "두 배로 보기")
            pg.locator("#zoom").tap()
            pg.wait_for_function("document.querySelector('#zoom').getAttribute('aria-pressed') === 'true'")
            pg.locator("#stop").tap()
            off = pg.evaluate("document.querySelector('#cam').style.transform")
            pg.locator("#shoot").tap()
            pg.wait_for_function("document.querySelector('#scope').dataset.state === 'live' && document.querySelector('#cam').videoWidth > 0")
            ok("두 배로 보기: 그만두었다가 다시 켜면 원래 크기", off == "" and look() == was and pg.locator("#zoom").get_attribute("aria-pressed") == "false")
            c.close()
            # 렌즈가 키울 수 있다고 해 놓고 실패하는 카메라: 화면에서 키운다. 두 배로 보는 중의 안내는 다르게 말한다
            c, pg = fresh(blank, permissions=["camera"], script="const caps = MediaStreamTrack.prototype.getCapabilities; MediaStreamTrack.prototype.getCapabilities = function () { return { ...caps.call(this), zoom: { min: 1, max: 4 } }; }; MediaStreamTrack.prototype.applyConstraints = async (x) => { if (JSON.stringify(x).includes('zoom')) { window.tried = (window.tried || 0) + 1; throw new DOMException('', 'OverconstrainedError'); } };")
            pg.locator("#shoot").tap()
            pg.wait_for_function("document.querySelector('#scope').dataset.state === 'live' && document.querySelector('#cam').videoWidth > 0")
            pg.locator("#zoom").wait_for()
            was = look()
            pg.locator("#zoom").tap()
            pg.wait_for_function("document.querySelector('#zoom').getAttribute('aria-pressed') === 'true'")
            big = look()
            ok("두 배로 보기: 렌즈 확대가 실패하면 화면 확대로 넘어감", pg.evaluate("window.tried") == 1 and was["by"] == 1 and big["by"] == 2 and near(big["w"] * 2, was["w"]))
            pg.locator("#help p").first.wait_for(timeout=60000)
            ok("두 배로 보기: 이미 키운 사람에게는 가까이 대라고 안내", "더 가까이 대 글씨를 틀에 채우고" in text(pg, "#help") and "[두 배로 보기]" not in text(pg, "#help"))
            pg.locator("#zoom").tap()
            pg.wait_for_function("document.querySelector('#zoom').getAttribute('aria-pressed') === 'false'")
            ok("두 배로 보기: 화면 확대로 넘어간 뒤에도 원래대로 돌아옴", look() == was and pg.evaluate("window.tried") == 1)
            c.close()
            # 틀에 번호가 없으면 10초 뒤 안내
            c, pg = fresh(blank, permissions=["camera"])
            pg.locator("#shoot").tap()
            pg.locator("#help p").first.wait_for(timeout=60000)
            ok("비추기: 10초쯤 못 읽으면 두 배로 보기, 빛, 번호 넣기를 안내", pg.locator("#zoom").is_visible() and all(x in text(pg, "#help") for x in ("두 배로 보기", "빛이 번들거리면", "번호 넣기")) and pg.locator("#scope").get_attribute("data-state") == "live")
            c.close()
            blank.close()
            # 진짜로 허용하지 않은 때: 카메라는 있고 권한만 없다
            shut = pw.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream=deny"])
            c, pg = fresh(shut)
            pg.locator("#shoot").tap()
            pg.locator("#help p").first.wait_for()
            ok("비추기: 허용하지 않으면 까닭과 다른 길: " + text(pg, "#help p")[:20], "허용되지 않았습니다" in text(pg, "#help"))
            shot(pg, "scan-denied")
            shut.close()
            # 비추는 중에 조각을 못 받음
            c, pg = fresh(cam, permissions=["camera"])
            Handler.broken = {ver + "h/": 500}
            pg.locator("#shoot").tap()
            pg.locator("#help .go").wait_for(timeout=60000)
            good = "등록 기록을 받지 못했습니다(응답 500)" in text(pg, "#help")
            Handler.broken = {}
            pg.locator("#help .go").tap()
            born(pg)
            ok("비추기: 읽는 중에 조각을 못 받아도 까닭을 알리고, 다시 받으면 이어서 읽음", good)
            c.close()
            cam.close()
    ok(f"비추기: 스크립트 오류 없음 {errors[:2] or ''}", not errors)
    return skipped


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    srv = serve()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    bad = weeks(f"http://127.0.0.1:{srv.server_address[1]}/")
    print("\n".join(bad))
    sys.exit(bool(bad))
