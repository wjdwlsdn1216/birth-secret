"""쪽을 휴대폰 폭으로 찍고 옆으로 넘치는 곳을 찾는다. Playwright 필요(개발할 때만).

python scripts/capture.py          모든 쪽을 아홉 폭(320~1440)에서 글자 100%와 200%로 열어 넘침, 잘린 글, 겹친 글, 낮은 단추와 링크, 누르는 자리끼리의 겹침, 콘솔 오류를 센다
python scripts/capture.py 폴더     위에 더해 390 폭 화면을 폴더에 찍는다
python scripts/capture.py --screens  README에 넣는 휴대폰 화면(390 폭)과 넓은 화면을 docs/screens/에 찍는다(Pillow 필요)
python scripts/capture.py --sizes  첫 화면에서 폭마다 달라지는 크기만 재어 data/screen_sizes.json에 적는다(docs/개발.md의 표)
"""
import json
import sys
import threading
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from serve import SITE, Handler, serve  # noqa: E402

WIDTHS = (320, 360, 375, 390, 412, 768, 1024, 1280, 1440)
RESULTS = ("20100543066", "20080395120774", "20240683424161", "2018059649858,2022085736419", "1980034700299999", "19550509001", "12345678901234")  # 비추기 결과의 여러 꼴
BIG = ["--blink-settings=defaultFontSize=32"]  # 브라우저 설정에서 글자를 두 배로 키운 사람
PROBE = """() => {
  const tall = (n) => { const q = [...n.getClientRects()]; return Math.max(...q.map(x => x.bottom)) - Math.min(...q.map(x => x.top)); }; // 글 속 링크는 줄마다 네모가 따로라 합쳐서 잰다
  const bad = [], w = document.documentElement.clientWidth;
  const inView = (n) => { const k = n.closest('.book'); if (!k) return true; const r = n.getBoundingClientRect(), q = k.getBoundingClientRect(); return r.bottom > q.top && r.bottom <= q.bottom + 1; }; // 안에서 넘기는 목록은 지금 보이는 줄만 견준다
  if (document.documentElement.scrollWidth > w) bad.push('쪽 넘침 ' + document.documentElement.scrollWidth);
  for (const n of document.querySelectorAll('main *, header *, footer *')) {
    if (n.closest('svg, .scroll, .sr, .skip') || !n.checkVisibility({ visibilityProperty: true })) continue;
    const r = n.getBoundingClientRect();
    if (r.width && !n.closest('.turn') && (r.right > w + 1 || r.left < -1)) bad.push('밖으로 나감 ' + n.tagName + '.' + n.className);
    if (n.scrollWidth > n.clientWidth + 1 && getComputedStyle(n).overflowX === 'hidden' && n.clientWidth) bad.push('잘림 ' + n.tagName + '.' + n.className);
    if (n.matches('button, .btn, input:not([type=radio]), .units label, nav a, .chips a, summary, a') && tall(n) < 47.5) bad.push('작은 단추 ' + n.textContent.slice(0, 12) + ' ' + Math.round(tall(n)));
    if (n.childElementCount === 0 && n.textContent.trim() && parseFloat(getComputedStyle(n).fontSize) < 13) bad.push('작은 글자 ' + n.textContent.slice(0, 12));
  }
  for (const i of document.images) if (i.complete && !i.naturalWidth) bad.push('그림 없음 ' + i.src);
  // 메뉴 위에 붙어 있는 띠(.dock)는 메뉴처럼 뒤로 글이 지나간다. 띠 안의 것과 밖의 것은 짝으로 보지 않는 대신, 끝까지 내렸을 때 띠나 메뉴에 가려 끝내 못 보는 것이 없는지 잰다
  const dock = document.querySelector('.dock'), apart = (a, b) => dock && dock.contains(a) !== dock.contains(b);
  if (dock && dock.checkVisibility()) {
    const y = scrollY; scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' });
    const edge = dock.getBoundingClientRect(), nav = document.querySelector('.nav').getBoundingClientRect();
    if (nav.top > innerHeight / 2 && edge.bottom > nav.top + 1) bad.push('띠가 메뉴를 덮음');
    if (edge.height > innerHeight * .3) bad.push('띠가 너무 높음 ' + Math.round(edge.height));
    for (const n of document.querySelectorAll('main *, footer *')) if (!dock.contains(n) && !n.closest('svg, .sr, .scroll') && !n.childElementCount && n.textContent.trim() && n.checkVisibility({ visibilityProperty: true }) && n.getBoundingClientRect().bottom > edge.top + 1) bad.push('끝까지 내려도 띠에 가림 ' + n.textContent.trim().slice(0, 14));
    scrollTo({ top: y, behavior: 'instant' });
  }
  // 누르는 자리끼리 겹치는 곳: 겹치면 엉뚱한 것이 눌린다
  const taps = [...document.querySelectorAll('main a, main button, main summary, main input:not([type=radio]), footer a')].filter(n => !n.closest('.shelf, .weekbar, .drop, #again') && inView(n) && n.checkVisibility({ visibilityProperty: true })).map(n => [n, [...n.getClientRects()]]);
  for (let i = 0; i < taps.length; i++) for (let k = i + 1; k < Math.min(taps.length, i + 12); k++) {
    const [a, p] = taps[i], [b, q] = taps[k];
    if (apart(a, b)) continue;
    if (p.some(r => q.some(s => Math.min(r.right, s.right) - Math.max(r.left, s.left) > 2 && Math.min(r.bottom, s.bottom) - Math.max(r.top, s.top) > 2))) bad.push('누르는 자리 겹침 ' + a.textContent.trim().slice(0, 16) + ' / ' + b.textContent.trim().slice(0, 16));
  }
  // 글끼리 겹치는 곳: 글을 바로 담은 칸들의 자리를 둘씩 견준다
  const t = [...document.querySelectorAll('main *')].filter(n => !n.closest('svg, .packs, .act, .sr, .scroll') && inView(n) && n.checkVisibility({ visibilityProperty: true }) && [...n.childNodes].some(c => c.nodeType === 3 && c.textContent.trim()) && getComputedStyle(n).display !== 'inline')
    .map(n => { const r = n.getBoundingClientRect(), s = getComputedStyle(n); return [n, { left: r.left, right: r.right, top: r.top + parseFloat(s.paddingTop), bottom: r.bottom - parseFloat(s.paddingBottom) }]; }); // 링크의 누르는 여백은 빼고 글자리만
  for (let i = 0; i < t.length; i++) for (let k = i + 1; k < t.length; k++) {
    const [a, r] = t[i], [b, q] = t[k];
    if (a.contains(b) || b.contains(a) || apart(a, b)) continue;
    if (Math.min(r.right, q.right) - Math.max(r.left, q.left) > 2 && Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top) > 2) bad.push('겹침 ' + a.textContent.slice(0, 14) + ' / ' + b.textContent.slice(0, 14));
  }
  const seen = [...document.querySelectorAll('main *, header *, footer *')].filter(n => !n.closest('svg, .sr, .skip') && n.checkVisibility({ visibilityProperty: true }));
  const size = seen.filter(n => [...n.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())).map(n => parseFloat(getComputedStyle(n).fontSize));
  const tap = seen.filter(n => n.matches('button, .btn, a, summary, input:not([type=radio])')).map(tall);
  return { bad: [...new Set(bad)], font: Math.min(...size), tap: Math.min(...tap), over: document.documentElement.scrollWidth - w };
}"""


def turn_one(pg):
    """엎어진 것 하나를 뒤집는다. 내 차례가 아니면 기다린다."""
    pg.locator("#cups .cup:not(.open):enabled").first.click()


def play_out(pg):
    """형제가 만나 도장이 찍힐 때까지 뒤집는다."""
    for _ in range(200):
        if pg.locator("#clash.landed").count():
            return
        if pg.locator("#cups .cup:not(.open):enabled").count() and pg.locator("#table").is_visible():
            turn_one(pg)
        pg.wait_for_timeout(60)
    raise SystemExit("놀이가 끝나지 않음")


SIZES = """() => {
  const box = (s) => document.querySelector(s).getBoundingClientRect(), px = (s) => Math.round(parseFloat(getComputedStyle(document.querySelector(s)).fontSize) * 10) / 10;
  return { h1: px('.lead h1'), bag: document.querySelector('.pack.a .turn').offsetWidth, digit: Math.round(box('.digits .ra li').width), nav: Math.round(box('.top').height), side: parseFloat(getComputedStyle(document.querySelector('.top .wrap')).paddingLeft), seal: Math.round(document.querySelector('.packs .seal').clientWidth || parseFloat(getComputedStyle(document.querySelector('.packs .seal')).width)) };
}"""
NOTES = {320: "번호 11칸이 한 줄에 들어가는 가장 좁은 폭, 메뉴는 화면 아래", 360: "같은 배치에서 컵과 번호가 커짐", 390: "첫 화면에 제목과 번호 비추기, 정말 나오는 기록 하나. 내리면 한 화면에 두 컵, AI의 소개, 단추", 412: "제목과 컵이 조금 더 커짐", 768: "단추가 글 길이만큼만 넓고 번호 위치 사진 옆에 글", 1024: "메뉴가 위로 가고, 왼쪽에 컵과 번호, 오른쪽에 제목과 소개", 1280: "같은 두 단에서 컵이 가장 커짐", 1440: "글이 놓이는 폭은 그대로 두고 양옆을 비움"}


def sizes():
    """폭마다 첫 화면을 열어 실제 크기를 잰다. 배치를 바꾸면 다시 돌린다."""
    srv = serve()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    out = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w, note in NOTES.items():
            pg = b.new_page(viewport={"width": w, "height": 844})
            pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
            first = pg.evaluate(SIZES)  # 제목과 봉지는 맞대기 전, 번호와 도장은 맞댄 뒤 크기
            pg.locator(".meet").click()
            pg.locator(".stage.met").wait_for()
            out.append({"width": w, **pg.evaluate(SIZES), "h1": first["h1"], "bag": first["bag"], "note": note})
            pg.close()
        b.close()
    srv.shutdown()
    (SITE.parent / "data" / "screen_sizes.json").write_text(json.dumps({"about": "capture.py --sizes가 첫 화면에서 잰 값(px)", "rows": out}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(out)
    return 0


def screens():
    """README의 휴대폰 화면. 실제로 눌러 가며 비추기의 일곱 장면, 맞대기와 수첩, 놀이 네 장면을 찍고, 색 수를 줄여 가볍게 저장한다."""
    import io
    from PIL import Image
    folder = SITE.parent / "docs" / "screens"
    folder.mkdir(parents=True, exist_ok=True)
    srv = serve()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    root = f"http://127.0.0.1:{srv.server_address[1]}/"

    def save(pg, name):
        pg.wait_for_timeout(400)
        Image.open(io.BytesIO(pg.screenshot())).convert("RGB").quantize(128).save(folder / f"{name}.png", optimize=True)
        print(f"{name}.png {(folder / f'{name}.png').stat().st_size // 1024}KB")
    top = "([s, gap]) => scrollTo(0, document.querySelector(s).getBoundingClientRect().top + scrollY - gap)"
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w, h, tag in ((390, 844, "390"), (1280, 800, "1280")):
            c = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 900 else 1, has_touch=w < 900, is_mobile=w < 900, service_workers="block", reduced_motion="reduce")
            pg = c.new_page()
            pg.goto(root)
            save(pg, f"first-{tag}")
            if w < 900:  # 비추기 결과와, 첫 화면을 내린 두 컵
                pg.goto(root + "scan/#no=20080395120774")
                pg.locator(".birth").wait_for()
                pg.wait_for_timeout(500)
                save(pg, "scan-390")
                pg.locator(".picks summary").first.click()  # AI가 권한 제품을 펼친 자리
                pg.evaluate(top, [".picks", 12])
                save(pg, "scan-picks-390")
                pg.locator("#now-with").select_option("맥심 T.O.P")
                for n, v in (("pa", "2400"), ("ca", "250"), ("pb", "2960"), ("cb", "300")):  # 시연하려고 넣은 값
                    pg.locator(f".price-now [data-n={n}]").fill(v)
                pg.evaluate("document.activeElement.blur()")
                pg.evaluate(top, [".do-now", 12])
                save(pg, "scan-now-390")
                pg.locator("#keep-it").click()  # 담은 집이 있는 수첩
                pg.goto(root + "note/")
                pg.locator("#finds .kept").first.wait_for()
                save(pg, "note-home-390")
                pg.evaluate("localStorage.clear()")
                pg.goto("about:blank")
                pg.goto(root + "scan/#no=19800347002")  # 앞 11자리만 안 때
                pg.locator(".birth .tailbox").wait_for()
                pg.evaluate(top, [".checkup", 150])
                save(pg, "scan-part-390")
                pg.evaluate("localStorage.clear()")
                pg.goto(root + "home/20080395120/")
                save(pg, "home-390")
                pg.goto(root)
                pg.evaluate(top, ["#stage-box", 6])
                save(pg, "pair-390")
            pg.locator(".meet").click()
            pg.locator(".stage.met").wait_for()
            pg.wait_for_timeout(500)
            pg.evaluate(top, [".stage .bench", 0])
            save(pg, f"stamp-{tag}")
            if w > 900:
                break
            for n, v in (("pa", "2960"), ("ca", "300"), ("pb", "2400"), ("cb", "250")):  # 시연하려고 넣은 값
                pg.locator(f".buy [data-n={n}]").fill(v)
            pg.locator(".buy .ask label").last.click()
            pg.locator(".buy .watch").click()
            pg.evaluate("document.activeElement.blur()")
            pg.evaluate(top, [".buy", 60])
            save(pg, "todo-390")
            pg.goto(root + "check/#a=20080395120-160&b=20080395120-774")
            pg.locator("#result").wait_for()
            for n, v in (("pa", "2960"), ("ca", "300"), ("pb", "2400"), ("cb", "250")):
                pg.locator(f"#price [name={n}]").fill(v)
            pg.locator("#keep").click()
            pg.evaluate("document.activeElement.blur()")
            pg.evaluate(top, ["#result", 20])
            save(pg, "check-390")
            pg.goto(root + "note/")
            pg.evaluate(top, ["#book", 20])
            save(pg, "note-390")
            pg.evaluate("""() => { const v = JSON.parse(localStorage.getItem('kin:book')), week = KIN.weeks.at(-2); v.seen = week; v.last = week; v.pairs = []; for (const s in v.watch) { v.watch[s].week = week; if (v.watch[s].paid) v.watch[s].paid.day = week; } localStorage.setItem('kin:book', JSON.stringify(v)); }""")
            pg.goto(root)
            pg.locator("#again > details > summary").click()
            save(pg, "again-390")
            for step in ("start", "flip", "receipt"):  # 놀이: 시작, 뒤집는 중, 도장과 산 사람, 만난 둘의 카드
                if step == "start":
                    pg.add_init_script("Math.random = () => 7.5e-6")  # 섞는 씨앗을 7로 고정한다. 주소로 열면 받은 놀이로 보이므로, 처음 여는 사람처럼 연다
                    pg.goto(root + "play/")
                elif step == "flip":
                    turn_one(pg)
                    pg.locator("#cups .cup.open").nth(1).wait_for()
                else:
                    play_out(pg)
                    pg.wait_for_timeout(300)
                    pg.evaluate("document.activeElement.blur()")
                    save(pg, "play-stamp-390")
                    pg.evaluate(top, ["#card", 16])
                save(pg, f"play-{step}-390")
            c.close()
        b.close()
        live(pw, root, save)
    srv.shutdown()
    return 0


def live(pw, root, save):
    """비추는 중의 화면. 직접 찍은 뒷면 사진(photos_raw/, 저장소에 없음)을 가짜 카메라에 물린다. 사진이나 FFmpeg가 없으면 전에 찍은 것을 둔다."""
    import tempfile
    from walk_scan import video
    with tempfile.TemporaryDirectory() as tmp:
        try:
            film = video(Path(tmp))
        except (ImportError, OSError, StopIteration) as err:
            print(f"비추는 중의 화면은 건너뜀: {err}")
            return
        b = pw.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", f"--use-file-for-fake-video-capture={film}"])
        c = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True, service_workers="block", reduced_motion="reduce", permissions=["camera"])
        pg = c.new_page()
        Handler.slow = {"eng.traineddata": 4}  # 도구를 받는 동안이라 결과로 넘어가지 않는다
        pg.goto(root + "scan/")
        pg.locator("#shoot").click()
        pg.wait_for_function("document.querySelector('#scope').dataset.state === 'live' && document.querySelector('#cam').videoWidth > 0")
        pg.wait_for_timeout(500)
        save(pg, "scan-live-390")
        Handler.slow = {}
        b.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--screens" in sys.argv:
        return screens()
    if "--sizes" in sys.argv:
        return sizes()
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    srv = serve()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    root = f"http://127.0.0.1:{srv.server_address[1]}/"
    paths = sorted((p.relative_to(SITE).as_posix().removesuffix("index.html") for p in SITE.rglob("*.html")), key=lambda x: (x == "note/", x))  # 수첩은 담은 것이 생긴 뒤에
    wrong = seen = 0
    print("| 폭 | 연 쪽 | 옆으로 넘침 | 가장 낮은 누르는 곳 | 가장 작은 글자 | 문제 있는 쪽 |\n|--:|--:|--:|--:|--:|--:|")
    with sync_playwright() as pw:
        browsers = [pw.chromium.launch(), pw.chromium.launch(args=BIG)]
        for w, big in [(w, big) for big in (False, True) for w in WIDTHS]:
            c = browsers[big].new_context(viewport={"width": w, "height": 844}, device_scale_factor=2 if w == 390 else 1, service_workers="block", reduced_motion="reduce")
            pg = c.new_page()
            logs, facts, before = [], [], wrong

            def probe():
                r = pg.evaluate(PROBE)
                facts.append(r)
                return r["bad"]
            pg.on("console", lambda m: logs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda x: logs.append(str(x)))
            for p in paths:
                pg.goto(root + quote(p), wait_until="load")
                bad = probe()
                if pg.locator(".meet").count():
                    pg.locator(".meet").first.click()
                    pg.locator(".stage.met").first.wait_for()
                    pg.wait_for_timeout(60)  # 접힌 칸이 다 펴진 뒤에 잰다
                    bad += probe()
                if p == "play/":  # 놀이는 여럿이 하는 칸, 뒤집는 중, 끝난 뒤까지 잰다
                    pg.locator("#party-open").click()
                    for _ in range(4):
                        pg.locator("#more-who").click()
                    bad += probe()
                    week = pg.evaluate("document.body.dataset.week")
                    for k in ("coin", "protein", "coffee"):  # 분야마다 뒤집은 뒤와 끝난 뒤
                        pg.goto(root + f"play/?{k}#k={k}&w={week}&s=7", wait_until="load")
                        turn_one(pg)
                        pg.locator("#card .turned").wait_for()
                        bad += probe()
                        play_out(pg)
                        pg.wait_for_timeout(60)
                        bad += probe()
                    pg.evaluate("Object.defineProperty(navigator, 'canShare', { value: () => false, configurable: true }); Object.defineProperty(navigator, 'share', { value: undefined, configurable: true })")
                    pg.locator("#send").click()  # 저장할 그림까지 나온 화면
                    pg.locator("#paper img").wait_for()
                    bad += probe()
                if p == "scan/":  # 결과: AI가 권한 제품이 많은 집, 없는 집, 번호 둘, 뒷번호를 고르는 집, 못 찾은 번호, 데워 둔 보기
                    for no in RESULTS:
                        pg.goto("about:blank")
                        pg.goto(root + "scan/#no=" + no, wait_until="load")
                        pg.locator("#hand:not([hidden]) .err" if no.startswith("1234") else ".birth").wait_for()
                        bad += [f"{no[:11]} {x}" for x in probe()]
                        pg.evaluate("document.querySelectorAll('details').forEach(n => { n.open = true; })")
                        bad += [f"{no[:11]} 펼침 {x}" for x in probe()]
                    pg.locator("#no").fill("19800347002603")
                    pg.locator("#hand .go").click()
                    pg.locator("#keep-it").click()
                    bad += probe()
                if p == "note/":  # 찾은 집을 담은 수첩
                    bad += probe()
                    pg.evaluate("localStorage.clear()")
                if pg.locator("details").count():  # 접힌 것도 모두 펼쳐서 다시 잰다
                    pg.evaluate("document.querySelectorAll('details').forEach(n => { n.open = true; })")
                    bad += probe()
                bad += logs
                logs.clear()
                seen += 1
                if bad:
                    wrong += 1
                    print(w, "200%" if big else "", p or "/", bad[:4])
                if shots and w == 390 and not big:
                    shots.mkdir(parents=True, exist_ok=True)
                    pg.evaluate("Promise.all([...document.images].map(i => { i.loading = 'eager'; return i.decode().catch(() => 0); }))")
                    pg.screenshot(path=shots / f"{(p.strip('/') or 'home').replace('/', '_')}.png", full_page=True)
            print(f"| {w}{' 글자 200%' if big else ''} | {len(paths)} | {max(x['over'] for x in facts)}px | {min(x['tap'] for x in facts):.0f}px | {min(x['font'] for x in facts):g}px | {wrong - before} |", flush=True)
            c.close()
        for b in browsers:
            b.close()
    srv.shutdown()
    print(f"화면 {seen}개(쪽 {len(paths)} x 폭 {len(WIDTHS)} x 글자 크기 2) 가운데 문제 있는 화면 {wrong}개")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
