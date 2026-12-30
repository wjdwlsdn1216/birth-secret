"""실제로 써 보는 시험. 손가락 끌기와 두드리기, 키보드, 잘못된 입력, 저장 막힘, 인터넷 끊김, 스크립트 꺼짐까지 일으켜 화면의 글을 확인한다.

python scripts/walkthrough.py [화면을 찍어 둘 폴더]   (Playwright 필요, 개발할 때만)
"""
import re
import sys
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote, unquote

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_site import registered  # noqa: E402
from scan_join import finding, recommended  # noqa: E402
from serve import SITE, Handler, serve  # noqa: E402
from site_core import load  # noqa: E402
from site_home import SHOWN  # noqa: E402
from walk_scan import scan_flow  # noqa: E402

BRANDS = {}
for m in load()["members"].values():  # 한 상표에 제품 줄이 둘일 수 있다(서울우유 커피타운, 강릉커피)
    BRANDS.setdefault(m["brand"], []).append(m["name"])
NAMED = [[no, tail, BRANDS.get(own, [])] for (no, tail), own in registered().items()]

done = []


def ok(name, value):
    done.append(bool(value))
    print(("됨    " if value else "안 됨 ") + name, flush=True)


def swipe(pg, box, dx, dy=0, steps=8):
    """손가락 하나로 끈다. 마우스가 아니라 브라우저의 터치 입력을 그대로 쓴다."""
    cdp = pg.context.new_cdp_session(pg)
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for i in range(1, steps + 1):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + dx * i / steps, "y": y + dy * i / steps}]})
        pg.wait_for_timeout(16)
    if dy:  # 위아래는 멈췄다 뗀다. 튕기듯 떼면 쪽이 미끄러지고, 그 다음 두드림은 브라우저가 멈춤으로 읽는다
        for _ in range(8):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + dx, "y": y + dy}]})
            pg.wait_for_timeout(25)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


def first_flow(pg, ok, again, root):
    """첫 쌍에 값을 넣고 담은 사람이 수첩과 다시 온 날의 첫 화면에서 그 값을 보고, 이름으로 고른 사람이 그 이름으로 답을 받는지."""
    text = lambda s: " ".join(pg.locator(s).inner_text().split())
    for n, v in (("pa", "2700"), ("pb", "2200")):
        pg.locator(f".buy [data-n={n}]").fill(v)
    ok("값 둘만 넣어도 100ml 값으로 답함: " + text(".buy .unit"), "100ml에 맥심 T.O.P 900원, 서울우유 커피타운 880원" in text(".buy .unit") and "20원 쌉니다" in text(".buy .unit") and pg.locator(".buy .win svg").is_visible())
    pg.locator(".buy .watch").tap()
    ok("담은 뒤에는 단추가 조용해짐", "ghost" in pg.locator(".buy .watch").get_attribute("class") and "go" not in pg.locator(".buy .watch").get_attribute("class").split())
    pg.locator(".buy [data-n=pa]").fill("")
    pg.locator(".buy .ask label").first.tap()
    ok("값을 지우면 값을 적었다고 하지 않음", "값은 전에 적은 그대로" in text(".buy .kept"))
    pg.goto(root + "note/")
    ok("첫 화면에서 담은 쌍이 있으면 비었다는 말이 없고, 값과 [오늘 값 넣기]가 있음", not pg.locator(".empty").is_visible() and "100ml에 900원" in text("#watching") and pg.locator("#watching a", has_text="오늘 값 넣기").is_visible())
    pg.evaluate("() => { const v = Store.read(), w = Object.values(v.watch)[0]; w.paid.day = '2026-12-20'; v.last = '2026-12-20'; Store.write(v); }")
    pg.goto(root)
    ok("첫 화면에서 담은 값도 다시 오면 맨 위에", all(x in again() for x in ("지난번에 적은 값", "2026-12-20", "맥심 T.O.P: 100ml에 900원", "오늘 값 넣기")))
    pg.locator("#again .btn").tap()
    pg.locator(".stage.met").wait_for()
    ok("[오늘 값 넣기]를 누르면 용량이 채워진 값 칸으로 바로 감", pg.evaluate("document.activeElement.dataset.n") == "pa" and pg.locator(".buy [data-n=ca]").input_value() == "300" and "지난번(2026-12-20) 100ml에" in text(".buy .then"))
    pg.locator(".buy [data-n=pa]").fill("3000")
    pg.locator(".buy [data-n=pb]").fill("2200")
    ok("지난번보다 올랐는지 말함: " + text(".buy .then"), "맥심 T.O.P 100원 올랐습니다" in text(".buy .then") and pg.evaluate("Object.values(Store.read().watch)[0].paid.was.day") == "2026-12-20")
    # 두 주 모두 0편인 쌍은 달라진 것이 아니다
    pg.evaluate("() => { const v = Store.read(), w = Object.values(v.watch)[0]; w.week = v.seen = '2026-12-13'; Store.write(v); }")
    pg.goto(root)
    ok("두 주 모두 함께 안 나온 쌍을 달라졌다고 하지 않음", "새 측정 주에는 함께 불리지 않았습니다" not in again())
    # 이름으로 고르기
    pg.goto(root + "check/")
    for word in ("티오피", "TOP", "top", "탑", "T.O.P"):
        pg.locator("#brand").fill(word)
        ok(f"이름 칸의 {word}로 맥심 T.O.P를 찾음", "마일드" in pg.locator("#brand-list .put:visible").first.inner_text() and not pg.locator("#brand-none").is_visible())
    pg.locator("#brand").fill("조선미녀")
    ok("화장품은 없는 상표라고 하지 않음", "화장품은 번호가 없어" in pg.locator("#brand-none").inner_text())
    for word in ("티오피", "커피타운"):
        pg.locator("#brand").fill(word)
        pg.locator("#brand-list .put:visible").first.tap()
    for n, v in (("pa", "2700"), ("pb", "2200")):
        pg.locator(f"#price [name={n}]").fill(v)
    ok("이름으로 고르면 결과도 그 이름, 단위는 100ml: " + text("#unit"), text("#unit").startswith("100ml에 맥심 T.O.P 900원, 서울우유 커피타운 880원") and "왼손" not in text("#price") + text("#result") + text("#proof"))
    ok("맞대기 화면의 첫 쌍에도 단서", all(x in text("#result") for x in ("등록 기록과 온라인몰 상품 정보 기준", "포장이 바뀌기 전 라벨", "실제 제조원은 제품 뒷면에서 확인하세요")))
    care = pg.evaluate("[kinPair(last).paper, kinPair(last).care]")
    ok("확인서에도 단서와 확인한 날: " + care[0], "2026-12-26 확인" in care[0] and "제품 뒷면에서" in care[0])
    pg.locator("#keep").tap()
    ok("이름을 새로 적지 않아도 담김", pg.evaluate("[Store.read().pairs[0].a.name, Store.read().pairs[0].b.name]") == ["맥심 T.O.P", "서울우유 커피타운"])
    pg.goto("about:blank")
    pg.goto(root + "check/#a=20080395120&b=20080395120")
    pg.locator("#plan").wait_for()
    ok("번호만 넣어도 단서", "실제 제조원은 제품 뒷면에서 확인하세요" in text("#result"))
    pg.goto("about:blank")
    pg.goto(root + "check/")
    pg.locator("#no-a").fill("2OO80395120")
    pg.locator("#no-b").fill("20080395120")
    pg.locator("#check button[type=submit]").tap()
    ok("영문 O가 섞이면 그렇다고 알림", "글자 O" in text("#err-a"))
    pg.evaluate("localStorage.clear()")
    pg.goto(root)


def play_flow(b, ok, shot, root, phone):
    """놀이: 분야 셋, 혼자, 여럿이, 넘겨받은 것, 받은 결과, 새로 고침, 기록, 저장이 막힌 때, 깨진 주소."""
    c = b.new_context(viewport={"width": 390, "height": 844}, **phone)
    c.grant_permissions(["clipboard-read", "clipboard-write"], origin=root.rstrip("/"))
    pg = c.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    shut = lambda p=pg: p.locator("#cups .cup:not(.open):enabled")
    opened = lambda p=pg: p.locator("#cups .cup.open").count()
    text = lambda s, p=pg: " ".join(p.locator(s).inner_text().split())
    saved = lambda: pg.evaluate("JSON.parse(localStorage.getItem('kin:play') || '{}')")
    fresh = lambda url="play/": (pg.goto("about:blank"), pg.goto(root + url))
    no_share = lambda: pg.evaluate("Object.defineProperty(navigator, 'share', { value: undefined, configurable: true })")
    floor_of = lambda p: p.viewport_size["height"] - p.locator(".nav").bounding_box()["height"]
    foot = lambda s, p=pg: (lambda r: r["y"] + r["height"])(p.locator(s).bounding_box())

    def out(pick=0, p=pg):
        """끝까지 뒤집는다. 걸린 시간(초)을 돌려준다."""
        t = time.time()
        while not p.locator("#end").is_visible():
            if shut(p).count():
                try:
                    shut(p).nth(min(pick, shut(p).count() - 1)).tap(timeout=1500)
                except Exception:  # 그 사이 상대 차례가 되었거나 끝났다
                    pass
            p.wait_for_timeout(120)
            if time.time() - t > 60:
                return 99
        p.locator("#clash.landed").wait_for()
        return time.time() - t
    fresh()
    P = pg.evaluate("JSON.parse(document.querySelector('#play').textContent)")
    cards, first = P["cards"], P["decks"][0]
    week, n, pack = first["boards"][0]["week"], first["boards"][0]["n"], first["pack"]
    ok(f"놀이: 첫 화면에 엎어진 {pack} {n}개가 다 보이고 바로 누를 수 있음", shut().count() == n and pg.locator("#cups .cup").last.bounding_box()["y"] + pg.locator("#cups .cup").last.bounding_box()["height"] <= floor_of(pg))
    ok("놀이: 뒤집기 전에는 이름이 보이지 않음", not any(x["label"] in pg.locator("#table").inner_text() for x in cards.values()))
    ok("놀이: 몇 개가 그 주의 것이고 몇 개가 앞선 주의 것인지: " + text(".when"), text(".when") == f"AI가 권한 제품 {first['boards'][0]['kinds']}가지 번호마다 하나씩 {pack} {n}개 {week} 주에 {first['boards'][0]['named']}가지" + (f", 앞선 주에 {first['boards'][0]['before']}가지" if first["boards"][0]["before"] else ""))
    ok("놀이: 혼자 하면 상대 차례는 저절로 뒤집힌다고 미리 알림", "상대 차례는 저절로" in text("#turn"))
    shut().first.tap()
    pg.locator("#card .turned").wait_for()
    card = text("#card")
    ok("놀이: 뒤집으면 이름, 번호, 업소, 번호의 근거, AI의 한 줄, 측정 주, 질문 링크", any(x["label"] in card and x["no"] in card and x["maker"] in card and x["seen"].split("(")[0] in card for x in cards.values()) and "“" in card and re.search(r"\d{4}-\d\d-\d\d 주", card) and pg.locator('#card a[href*="genrank.com/ko-kr/q/"]').is_visible())
    ok("놀이: 뒤집은 결과 한 줄이 화면 안에", "첫 봉지입니다" in text("#react") and foot("#react") <= floor_of(pg))
    ok("놀이: 상대 차례에는 내가 누르지 못함", shut().count() == 0 and "상대가 고르는 중" in text("#turn"))
    pg.wait_for_function("document.querySelectorAll('#cups .cup.open').length === 2")
    ok("놀이: 상대는 저절로 뒤집음", True)

    # 좁고 짧은 화면
    for w, h in ((320, 640), (360, 740), (375, 667), (390, 844)):
        c1 = b.new_context(viewport={"width": w, "height": h}, **phone)
        q = c1.new_page()
        q.goto(root + f"play/#k={first['field']}&w={week}&s=7")
        cups_foot, react = foot("#cups", q), foot("#react", q)
        ok(f"{w}x{h}: 놀이의 {pack}와 결과 한 줄이 첫 화면 안에 ({cups_foot:.0f}, {react:.0f} / {floor_of(q):.0f})", max(cups_foot, react) <= floor_of(q))
        out(p=q)
        q.wait_for_timeout(300)
        ends = foot("#once", q)
        ok(f"{w}x{h}: 누가 사는지와 [보내기] [한 판 더]가 스크롤 없이 ({ends:.0f} / {floor_of(q):.0f}) {text('#who', q)}", ends <= floor_of(q) and q.locator("#who").bounding_box()["y"] >= 0 and q.locator("#clash").bounding_box()["y"] >= 0)
        c1.close()

    pg.evaluate("localStorage.clear()")  # 위에서 뒤집던 것을 이어 하지 않고 새로 잰다
    fresh()
    took = out()
    ok(f"놀이: 혼자 한 판이 20초 안에 끝남 ({took:.1f}초, {opened()}개)", took < 20)
    line, end = text("#who"), text("#playing")
    at = opened()
    ok("놀이: 산 사람은 그것을 뒤집은 차례의 사람: " + line, line == ("오늘은 내가 삽니다" if at % 2 else "오늘은 상대가 삽니다"))
    last = pg.locator("#card .turned h2").all_inner_texts()
    nos = pg.locator("#card .key b").all_inner_texts()
    pair = [next(x for x in cards.values() if x["label"] == a and x["no"] == b_) for a, b_ in zip(last, nos)]
    ok("놀이: 만난 둘은 상표가 다르고 번호가 같음 " + " / ".join(last), len(pair) == 2 and pair[0]["brand"] != pair[1]["brand"] and nos[0] == nos[1])
    ok("놀이: 도장이 찍히고 맞댄 번호 11칸 두 줄, 출처와 측정 주", pg.locator("#lock11 li").count() == 22 and pg.locator("#clash .seal").evaluate("n => getComputedStyle(n).opacity") == "1" and "출처: GenRank.com" in end and f"{week} 주, {at}번째 {pack}에서 만남" in end)
    ok("놀이: ‘같은 제품은 아닙니다’는 한 번만", end.count("같은 제품은 아닙니다") == 1)
    ok("놀이: 맞댄 그림의 색은 뒤집었을 때 본 그대로", pg.evaluate("""() => { const fill = (n) => [...n.querySelectorAll('path[fill]')].map((x) => x.getAttribute('fill')).join(); return [...document.querySelectorAll('#clash .hit')].map(fill).sort().join('|') === [...document.querySelectorAll('.cup.kin .up')].map(fill).sort().join('|'); }"""))
    shot(pg, "play-end")
    care = f"{pack}마다 번호가 다를 수 있으니 뒷면을 보세요."
    other = any(x["other"] for x in pair)
    ok("놀이: 같은 이름이 다른 번호로도 올라 있으면 결말 첫머리에서 말함", (care in text("#met")) == other and pair[0]["maker"] in text("#met"))
    ok("놀이: 분야 바꾸기와 [여럿이 하기]가 [한 판 더] 바로 아래로", pg.evaluate("document.querySelector('#next').contains(document.querySelector('.decks')) && document.querySelector('#next').contains(document.querySelector('#party-open'))") and pg.locator("#next .decks").bounding_box()["y"] - foot("#once") < 40)
    href = pg.locator("#to-pair").get_attribute("href")
    ok("놀이: 두 상표 자세히 맞대기가 열림 " + unquote(href), c.request.get(root.rstrip("/") + href.split("#")[0]).ok and ("/pair/" in href or "/check/#a=" in unquote(href)))
    no_share()
    pg.locator("#send").tap()
    pg.locator("#paper img").wait_for()
    copied = pg.evaluate("navigator.clipboard.readText()")
    link = copied.split()[-1]
    ok("놀이: [보내기]가 결과 글, 결과 주소, 확인서 그림까지 한 번에", line in copied and "출처: GenRank.com" in copied and "r=1" in link and "&n=" not in link and (care in copied) == other and line in pg.locator("#paper img").get_attribute("alt") and pg.locator("#paper .save").get_attribute("href").startswith("blob:"))
    ok("놀이: 그림을 보낼 수 있는 브라우저에는 그림과 글과 주소를 함께 넘김", pg.evaluate("""async () => { let got; Object.defineProperty(navigator, 'share', { value: async (x) => { got = x; }, configurable: true }); Object.defineProperty(navigator, 'canShare', { value: () => true, configurable: true }); document.querySelector('#send').click(); await new Promise((r) => setTimeout(r, 200)); return got.files.length === 1 && got.files[0].size > 20000 && got.text.includes('r=1'); }"""))
    c2 = b.new_context(viewport={"width": 390, "height": 844}, **phone)
    friend = c2.new_page()
    friend.goto(link)
    ok("놀이: 보낸 주소를 열면 결과가 바로 보임: " + text("#who", friend), text("#who", friend) == {"오늘은 내가 삽니다": "오늘은 보낸 사람이 삽니다", "오늘은 상대가 삽니다": "보낸 사람은 오늘 안 삽니다"}[line] and friend.locator("#card .turned h2").all_inner_texts() == last and friend.evaluate("localStorage.getItem('kin:play')") is None)
    friend.locator("#once").tap()
    ok("놀이: 결과를 본 사람도 [한 판 더]로 바로 시작", friend.locator("#cups .cup:enabled").count() == n and "#" not in friend.url)
    c2.close()
    pg.reload()
    mine = pg.locator(f'[data-rows="{first["field"]}"] [data-week="{week}"] .mine').inner_text()
    ok("놀이: 새로 고쳐도 지난 기록이 남음: " + mine, f"{at}번째에 만나" in mine and "1번" in mine and opened() == 0)

    # 여럿이
    pg.locator("#party-open").tap()
    pg.locator("#more-who").tap()
    boxes = pg.locator("#party [name=who]:visible")
    for i, name in enumerate(("민준", "서연", "<b>철</b>")):
        boxes.nth(i).fill(name)
    pg.locator("#party [type=submit]").tap()
    ok("놀이: 세 사람 이름이 차례로 놓이고 글자 그대로 보임", pg.locator("#seats li").all_inner_texts() == ["민준", "서연", "<b>철</b>"] and "민준 차례" in text("#turn"))
    shut().nth(3).tap()
    pg.wait_for_timeout(1800)
    ok("놀이: 여럿이면 다음 사람이 직접 뒤집음", opened() == 1 and "서연 차례" in text("#turn"))
    before = pg.locator("#cups .cup.open").get_attribute("aria-label")
    pg.reload()
    ok("놀이: 새로 고쳐도 하던 놀이가 이어짐", opened() == 1 and pg.locator("#cups .cup.open").get_attribute("aria-label") == before and "서연 차례" in text("#turn"))
    no_share()
    Handler.asked.clear()
    pg.locator("#hand").tap()
    pg.wait_for_timeout(200)
    link = pg.evaluate("navigator.clipboard.readText()").split()[-1]
    c2 = b.new_context(viewport={"width": 390, "height": 844}, **phone)
    friend = c2.new_page()
    friend.goto(link)
    ok("놀이: 넘겨받은 친구도 같은 자리, 같은 차례", friend.locator("#cups .cup.open").get_attribute("aria-label") == before and "서연 차례" in text("#turn", friend))
    ok("놀이: 이름은 서버로 가지 않음", not any("민준" in unquote(x) or "s=" in x for x in Handler.asked))
    c2.close()
    pg.goto(root + f"play/#k=coffee&w={P['decks'][2]['boards'][0]['week']}&s=5")
    ok("놀이: 뒤집은 것이 없는 주소를 받아도 하던 놀이를 지우지 않음", opened() == 0 and pg.locator("#held").is_visible() and saved()["held"]["f"])
    pg.locator("#held").tap()
    ok("놀이: [하던 놀이로 돌아가기]", opened() == 1 and pg.locator("#cups .cup.open").get_attribute("aria-label") == before and "서연 차례" in text("#turn") and not pg.locator("#held").is_visible())
    out()
    at, line = opened(), text("#who")
    ok(f"놀이: 여럿이 한 판도 끝나고 {at}번째의 사람이 삼: {line}", line == f"오늘은 {['민준이', '서연이', '<b>철</b>이'][(at - 1) % 3]} 삽니다" or (at % 3 == 0 and "<b>철</b>" in line))
    pg.locator("#once").tap()
    ok("놀이: [한 판 더]는 같은 사람들로", opened() == 0 and pg.locator("#seats li").count() == 3 and shut().count() == n)
    pg.locator("#alone").tap()
    ok("놀이: 여럿 뒤에 [혼자 하기]로 돌아감", not pg.locator("#seats").is_visible() and not pg.locator("#alone").is_visible() and "상대 차례는 저절로" in text("#turn"))
    shut().first.tap()
    pg.locator("#party-open").tap()
    pg.locator("#party [name=who]").first.fill("지")
    pg.wait_for_timeout(2200)
    ok("놀이: 이름을 적는 동안 상대가 뒤집지 않고 초점도 그대로", opened() == 1 and pg.evaluate("document.activeElement.name") == "who")
    pg.locator("#party-open").tap()
    pg.wait_for_timeout(1900)
    ok("놀이: 칸을 닫으면 상대 차례가 이어짐", opened() == 2)
    pg.locator("#log-wipe").tap()
    ok("놀이: [기록 지우기]는 하던 놀이와 이름까지 지움", pg.evaluate("localStorage.getItem('kin:play')") is None and pg.locator("#party [name=who]").first.input_value() == "")

    # 분야 셋, 지난 주, 규칙이 화면에서도 같은지
    pg.evaluate("localStorage.clear()")
    fresh()
    for deck in P["decks"]:
        pg.locator(f'[data-deck="{deck["field"]}"]').tap()
        b0 = deck["boards"][0]
        ok(f"놀이: {deck['name']}를 고르면 {deck['pack']} {b0['n']}개", shut().count() == b0["n"] and f"{deck['pack']} {b0['n']}개" in text(".when") and text("#drew") == deck["note"] and pg.locator("#ask").get_attribute("href") == deck["ask"] and f"{deck['pack']}" in text("#react"))
        ok(f"놀이: {deck['name']} 한 판도 끝남", out() < 40)
        shot(pg, f"play-{deck['field']}")
        old = deck["boards"][-1]
        pg.locator(f'[data-rows="{deck["field"]}"] details > summary').tap()
        pg.locator(f'[data-rows="{deck["field"]}"] [data-play="{old["week"]}"]').tap()
        ok(f"놀이: {deck['name']} 지난 주의 것도 열림", old["week"] in text("#when") and shut().count() == old["n"])
    rule = pg.evaluate("""() => { const P = JSON.parse($('#play').textContent), C = Object.values(P.cards), out = []; C.forEach((a, i) => C.forEach((b, k) => { if (i !== k) out.push(kinCups(a, b) === (a.brand !== b.brand && a.no === b.no)); })); return [out.every(Boolean), C.some((a) => C.some((b) => a.name === '서울우유 커피타운' && b.name === '서울우유 강릉커피' && a.no === b.no && !kinCups(a, b)))]; }""")
    ok("놀이: 형제 규칙은 상표가 다르고 번호가 같을 때만. 커피타운과 강릉커피는 아님", all(rule))
    seen = pg.evaluate("""() => { const P = JSON.parse($('#play').textContent), ends = {}; let bad = 0; for (const k of P.decks) for (const b of k.boards) for (let s = 0; s < 300; s++) { const r = shuffled(b.cards, s).map((x) => P.cards[x.card]), i = r.findIndex((x, i) => r.slice(0, i).some((y) => kinCups(x, y))); if (new Set(r).size !== b.cards.length || i < 1) bad++; else if (b === k.boards[0]) (ends[k.field] ||= {})[r[i].no] = 1; } return [bad, Object.fromEntries(Object.entries(ends).map(([k, v]) => [k, Object.keys(v).length]))]; }""")
    ok(f"놀이: 분야와 주마다 300번씩 섞어도 빠지지 않고 반드시 끝남. 끝나는 번호의 가짓수 {seen[1]}", seen[0] == 0 and seen[1][first["field"]] >= 2 and seen[1]["protein"] >= 2)
    future = pg.evaluate("""() => { const P = JSON.parse($('#play').textContent); return P.decks.flatMap((k) => k.boards.flatMap((b) => b.cards.filter((x) => P.cards[x.card].says[x.say].week > b.week || x.last > b.week))).length; }""")
    ok("놀이: 고른 주보다 뒤에 나온 AI의 말은 보이지 않음", future == 0)

    def turn(field, w, want):
        """두 장이 want에 맞게 놓이는 씨앗을 찾아 그 둘을 뒤집고 한 줄을 읽는다."""
        hit = pg.evaluate("""([field, w, want]) => { const P = JSON.parse($('#play').textContent), b = P.decks.find((x) => x.field === field).boards.find((x) => x.week === w), ok = eval(want); for (let s = 0; s < 400; s++) { const r = shuffled(b.cards, s).map((x) => P.cards[x.card]); for (let i = 0; i < r.length; i++) for (let k = 0; k < r.length; k++) if (i !== k && !kinCups(r[i], r[k]) && ok(r[i], r[k])) return [s, i, k]; } }""", [field, w, want])
        fresh(f"play/#k={field}&w={w}&s={hit[0]}&n=%EA%B0%80,%EB%82%98%EB%9D%BC&f={hit[1]}")
        pg.locator("#cups .cup").nth(hit[2]).tap()
        return text("#react")
    coffee = P["decks"][2]
    old = next(x["week"] for x in coffee["boards"] if sum(cards[str(y["card"])]["brand"] == "서울우유" for y in x["cards"]) > 1)
    ok("놀이: 같은 상표 둘은 형제가 아니라고 알림", "서울우유끼리는 번호가 같아도 형제로 치지 않습니다" in turn("coffee", old, "(a, b) => a.brand === '서울우유' && b.brand === '서울우유' && a.no === b.no"))
    ok("놀이: 이름이 같고 번호가 다르면 그렇게", "이름은 같은데 번호가 다릅니다" in turn("coffee", coffee["boards"][0]["week"], "(a, b) => a.label === b.label"))
    ok("놀이: 상표가 하나뿐이면 다른 상표와 견줬다고 하지 않음", "아직 커피빈만 나왔습니다" in turn("coffee", coffee["boards"][0]["week"], "(a, b) => a.brand === '커피빈' && b.brand === '커피빈' && a.label !== b.label && a.no !== b.no"))
    past = first["boards"][3]
    late = next(i for i, x in enumerate(past["cards"]) if x["last"] < past["week"]) if past["before"] else None
    if late is None:
        past = next(x for x in first["boards"] if x["before"])
        late = next(i for i, x in enumerate(past["cards"]) if x["last"] < past["week"])
    spot = pg.evaluate("([list, i]) => shuffled(list.map((_, k) => k), 3).indexOf(i)", [past["cards"], late])
    fresh(f"play/#k={first['field']}&w={past['week']}&s=3&n=a,b&f={spot}")
    ok("놀이: 앞선 주에 권한 것이면 마지막으로 권한 주를 말함", f"{past['week']} 주까지는 {past['cards'][late]['last']} 주에 마지막으로 권했습니다" in text("#card"))

    fresh("play/#k=coin&w=1999-01-01&s=zz&n=,,&f=99.1.1.x")
    ok("놀이: 깨진 주소면 새로 놓고 알림", "새로 놓았습니다" in text("#told") and shut().count() == n)
    for junk in ('{"log":[1,{"w":3}],"now":{"w":"x"},"names":7}', '{"now":{"k":"coin","w":"%s","s":3,"n":[],"f":["a",null,99]}}' % week, '{"now":{"k":"coin","w":"%s","s":3,"n":5,"f":"12"},"held":[]}' % week, "[]", "null", "{{"):
        pg.evaluate("x => localStorage.setItem('kin:play', x)", junk)
        fresh()
        ok("놀이: 저장한 것이 깨져도 열림 " + junk[:40], shut().count() == n and opened() == 0)
    ok("놀이: 저장이 될 때는 이 기기에만 적힌다고", pg.locator("#log-kept").is_visible() and not pg.locator("#log-lost").is_visible())
    c3 = b.new_context(viewport={"width": 390, "height": 844}, **phone)
    c3.add_init_script("Storage.prototype.setItem = () => { throw new Error('막힘'); };")
    q = c3.new_page()
    q.on("pageerror", lambda e: errors.append(str(e)))
    q.goto(root + "play/")
    ok("놀이: 저장이 막히면 놀이 쪽에서 알리고, 이 기기에 적힌다고 하지 않음", "저장이 막혀" in text("#told", q) and q.locator("#log-lost").is_visible() and not q.locator("#log-kept").is_visible())
    ok("놀이: 저장이 막혀도 한 판이 끝남", out(p=q) < 30)
    c3.close()
    ok(f"놀이: 화면 오류 없음 {errors}", not errors)
    c.close()
    for _ in range(12):  # 섞는 차례는 그때그때 다르다. 첫 두 개가 형제면 판이 끝나 볼 것이 없으므로 새로 섞는다. 그래야 시험의 가짓수가 늘 같다
        c = b.new_context(viewport={"width": 1280, "height": 800})
        pg = c.new_page()
        pg.goto(root + "play/")
        pg.locator("#cups .cup").first.focus()
        pg.keyboard.press("Enter")
        pg.wait_for_function("document.querySelectorAll('#cups .cup.open').length === 2")
        pg.wait_for_timeout(100)
        if not pg.locator("#cups .cup.kin").count():
            break
        c.close()
    ok("놀이: 자판만으로도 다음 것에 초점이 놓임", pg.evaluate("document.activeElement.matches('.cup:not(.open)')"))
    c.close()
    c = b.new_context(java_script_enabled=False, viewport={"width": 390, "height": 844})
    pg = c.new_page()
    pg.goto(root + "play/")
    pg.locator("details", has_text="코인육수: 이름과 번호 모두 보기").last.locator("summary").click()
    ok("놀이: 스크립트가 꺼져도 하는 법과 번호가 보이고, 못 쓰는 단추는 감춤", "스크립트가 꺼져" in pg.locator("#playing").inner_text() and pg.locator(".cupcard:visible .key b").count() == sum(x["field"] == "coin" for x in cards.values()) and "형제를 찾은 사람이" in pg.locator("#playing").inner_text() and not any(pg.locator(x).first.is_visible() for x in ("#party-open", ".decks button", ".boards button")))
    c.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    srv = serve()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    root = f"http://127.0.0.1:{srv.server_address[1]}/"
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        phone = {"has_touch": True, "is_mobile": True, "device_scale_factor": 2}

        def shot(pg, name):
            if shots:
                shots.mkdir(parents=True, exist_ok=True)
                pg.screenshot(path=shots / f"{name}.png")

        def again():
            """첫 화면 맨 위의 띠. 접혀 있으면 펴서 읽는다."""
            if pg.locator("#again > details > summary").is_visible() and not pg.locator("#again > details[open]").count():
                pg.locator("#again > details > summary").tap()
            return pg.locator("#again").inner_text()

        met = lambda pg: pg.locator(".stage.met").count() == 1

        def coin(pg):
            """첫 화면의 맞대는 자리를 코인육수 쌍으로 바꾼다. AI가 두 값을 적은 쌍이다."""
            pg.locator("#chips a", has_text="코인육수").click()
            pg.locator(".stage[data-pair='샘표-연두-해통령']").wait_for()
            pg.wait_for_timeout(700)
        down = lambda pg: pg.evaluate("scrollTo({ top: document.querySelector('#stage-box').getBoundingClientRect().top + scrollY - 6, behavior: 'instant' })")  # 두 컵을 맞대는 자리로
        for w, h in ((320, 640), (360, 740), (375, 667), (390, 844), (412, 915)):  # 첫 화면의 주인공은 번호 비추기
            c = b.new_context(viewport={"width": w, "height": h}, **phone)
            pg = c.new_page()
            pg.goto(root)
            lens, floor = pg.locator("#lens").bounding_box(), h - pg.locator(".nav").bounding_box()["height"]
            ok(f"{w}x{h}: 넘기지 않고 [번호 비추기]가 보임 ({lens['y'] + lens['height']:.0f} / {floor:.0f})", pg.evaluate("scrollY") == 0 and lens["y"] + lens["height"] <= floor and lens["height"] >= 60)
            ok(f"{w}x{h}: 정말 나오는 기록 하나가 이어서 보임", pg.locator(".peek .who").bounding_box()["y"] < floor and all(x in " ".join(pg.locator(".peek").inner_text().split()) for x in (f"AI가 권한 {len(recommended()[SHOWN])}개는 상표가 {len(finding(SHOWN)['brands'])}가지입니다", *finding(SHOWN)["brands"])))
            shot(pg, f"home-{w}")
            c.close()
        for w, h in ((320, 640), (360, 740), (375, 667), (390, 844), (412, 915)):
            c = b.new_context(viewport={"width": w, "height": h}, **phone)
            pg = c.new_page()
            pg.goto(root)
            down(pg)
            btn = pg.locator(".meet").bounding_box()
            floor = h - pg.locator(".nav").bounding_box()["height"]  # 아래쪽 메뉴에 가리지 않는 곳까지
            ok(f"{w}x{h}: 두 컵과 단추가 한 화면 안, 아래쪽 메뉴 위에 보임 ({btn['y'] + btn['height']:.0f} / {floor:.0f})", btn["y"] + btn["height"] <= floor)
            hook = pg.locator(".stage .tags").first
            ok(f"{w}: AI가 두 컵을 소개한 말이 단추 위에 보임", hook.bounding_box()["y"] < btn["y"] and all(x in " ".join(hook.inner_text().split()) for x in ("진한 커피 향과 깔끔한 마무리", "코코아의 은은한 단맛")))
            ok(f"{w}: 단추 바로 아래에 단서", 0 < pg.locator(".before .caveat").bounding_box()["y"] - btn["y"] - btn["height"] < 30 and pg.locator(".before .caveat").inner_text() == "등록 기록 기준이며, 실제 제조원은 제품 뒷면에서 확인하세요.")
            ok(f"{w}: 제목이 답을 먼저 말하지 않음", pg.locator(".stage h2").first.inner_text().split() == "맥심 T.O.P와 서울우유 커피타운, 둘이 형제라고요?".split())
            ok(f"{w}: 맞대기 전에는 빈 번호 칸이 보이지 않음", not pg.locator(".digits").first.is_visible())
            cell = pg.locator(".digits .ra li").first
            shot(pg, f"first-{w}")
            swipe(pg, pg.locator(".pack.a .turn").bounding_box(), 24)
            pg.wait_for_timeout(700)
            ok(f"{w}: 조금만 끌면 제자리로 돌아감", not met(pg))
            still = pg.evaluate("scrollY")
            swipe(pg, pg.locator(".pack.a .turn").bounding_box(), 150)
            pg.wait_for_timeout(700)
            ok(f"{w}: 손가락으로 끌면 맞물림", met(pg) and pg.locator(".verdict").is_visible())
            ok(f"{w}: 번호가 맞물리는 동안 쪽이 움직이지 않음", pg.evaluate("scrollY") == still)
            pg.wait_for_timeout(1700)  # 도장이 찍힌 뒤 결과가 보이게 부드럽게 내려간다. 멈춘 뒤에 다음 손짓
            ok(f"{w}: 번호 11칸이 한 줄, 한 칸 {cell.bounding_box()['width']:.0f}px, 글자 {cell.evaluate('n => parseFloat(getComputedStyle(n).fontSize)'):.0f}px", cell.bounding_box()["width"] >= (22 if w < 360 else 26) and pg.evaluate("new Set([...document.querySelectorAll('.digits .ra li')].map(n => n.getBoundingClientRect().top)).size") == 1)
            box = pg.locator(".digits").bounding_box()
            ok(f"{w}: 맞물린 번호 두 줄이 가려지지 않고 화면 안에 다 보임", box["y"] >= 0 and box["y"] + box["height"] <= floor)
            head = pg.locator(".verdict h2").bounding_box()
            todo = pg.locator(".verdict .todo li").first.bounding_box()
            if h > 640:
                ok(f"{w}: 도장 뒤 결과 문장과 첫 할 일이 같은 화면에 보임 ({todo['y'] + todo['height']:.0f} / {floor:.0f})", head["y"] > 0 and todo["y"] + todo["height"] <= floor)
            else:
                ok(f"{w}: 도장 뒤 결과 문장이 같은 화면에 보임", head["y"] > 0 and head["y"] + head["height"] <= floor)
            shot(pg, f"met-{w}")
            y = pg.evaluate("scrollY")
            swipe(pg, pg.locator(".pack.b .turn").bounding_box(), 0, -90)
            pg.wait_for_timeout(500)
            ok(f"{w}: 맞물린 뒤에도 포장 위에서 쪽이 넘어감", pg.evaluate("scrollY") > y)
            pg.locator(".apart").tap()
            pg.wait_for_timeout(700)
            ok(f"{w}: 다시 떼어 놓기", not met(pg))
            down(pg)
            still = pg.evaluate("scrollY")
            swipe(pg, pg.locator(".pack.b .turn").bounding_box(), 0, -120)
            pg.wait_for_timeout(400)
            ok(f"{w}: 포장 위에서 위로 밀면 쪽이 내려감", pg.evaluate("scrollY") > still + 20 and not met(pg))
            down(pg)
            pg.wait_for_timeout(100)
            pg.locator(".pack.b .turn").tap()
            pg.wait_for_timeout(700)
            ok(f"{w}: 포장을 두드려도 맞물림", met(pg))
            c.close()

        for w, h in ((320, 640), (360, 740), (375, 667), (375, 812), (390, 844)):  # 다시 올 이유가 두 컵과 같은 화면 안에: 커피 내기
            c = b.new_context(viewport={"width": w, "height": h}, **phone)
            pg = c.new_page()
            pg.goto(root)
            down(pg)
            row = pg.locator(".weekrow").bounding_box()
            floor = h - pg.locator(".nav").bounding_box()["height"]
            told = " ".join(pg.locator(".weekrow").inner_text().split())
            ok(f"{w}x{h}: 두 컵과 같은 화면 안에 [커피 내기 한 판] ({row['y'] + row['height']:.0f} / {floor:.0f}) {told}", row["y"] + row["height"] <= floor and re.fullmatch(r"커피 살 사람 정하기( 봉지 \d+개 뒤집기 놀이로)? 커피 내기 한 판", told) and ("뒤집기 놀이로" in told or w == 320))
            pg.locator(".weekrow .btn").tap()
            pg.wait_for_url("**/play/")
            ok(f"{w}x{h}: 누르면 바로 뒤집을 수 있음", pg.locator("#cups .cup:enabled").count() >= 5)
            c.close()
        play_flow(b, ok, shot, root, phone)

        c = b.new_context(viewport={"width": 390, "height": 844}, **phone)
        c.grant_permissions(["clipboard-read", "clipboard-write"], origin=root.rstrip("/"))
        pg = c.new_page()
        pg.goto(root)
        for name in ("단백질", "콜라겐", "선크림", "유산균", "컵커피", "코인육수"):
            pg.locator("#chips a", has_text=name).tap()
            pg.wait_for_timeout(500)
            pg.locator(".meet").tap()
            pg.locator(".stage.met").wait_for()
            ok(f"분야 {name}: 맞대면 결과가 보임", "형제입니다" in pg.locator(".verdict").inner_text())

        pg.locator(".stage .watch").tap()
        ok("이 쌍 담아 두기", "담았습니다" in pg.locator(".stage .kept").inner_text() and "빼기" in pg.locator(".stage .watch").inner_text())
        pg.goto(root + "check/")
        err = lambda s: pg.locator(f"#err-{s}").inner_text()
        go = lambda: pg.locator("#check button[type=submit]").tap()

        def fill(a, z):
            pg.locator("#no-a").fill(a)
            pg.locator("#no-b").fill(z)
            go()
            pg.wait_for_timeout(150)
        fill("", "")
        ok("빈 칸: " + err("a"), "번호를 넣어" in err("a"))
        fill("2018", "20180596498")
        ok("짧은 번호: " + err("a"), "지금 4자리" in err("a"))
        fill("8801005300889", "20180596498")
        ok("바코드: " + err("a"), "바코드 숫자" in err("a"))
        fill("12345678901", "20180596498")
        ok("다른 줄 번호: " + err("a"), "19나 20" in err("a"))
        fill("F1) 2018059649848 / F2) 2022085736417", "20180596498")
        ok("번호 두 개: " + err("a"), "두 개" in err("a") and pg.locator("#pick-a button").count() == 2)
        for raw in ("F1)20180596498 48 F2)20220857364 17", "2018059649848 2022085736417", "Ｆ１)２０１８０５９６４９８ 48 F2)20220857364 17"):
            fill(raw, "20180596498-1")
            ok(f"번호 둘을 붙여 넣으면 고르게 함: {raw[:14]}", "두 개" in err("a") and not pg.locator("#result").is_visible() and pg.locator("#pick-a button").count() == 2)
        pg.locator("#pick-a button").nth(1).tap()
        pg.wait_for_timeout(150)
        ok("F2를 고르면 F2로 판정", "사촌입니다" in pg.locator("#result").inner_text() and pg.locator("#no-a").input_value() == "20220857364-17" and err("a") == "")
        same = "(raw, want) => { const r = parse(raw); return r.err ? r.err === want : r.no + '-' + r.tail === want; }"
        for raw, want in (("F2 2022085736417", "20220857364-17"), ("F1:2018059649848", "20180596498-48"), ("F1 20180596498 48", "20180596498-48"), ("F22022085736417", "20220857364-17"), ("2027.10.01 20180596498-39", "20180596498-39"), ("20180596498-39 2027.10.01까지", "20180596498-39"), ("소비기한 2027년 10월 1일 F1 2018059649839", "20180596498-39"), ("20180596498-0039", "20180596498-39"), ("2018 0596 4981", "20180596498-1"), ("２０１８０５９６４９８", "20180596498-"), ("200703911551402", "20070391155-1402"), ("1" * 60, "long"), ("20990000001", "year"), ("8801005300889", "barcode"), ("2027.10.01", "date"), ("2028.04.13F2", "date"), ("멸치 다시마", "none")):
            ok(f"번호 읽기 {raw[:32]} → {want}", pg.evaluate(f"([a, b]) => ({same})(a, b)", [raw, want]))
        pg.locator("#no-a").fill("F2)20220857364")
        ok("칸 아래 자리 표시가 읽은 번호와 같음", pg.locator(".no.a .live i.on, .no.a .live i.same, .no.a .live i.diff").count() == 11)
        shot(pg, "error")
        res = lambda: pg.evaluate("['#result', '#price', '#proof'].map(s => document.querySelector(s)).filter(n => !n.hidden).map(n => n.innerText).join('\\n')")
        fill("20180596498", "")
        ok("하나만 넣어도 그 번호의 제품을 보여 줌", "샘표 연두" in res() and "번호를 넣어" in err("b"))
        fill("19991234567", "20180596498")
        ok("자료에 없는 번호", "아직 자료에 없는 번호" in res() and pg.locator("#price #then a[href*=foodsafetykorea]").is_visible())
        shot(pg, "unknown")
        fill("20180596498-48", "2018 0596 4981")
        ok("형제 판정", "형제입니다" in res() and "같은 제품은 아닙니다" in res())
        order = [res().find(x) for x in ("형제입니다", "534원/알", "GenRank.com에서 이 질문 보기", "형제면 원재료를 보고", "여기에 올라 있는")]
        ok("결과 바로 아래 할 일, 이어서 그 번호의 AI 문장과 원문 링크", -1 not in order and order[0] < order[3] < order[1] < order[4] and pg.locator('#proof .say a[href*="genrank.com/ko-kr/q/"]').count() == 2)
        fill("2022085736417", "20180596498-1")
        ok("F2 봉지와 F1 번호는 사촌", "사촌입니다" in res())
        shot(pg, "kin")
        fill("20210352084", "20250565377")
        ok("사촌 판정과 할 일", "사촌입니다" in res() and "회사는 같습니다. 원재료명" in res())
        fill("20180596498", "20240683424")
        ok("다른 곳 판정과 할 일", "번호로는 다른 곳" in res() and "3번째 자리" in res() and "값과 원재료로 고르세요" in res())
        fill("20180596498", "19991234567")
        ok("모르는 번호와 맞대면 회사는 아직 모른다고 함", "회사가 같은지는 아직 모릅니다" in res())
        fill("20040020008-3254", "20040020008-2397")
        ok("콜라겐 번호면 할 일도 콜라겐용", "기능성분의 하루 양" in res() and "원재료명" not in res())
        fill("2018059649848", "2018059649848")
        ok("같은 제품 판정과 할 일", "같은 번호입니다" in res() and "소비기한만 견주면" in res())
        # 전에 있던 잘못: 번호에 다른 상표의 AI 문장이 붙었다. 등록된 모든 번호를 화면의 함수에 넣어 본다
        pg.wait_for_function("Object.keys(REGS.items).length > 0")
        wrong = pg.evaluate("""(regs) => regs.filter(([no, tail, own]) => saysFor(parse(no + "-" + tail)).some((s) => !own.includes(s.name))).map((x) => x.join("-"))""", NAMED)
        ok(f"등록된 번호 {len(NAMED)}개에 붙는 AI 문장이 모두 그 상표의 것 {wrong[:3]}", len(NAMED) > 500 and not wrong)
        fill("20180596498-9", "20220857364-1")
        ok("육수명장 사골에 연두 소개가 붙지 않음", "이 제품을 소개한 AI 문장은 아직" in res() and "시크릿코인이 더 간단해요" in res() and "연두링" not in res() and "사골육수" in res())
        fill("20180596498", "20180596498-1")
        near = pg.locator("#proof .near")
        ok("앞 11자리만 넣으면 그 번호의 제품이라고 말하고 상표별로 나눔", "올라 있는 제품 가운데 AI가 권한 것들" in near.inner_text() and near.locator("> b").all_inner_texts() == ["샘표 연두", "해통령", "시크릿코인"])
        shot(pg, "near")
        for name, want in (("사촌", "사촌입니다"), ("다른 곳", "번호로는 다른 곳"), ("형제", "형제입니다")):
            pg.locator("[data-ex]", has_text=name).tap()
            pg.wait_for_timeout(200)
            ok(f"예시 {name}", want in res())
        ok("번호로 맞대면 이름으로 골랐다는 말이 없음", "이름으로 골랐습니다" not in res())
        fill("20180596498-39", "20180596498-1")
        for n, v in (("na", "빨간 봉지"), ("pa", "5,580"), ("ca", "20"), ("nb", "노란 봉지"), ("pb", "0"), ("cb", "40")):
            pg.locator(f"#price [name={n}]").fill(v)
        ok("값이 0이면 까닭을 알림", "0보다 큰" in pg.locator("#unit").inner_text())
        pg.locator("#price [name=pb]").fill("18900")
        ok("하나에 얼마: " + pg.locator("#unit").inner_text(), "279원" in pg.locator("#unit").inner_text() and "473원" in pg.locator("#unit").inner_text())
        pg.locator("#price [name=ca]").fill("140g")
        ok("g과 개수를 섞으면 계산하지 않음: " + pg.locator("#unit").inner_text()[:12], "단위가 섞였습니다" in pg.locator("#unit").inner_text() and "쌉니다" not in pg.locator("#unit").inner_text())
        pg.locator("#price [value=g]").check()
        ok("단위를 바꾸면 양을 새로 넣게 비움", pg.locator("#price [name=ca]").input_value() == "" and pg.locator("#price [name=cb]").input_value() == "")
        pg.locator("#price [name=ca]").fill("140g")
        pg.locator("#price [name=cb]").fill("150")
        ok("g으로 견줌: " + pg.locator("#unit").inner_text(), pg.locator("#unit").inner_text().startswith("100g에 왼손 3,986원"))
        pg.locator("#price [value=개]").check()
        pg.locator("#price [name=ca]").fill("20알")
        pg.locator("#price [name=cb]").fill("40")
        pg.locator("#keep").tap()
        ok("수첩에 적음", "수첩에 적었습니다" in pg.locator("#kept").inner_text())
        ok("이름을 넣지 않은 칸 없이 적음", pg.evaluate("Store.read().pairs[0].a.name") == "빨간 봉지")
        pg.evaluate("() => { const v = JSON.parse(localStorage.getItem('kin:book')); const p = v.pairs[0]; p.day = p.a.day = p.b.day = '2026-12-01'; localStorage.setItem('kin:book', JSON.stringify(v)); }")
        pg.locator("#price [name=pa]").fill("삼천")
        pg.locator("#keep").tap()
        ok("잘못된 값이면 적지 않음", "고친 뒤" in pg.locator("#kept").inner_text() and pg.evaluate("Store.read().pairs[0].day") == "2026-12-01")
        pg.locator("#price [name=pa]").fill("₩６,２００원")
        ok("값 칸 아래 지난번 값: " + pg.locator("#was").inner_text()[:44], all(x in pg.locator("#was").inner_text() for x in ("지난번(2026-12-01) 하나에 279원", "오늘 310원, 31원 올랐습니다")))
        pg.locator("#keep").tap()
        pg.locator("#price [name=pa]").fill("4980")
        pg.locator("#keep").tap()
        ok("같은 날 고쳐 적어도 지난번은 그대로", pg.evaluate("Store.read().pairs[0].a.was.day") == "2026-12-01" and pg.evaluate("Store.read().pairs[0].a.was.unit") == 279)
        for n in ("pa", "ca", "pb", "cb"):
            pg.locator(f"#price [name={n}]").fill("")
        pg.locator("#keep").tap()
        ok("값을 비운 채 적어도 적어 둔 값이 그대로", pg.evaluate("[Store.read().pairs[0].a.unit, Store.read().pairs[0].b.unit]") == [249, 472.5] and "그대로 두었습니다" in pg.locator("#kept").inner_text())
        pg.locator("#no-b").fill("20180596498-2")
        ok("번호를 고치면 앞 결과와 값 칸을 거둠", not pg.locator("#result").is_visible() and not pg.locator("#price").is_visible())
        go()
        pg.wait_for_timeout(150)
        ok("다른 쌍에 앞 쌍의 이름과 값이 남지 않음", all(pg.locator(f"#price [name={n}]").input_value() == "" for n in ("na", "pa", "ca", "nb", "pb", "cb")) and pg.locator("#unit").inner_text() == "")
        pg.locator("#keep").tap()
        two = pg.evaluate("[Store.read().pairs[0].a.name, Store.read().pairs[0].b.name]")
        ok(f"이름을 비워도 틀린 이름을 적지 않음: {two}", two == ["샘표 연두", "시크릿코인"])
        fill("20180596498-58", "20180596498-777")
        pg.locator("#keep").tap()
        ok("모르는 번호는 어느 손인지만 적음", pg.evaluate("Store.read().pairs[0].b.name") == "오른손 제품")
        pg.evaluate("() => { const v = JSON.parse(localStorage.getItem('kin:book')); v.pairs = v.pairs.slice(2); localStorage.setItem('kin:book', JSON.stringify(v)); }")
        fill("20180596498-1", "20180596498-39")
        ok("손을 바꿔 들어도 수첩의 이름을 채움", pg.locator("#price [name=na]").input_value() == "노란 봉지" and pg.locator("#price [name=nb]").input_value() == "빨간 봉지")
        fill("20180596498-39", "20180596498-1")
        for n, v in (("pa", "4980"), ("ca", "20")):
            pg.locator(f"#price [name={n}]").fill(v)
        pg.goto(root + "about/")
        pg.go_back()
        ok("뒤로 와도 번호와 결과가 있음", "형제입니다" in res() and pg.locator("#no-a").input_value() == "20180596498-39" and pg.locator("#price [name=pa]").input_value() == "4980")
        ok("주소에 번호를 남기지 않음: " + pg.url.removeprefix(root), pg.url == root + "check/")
        pg.evaluate("Object.defineProperty(navigator, 'share', { value: undefined })")
        pg.locator("#share").tap()
        pg.wait_for_timeout(200)
        clip = pg.evaluate("navigator.clipboard.readText()")
        ok("결과 보내기: 공유가 없으면 복사", "복사했습니다" in pg.locator("#kept").inner_text() and "/check/#a=20180596498-39&b=20180596498-1" in clip)
        pg.goto(root + "note/")
        ok("수첩: 새 값과 지난번 값", "249원" in pg.locator("#book").inner_text() and "279원" in pg.locator("#book").inner_text() and "30원 내렸습니다" in pg.locator("#book").inner_text())
        ok("수첩에 담아 둔 쌍", "담아 둔 쌍" in pg.locator("#watching").inner_text() and "지금까지 5편" in pg.locator("#watching").inner_text())
        shot(pg, "note")
        pg.goto(root)
        ok("다시 오면 첫 화면이 지난 값과 단추를 보임: " + again()[:40], all(x in again() for x in ("오늘 적은 값", "빨간 봉지: 하나에 249원", "지난번보다 30원 내렸습니다", "오늘 값 넣기")) and pg.locator("#again .btn").get_attribute("href").startswith("/check/#a=20180596498-39&b=20180596498-1"))
        pg.locator("#chips a", has_text="선크림").tap()
        pg.wait_for_timeout(300)
        pg.goto(root + "check/")
        pg.goto(root)
        ok("고른 분야가 다른 쪽에 갔다 와도 그대로", "선크림" in pg.locator("#chips a[aria-current]").inner_text() and "닥터지" in pg.locator("#stage-box").inner_text())
        pg.evaluate("sessionStorage.clear()")
        pg.evaluate("localStorage.setItem('kin:book', JSON.stringify({...JSON.parse(localStorage.getItem('kin:book')), seen: '2026-01-04'}))")
        pg.reload()
        told = again()
        ok("오래전에 본 사람: 저장된 자료가 없는 주는 없다고 하고 가장 이른 주와 견줌", all(x in told for x in ("지난번 뒤 달라진 것", "2026-01-04 주의 자료는 저장된 것이 없어 2026-10-25 주와 견줬습니다")))
        pg.evaluate("""() => { const v = JSON.parse(localStorage.getItem('kin:book')); v.watch = { '해통령-시크릿코인': { week: '2026-12-13', both: 8 }, '샘표-연두-해통령': { week: '2026-12-13', both: 5 } }; v.kin = { '20180596498': ['해통령'] }; localStorage.setItem('kin:book', JSON.stringify(v)); }""")
        pg.reload()
        told = again()
        ok("담아 둔 쌍이 달라지면 맨 위에서 알림", all(x in told for x in ("달라진 것 11가지", "그때는 없었고 이번 주에는 함께 권한 쌍", "8편에서 9편", "함께 불리지 않았습니다", "새로 찾은 이름")))
        shot(pg, "again")
        pg.evaluate("() => { const v = JSON.parse(localStorage.getItem('kin:book')); v.watch['해통령-시크릿코인'].both = 12; localStorage.setItem('kin:book', JSON.stringify(v)); }")
        pg.reload()
        ok("편수가 줄면 안 불렸다고 하지 않고 다시 세었다고 함", "12편에서 9편으로 고쳤습니다" in again())
        pg.goto(root + "note/")
        shot(pg, "changes")
        pg.locator("#changes button").tap()
        ok("확인하면 알림이 사라짐", not pg.locator("#changes").is_visible())
        pg.goto(root)
        ok("다음에 열면 같은 소식을 되풀이하지 않음", "달라진 것" not in again())
        pg.goto(root + "note/")
        pg.locator("#wipe-ask").tap()
        ok("모두 지우기 전에 한 번 더 물음", "모두 사라집니다" in pg.locator("#wipe-sure").inner_text())
        pg.locator("#wipe-no").tap()
        ok("그만두면 초점이 지우기 단추로 돌아감", pg.evaluate("document.activeElement.id") == "wipe-ask")
        pg.locator("#wipe-ask").tap()
        pg.locator("#wipe-yes").tap()
        pg.wait_for_timeout(300)
        ok("빈 수첩: 안내가 나오고, 보기 표에는 지어낸 보기라고 적음", pg.locator(".empty").is_visible() and "아직 담은 것이 없습니다" in pg.locator(".empty").inner_text() and "지어낸 보기" in pg.locator("#demo").inner_text())
        pg.evaluate("localStorage.setItem('kin:book', '{깨진')")
        pg.reload()
        ok("깨진 저장 값이 있어도 열림", pg.locator(".empty").is_visible() and "아직 담은 것이 없습니다" in pg.locator(".empty").inner_text())
        pg.evaluate("localStorage.setItem('kin:book', JSON.stringify({ watch: { '해통령-시크릿코인': null }, kin: { x: 1 }, pairs: [{ a: {}, b: 1 }, { a: { no: '20180596498', tail: '1' }, b: { no: '20180596498', tail: '39', name: '나' }, by: 'x' }] }))")
        pg.reload()
        ok("반쯤 깨진 저장 값은 성한 것만 살림", "undefined" not in pg.locator("main").inner_text() and pg.locator("#book .memo").count() == 1)
        pg.evaluate("localStorage.clear()")

        # 전에 있던 잘못: 앞 11자리만 넣은 쌍들이 한 쌍으로 합쳐지거나 덮어썼다
        def put(**v):
            for n, x in v.items():
                pg.locator(f"#price [name={n}]").fill(x)
        kept = lambda: pg.locator("#kept").inner_text()
        pairs = lambda: pg.evaluate("Store.read().pairs.map((p) => [p.a.name, p.b.name, p.a.unit, p.b.unit])")
        price = lambda n: pg.locator(f"#price [name={n}]").input_value()
        eleven = "20180596498"
        pg.goto(root + "check/")
        fill(eleven, eleven)
        ok("뒤 번호가 없으면 이름이 있어야 적힌다고 미리 알림", "이름을 넣어 주세요" in pg.locator("#over").inner_text())
        put(pa="3000", ca="10", pb="5000", cb="10")
        pg.locator("#keep").tap()
        ok("이름이 비면 적지 않고 이름을 받음", "아직 적지 않았습니다" in kept() and pairs() == [] and pg.evaluate("document.activeElement.name") == "na")
        put(na="연두링", nb="연두 링")
        pg.locator("#keep").tap()
        ok("두 이름까지 같으면 적지 않음", "서로 다르게" in kept() and pairs() == [])
        put(nb="해통령")
        pg.locator("#keep").tap()
        fill(eleven, eleven)
        ok("번호를 다시 넣으면 앞 이름과 값이 남지 않음", all(price(n) == "" for n in ("na", "pa", "ca", "nb", "pb", "cb")))
        ok("같은 번호로 적어 둔 쌍을 보여 주고 고르게 함: " + pg.locator("#which button").inner_text(), pg.locator("#which button").inner_text() == "왼손 연두링, 오른손 해통령" and not pg.locator("#was").is_visible())
        pg.goto(root + "check/")
        fill(eleven, eleven)
        put(na="시크릿코인", pa="6000", ca="10", nb="해통령", pb="5000", cb="10")
        pg.locator("#keep").tap()
        ok(f"두 쌍이 따로 남음 {pairs()}", pairs() == [["시크릿코인", "해통령", 600, 500], ["연두링", "해통령", 300, 500]])
        pg.evaluate("() => { const v = JSON.parse(localStorage.getItem('kin:book')); for (const p of v.pairs) p.day = p.a.day = p.b.day = '2026-12-18'; localStorage.setItem('kin:book', JSON.stringify(v)); }")
        pg.goto(root + "note/")
        pg.locator("#book .memo", has_text="연두링, 해통령").locator("a", has_text="다시 맞대고").tap()
        pg.locator("#result").wait_for()
        ok("수첩에서 오면 두 이름이 제자리", (price("na"), price("nb")) == ("연두링", "해통령") and pg.url == root + "check/")
        ok("덮어쓰기 전에 알림: " + pg.locator("#over").inner_text(), "2026-12-18에 적은 값은 지난번 값으로 남습니다" in pg.locator("#over").inner_text())
        put(pa="3000", ca="10", pb="5000", cb="10")
        was = pg.locator("#was").inner_text()
        ok("값이 그대로면 올랐다고 하지 않음: " + was.replace("\n", " "), was.count("그대로입니다") == 2 and "올랐" not in was)
        shot(pg, "over")
        pg.locator("#keep").tap()
        fill(eleven, eleven)
        put(na="해통령", nb="연두링", pa="5500", ca="10", pb="3000", cb="10")
        ok("손을 바꿔 들어도 제 값과 견줌", pg.locator("#was").inner_text().startswith("왼손: 지난번(2026-12-18) 하나에 500원. 오늘 550원, 50원 올랐습니다"))
        ok("같은 날 고쳐 적기 전에 알림", "오늘 적은 값을 고칩니다" in pg.locator("#over").inner_text())
        put(pa="", ca="")
        pg.locator("#keep").tap()
        ok("한쪽만 비워도 그 쪽 값이 그대로", sorted(map(str, pairs())) == sorted(map(str, [["해통령", "연두링", 500, 300], ["시크릿코인", "해통령", 600, 500]])))
        big = "20180596498-39"
        for a, z, x in (("큰 봉지", "작은 봉지", "9000"), ("새 봉지", "헌 봉지", "7000")):
            fill(big, big)
            put(na=a, nb=z, pa=x, ca="30", pb="4000", cb="10")
            pg.locator("#keep").tap()
        ok("번호가 똑같은 두 봉지도 이름으로 갈림", [p[:2] for p in pairs()[:2]] == [["새 봉지", "헌 봉지"], ["큰 봉지", "작은 봉지"]])
        pg.goto(root + "note/")
        ok("수첩에 네 쌍", pg.locator("#book .memo").count() == 4)
        shot(pg, "note-four")

        pg.evaluate("localStorage.clear()")
        pg.goto(root + "check/")
        fill(eleven, eleven)
        put(na="연두링", pa="3000", ca="10", nb="해통령", pb="5000", cb="")
        pg.locator("#keep").tap()
        ok("개수를 비우면 적지 않고 그 칸으로: " + kept(), "오른손 개수가 비어 있습니다" in kept() and pairs() == [] and pg.evaluate("document.activeElement.name") == "cb")
        put(pb="", cb="10")
        pg.locator("#keep").tap()
        ok("값을 비워도 마찬가지", "오른손 값이 비어 있습니다" in kept() and pairs() == [])
        put(pb="5000")
        pg.locator("#keep").tap()
        pg.evaluate("() => { const v = JSON.parse(localStorage.getItem('kin:book')); for (const p of v.pairs) p.day = p.a.day = p.b.day = '2026-12-18'; localStorage.setItem('kin:book', JSON.stringify(v)); }")
        fill("20180596498-1", "20180596498-39")
        ok("뒤 번호 없이 적어 둔 쌍을 알려 줌", "뒤 번호 없이 적어 둔 쌍" in pg.locator("#which").inner_text())
        fill("20180596498-39", "20180596498-1")
        pg.locator("#which button", has_text="왼손 연두링, 오른손 해통령").tap()
        put(pa="3500", ca="10")
        ok("고르면 지난 값과 견줌", "하나에 300원. 오늘 350원, 50원 올랐습니다" in pg.locator("#was").inner_text())
        pg.locator("#keep").tap()
        ok("두 벌이 되지 않고 뒤 번호가 붙음", pg.evaluate("Store.read().pairs.map((p) => [full(p.a), full(p.b), p.a.unit, p.a.was.unit, p.b.unit])") == [["20180596498-39", "20180596498-1", 350, 300, 500]])
        ok("적은 뒤에도 그 쌍으로 이어짐", "오늘 이미 적은 쌍" in pg.locator("#over").inner_text())
        pg.goto(root + "note/")
        ok("수첩에 번호가 보임", "번호 앞 11자리 20180596498, 번호 끝자리(제품마다 다름) 39, 1" in pg.locator("#book").inner_text())
        pg.evaluate("localStorage.clear()")
        pg.goto(root + "check/")
        fill("20180596498-39", "20180596498-1")
        pg.locator("#keep").tap()
        pg.evaluate("() => { const v = JSON.parse(localStorage.getItem('kin:book')); for (const p of v.pairs) p.day = p.a.day = p.b.day = '2026-12-18'; localStorage.setItem('kin:book', JSON.stringify(v)); }")
        fill("20180596498-39", "20180596498-1")
        ok("값 없이 적은 쌍에는 지난 값이 있다고 하지 않음", "아직 적은 값은 없습니다" in pg.locator("#over").inner_text())
        pg.goto(root)
        ok("첫 화면 띠도 마찬가지", "지난번에 맞댄 둘" in again() and "적은 값" not in again())
        pg.goto(root + "check/")
        fill("20180596498-39", "20180596498-1")
        pg.evaluate("location.hash = 'a=20040020008-3254&b=20040020008-2397'")
        pg.wait_for_function("document.querySelector('#no-a').value === '20040020008-3254'")
        pg.go_back()
        pg.wait_for_timeout(200)
        ok("다른 결과 주소를 열었다 뒤로 오면 앞 쌍", pg.locator("#no-a").input_value() == "20180596498-39" and "534원" in res())
        pg.go_forward()
        pg.wait_for_timeout(200)
        ok("앞으로 가면 뒤 쌍", pg.locator("#no-a").input_value() == "20040020008-3254" and "기능성분" in res())

        # 번호 읽기와 값 칸
        pg.goto(root + "check/")
        two = "(raw) => (parse(raw).list || []).map((x) => (x.mark && 'F' + x.mark + ' ') + x.no + '-' + x.tail)"
        f1, f2 = "20180596498-48", "20220857364-17"
        for raw, want in ((f"{f1}(F1) {f2}(F2)", [f"F1 {f1}", f"F2 {f2}"]), (f"{f1} F1, {f2} F2", [f"F1 {f1}", f"F2 {f2}"]), (f"F1) {f1} F2) {f2}", [f"F1 {f1}", f"F2 {f2}"]), (f"{f1} F2 {f2}", [f1, f2]), (f"F1 {f1} {f2}", [f1, f2]), ("소비기한 2027.10.01까지 80g 원재료명: 멸치 12%, 다시마 품목보고번호 " * 3 + f"F1){f1} F2){f2}", [f"F1 {f1}", f"F2 {f2}"])):
            got = pg.evaluate(two, raw)
            ok(f"{raw[-44:]} → {got}", got == want)
        for raw, want in (("20180596498 80g", "20180596498-"), ("20180596498 27.10.01", "20180596498-"), ("20180596498 2027.10", "20180596498-"), ("20180596498-39 5,580원", "20180596498-39")):
            ok(f"번호 뒤 다른 숫자 {raw} → {want}", pg.evaluate(f"([a, b]) => ({same})(a, b)", [raw, want]))
        pg.locator("[data-ex]").first.tap()
        unit = lambda: pg.locator("#unit").inner_text()
        for raw in ("20봉", "20팩", "20묶음", "20ea", "20개입", "20"):
            put(pa="3000", ca=raw, pb="6000", cb="20")
            ok(f"개수 칸의 {raw}을 읽음", "왼손 150원" in unit())
        put(ca="20상자쯤")
        ok("못 읽은 것은 섞였다고 하지 않음", "숫자로 넣어" in unit())
        put(pa="3984", ca="26", pb="19996", cb="6")
        ok("보이는 두 값의 차가 적힌 차와 같음: " + unit(), "3,180원 쌉니다" in unit())
        pg.locator("#price [value=g]").check()
        put(pa="3000", ca="150그램", pb="3000", cb="100g")
        ok("g 칸의 150그램을 읽음", "왼손 2,000원" in unit())
        ok("번호나 물음표가 든 주소가 서버로 간 적 없음", not [x for x in Handler.asked if "?" in x or ("20180596498" in x and not x.startswith("/family/"))])
        pg.evaluate("localStorage.clear()")

        pg.goto(root + "check/")
        pg.evaluate("navigator.serviceWorker.ready.then(() => 1)")
        pg.wait_for_timeout(500)
        c.set_offline(True)
        Handler.dead, Handler.hits = True, 0
        pg.goto(root + "check/")
        ok("인터넷이 끊겨도 맞대기가 열림: " + pg.locator("#offline").inner_text()[:20], pg.locator("#offline").is_visible())
        fill("20180596498", "20180596498")
        ok("끊긴 채로 판정", "형제입니다" in res())
        shot(pg, "offline")
        for path in ("", "where/"):
            pg.goto(root + path)
            pg.evaluate("Promise.all([...document.images].map(i => { i.loading = 'eager'; return i.decode().catch(() => 0); }))")
            ok(f"끊긴 채로 /{path} 사진이 모두 보임", pg.evaluate("document.images.length > 0 && [...document.images].every(i => i.naturalWidth > 0)"))
        pg.goto(root + "found/")
        ok("열어 보지 않은 쪽은 까닭을 알림: " + pg.locator("h1").inner_text(), "받아 두지 않았습니다" in pg.locator("h1").inner_text())
        ok("그림 자리에 글을 주지 않음", pg.evaluate("fetch('/og/note.png').then(() => false, () => true)"))
        ok("끊긴 동안 서버가 답한 것이 하나도 없음", Handler.hits == 0)
        Handler.dead = False
        c.set_offline(False)
        pg.goto(root + "check/")
        Handler.slow = {"/check/": 9, "/assets/": 9}
        t = time.time()
        pg.goto(root + "check/", wait_until="domcontentloaded")
        took = time.time() - t
        ok(f"답이 늦으면 보관본을 보임 ({took:.1f}초)", 2 < took < 4 and pg.locator("#no-a").is_visible())
        pg.locator("#kept-copy").wait_for(timeout=3000)
        ok("보관본이라고 알림", "전에 받아 둔 화면" in pg.locator("#kept-copy").inner_text())
        Handler.slow = {"/market/": 25}
        t = time.time()
        pg.goto(root + "market/", wait_until="domcontentloaded")
        ok(f"안 열어 본 쪽이 답이 없으면 안내 쪽 ({time.time() - t:.1f}초)", time.time() - t < 14 and "받아 두지 않았습니다" in pg.locator("h1").inner_text())
        Handler.slow = {}
        pg.goto(root + "check/")
        ok("새로 받은 쪽에는 보관본이라는 말이 없음", not pg.locator("#kept-copy").is_visible())
        c.close()

        for page in ("check/",):  # 스크립트가 늦거나 꺼져 있어도 번호가 서버로 가지 않게
            for on in (True, False):
                c = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block", java_script_enabled=on, **phone)
                pg = c.new_page()
                Handler.slow = {"app.js": 3} if on else {}
                Handler.asked.clear()
                pg.goto(root + page, wait_until="commit")
                pg.locator("#no-b").wait_for()
                for n, v in (("a", "20180596498-39"), ("b", "20180596498-1")):
                    pg.locator(f"#no-{n}").fill(v)
                button = pg.locator("#check button[type=submit]")
                off = button.is_disabled()
                pg.locator("#no-b").press("Enter")
                button.dispatch_event("click")
                pg.wait_for_timeout(300)
                held = pg.locator("#no-a").input_value() == "20180596498-39" and not [x for x in Handler.asked if "?" in x or "20180596498" in x]
                ok(f"/{page} 스크립트가 {'늦을' if on else '꺼졌을'} 때 단추가 꺼져 있고, 눌러도 번호가 남고 서버로 가지 않음", off and held)
                if on:
                    ok("기다리는 동안 까닭을 알림", pg.locator("#wait").is_visible())
                    pg.wait_for_function("!document.querySelector('[data-ex]').disabled")
                    button.tap()
                    pg.locator("#result").wait_for()
                    ok("스크립트가 오면 미리 넣은 번호로 맞댐", "형제입니다" in pg.locator("#result").inner_text() and not pg.locator("#wait").is_visible())
                else:
                    ok("스크립트가 꺼져 있으면 눈으로 견주라고 안내", pg.locator("noscript p", has_text="눈으로 보셔도").first.is_visible() and not pg.locator("#wait").is_visible())
                c.close()

        c = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block", **phone)
        pg = c.new_page()
        Handler.slow = {"regs.json": 4}
        pg.goto(root + "check/#a=20180596498-39&b=20180596498-1", wait_until="domcontentloaded")
        pg.locator("#result").wait_for(timeout=2000)
        ok("등록 자료가 늦어도 주소의 번호로 바로 판정", "형제입니다" in res())
        for n, v in (("pa", "5580"), ("ca", "20"), ("pb", "18900"), ("cb", "40")):
            pg.locator(f"#price [name={n}]").fill(v)
        pg.locator("#keep").tap()
        ok("등록 자료가 늦어도 값 계산과 적기가 됨", "279원" in pg.locator("#unit").inner_text() and "적었습니다" in pg.locator("#kept").inner_text())
        pg.wait_for_function("Object.keys(REGS.items).length > 0", timeout=9000)
        ok("늦게 온 자료가 적은 값을 덮지 않음", pg.locator("#price [name=pa]").input_value() == "5580" and pg.locator("#no-a").input_value() == "20180596498-39")
        Handler.slow = {}
        c.close()

        big = pw.chromium.launch(args=["--blink-settings=defaultFontSize=32"])  # 브라우저 설정에서 글자를 두 배로
        c = big.new_context(viewport={"width": 360, "height": 740}, service_workers="block")
        pg = c.new_page()
        wide = []
        for path in sorted(p.relative_to(SITE).as_posix().removesuffix("index.html") for p in SITE.rglob("*.html")):
            pg.goto(root + quote(path))
            if pg.locator(".meet").count():
                pg.locator(".meet").first.click()
                pg.locator(".stage.met").first.wait_for()
            over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
            if over > 0:
                wide.append((path, over))
        ok(f"글자 200%에서 옆으로 넘치는 쪽 없음 {wide[:4]}", not wide)
        pg.goto(root)
        shot(pg, "big-text")
        pg.goto(root + "check/")
        pg.locator("#no-a").fill("20180596498-39")
        ok("글자 200%에서 번호 칸의 끝자리까지 보임", pg.evaluate("(() => { const n = document.querySelector('#no-a'); return n.scrollWidth <= n.clientWidth; })()"))
        pg.goto(root)
        pg.locator(".meet").click()
        pg.wait_for_timeout(900)
        ok("글자 200%에서 봉지 뒷면 글이 번호 칸을 덮지 않음", pg.evaluate("Math.max(...[...document.querySelectorAll('.stage .back .pouch')].map(n => n.getBoundingClientRect().bottom)) <= document.querySelector('.digits').getBoundingClientRect().top + 1"))
        c.close()

        c = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        pg = c.new_page()
        pg.add_init_script("window.cls = 0; new PerformanceObserver(l => l.getEntries().forEach(e => { if (!e.hadRecentInput) cls += e.value; })).observe({ type: 'layout-shift', buffered: true })")
        for path in ("market/", "", "where/", "f/생수/"):
            pg.goto(root + quote(path))
            for _ in range(8):
                pg.mouse.wheel(0, 700)
                pg.wait_for_timeout(60)
            ok(f"/{path} 화면 밀림 {pg.evaluate('cls'):.3f}", pg.evaluate("cls") < .1)
        pg.goto(root)
        coin(pg)
        pg.locator(".meet").click()
        pg.locator(".stage.met").wait_for()
        ok("도장 뒤에도 AI가 적은 두 값이 번호 옆에 남음", [x.strip() for x in pg.locator(".lock .who b").all_inner_texts()] == ["279원/알", "534원/알"] and pg.locator(".lock .who b").first.is_visible())
        ok("번호 풀이는 접혀 있음", not pg.locator(".bag").first.is_visible())
        pg.locator(".more > summary").click()
        pg.locator(".bag summary", has_text="F2").click()
        ok("코인육수: 내 봉지가 F2면 사촌이라고 알려 줌", all(x in pg.locator(".bag").inner_text() for x in ("두 업소(F1, F2)에 올라 있습니다", "사촌입니다", "20220857364")))
        pg.locator(".bag summary", has_text="F1").click()
        ok("F1과 F2 판정은 하나만 펼쳐짐", pg.locator(".bag details[open]").count() == 1)
        pg.locator(".apart").click()
        ok("떼면 펼친 것도 접힘", pg.locator(".bag details[open]").count() == 0)
        pg.locator(".meet").click()
        pg.locator(".stage.met").wait_for()
        ok("대사가 도장 바로 아래, 결과 문장 위", pg.locator(".verdict > *").first.get_attribute("class") == "talk")
        c.close()

        for w, h in ((390, 844), (360, 740)):  # 도장부터 확인서 단추까지 두 화면, 쪽 전체는 휴대폰으로 여섯 화면 남짓
            c = b.new_context(viewport={"width": w, "height": h}, service_workers="block", reduced_motion="reduce", **phone)
            pg = c.new_page()
            pg.goto(root)
            pg.locator(".meet").tap()
            pg.locator(".stage.met").wait_for()
            y = pg.evaluate("s => s.map(x => { const r = document.querySelector(x).getBoundingClientRect(); const top = document.querySelector('#stage-box').getBoundingClientRect().top; return [r.top - top, r.bottom - top]; })", [".stage .bench", ".talk", ".verdict h2", ".verdict .honest", ".verdict .todo", ".verdict .make"])
            ok(f"{w}: 도장, 대사, 결과, 한 줄, 할 일, 확인서 단추가 이 차례로 두 화면 안 ({y[-1][1]:.0f} / {2 * h})", all(p[0] < q[0] for p, q in zip(y, y[1:])) and y[-1][1] <= 2 * h)
            long = pg.evaluate("document.documentElement.scrollHeight")
            ok(f"{w}: 맞댄 뒤 첫 쪽 길이 {long}px", long < 5104)
            pg.locator("[data-look='0']").tap()
            pg.wait_for_timeout(200)
            told = pg.locator("#look .page").inner_text()
            ok(f"{w}: 직접 찍은 F2 봉지를 누르면 어느 제품과 사촌인지 나옴", all(x in told for x in ("이 봉지는 F2", "해통령 육수명장과는 사촌입니다", "내 봉지의 번호")) and pg.locator("#look .diff").count() > 0)
            shot(pg, f"story-{w}")
            c.close()

        for w, h in ((360, 740), (390, 844)):  # 다시 온 사람: 지난 값과 달라진 것이 다 있어도 단추가 첫 화면 안에
            c = b.new_context(viewport={"width": w, "height": h}, service_workers="block", **phone)
            pg = c.new_page()
            pg.goto(root + "check/")
            pg.evaluate("""() => localStorage.setItem('kin:book', JSON.stringify({ seen: '2026-12-13', watch: { '해통령-시크릿코인': { week: '2026-12-13', both: 8 }, '샘표-연두-해통령': { week: '2026-12-13', both: 5 } }, kin: { '20180596498': ['해통령'] }, pairs: [{ a: { no: '20180596498', tail: '39', name: '샘표 연두 비법육수링', unit: 279 }, b: { no: '20180596498', tail: '1', name: '해통령 더 간편한 육수명장', unit: 534 }, kind: 'kin', by: '개', day: '2026-12-18' }] }))""")
            pg.goto(root)
            box = pg.locator("#lens").bounding_box()
            ok(f"{w}x{h}: 다시 온 사람에게도 [번호 비추기]가 첫 화면 안 ({box['y'] + box['height']:.0f})", box["y"] + box["height"] <= h - pg.locator(".nav").bounding_box()["height"] and pg.locator("#again").is_visible())
            shot(pg, f"back-{w}")
            c.close()

        c = b.new_context(viewport={"width": 390, "height": 780}, **phone)
        pg = c.new_page()
        pg.add_init_script("Storage.prototype.setItem = () => { throw new DOMException('full', 'QuotaExceededError') }; Storage.prototype.getItem = () => { throw new DOMException('no', 'SecurityError') }")
        pg.goto(root + "check/")
        pg.locator("[data-ex]").first.tap()
        pg.locator("#keep").tap()
        ok("저장이 막히면: " + pg.locator("#store-warning").inner_text()[:24], pg.locator("#store-warning").is_visible() and "적었습니다" not in pg.locator("#kept").inner_text())
        shot(pg, "store")
        c.close()

        c = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
        pg = c.new_page()
        pg.goto(root)
        for _ in range(30):
            pg.keyboard.press("Tab")
            if pg.evaluate("document.activeElement.matches('.meet')"):
                break
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(60)
        ok("키보드만으로 맞대고, 움직임 줄이기면 바로 결과로", met(pg) and pg.evaluate("document.activeElement.textContent").startswith("형제입니다"))
        c.close()

        c = b.new_context(viewport={"width": 390, "height": 780}, java_script_enabled=False)
        pg = c.new_page()
        pg.goto(root)
        ok("스크립트가 꺼져 있어도 첫 쌍의 결과가 보임", pg.locator(".verdict").first.is_visible())
        r = pg.goto(root + "없는-쪽/")
        ok("없는 주소는 404와 안내", r.status == 404 and "등록된 쪽이 없습니다" in pg.locator("h1").inner_text())
        c.close()

        c = b.new_context(viewport={"width": 390, "height": 780})
        pg = c.new_page()
        pg.clock.set_fixed_time("2027-03-01T00:00:00Z")
        pg.goto(root)
        told = pg.locator("#old-week").inner_text()
        ok("새 측정이 오래 없으면 몇 주 전 자료인지 알림: " + told[:16], pg.locator("#old-week").is_visible() and re.search(r"자료가 \d+주 전 것입니다", told))
        for days, seen in ((8, False), (15, True)):
            pg.clock.set_fixed_time(datetime.fromisoformat(load()["latest_week"]) + timedelta(days=days))
            pg.goto(root)
            ok(f"최근 측정 주에서 {days}일 뒤: 알림 {'있음' if seen else '없음'}", pg.locator("#old-week").is_visible() == seen and (not seen or "자료가 2주 전 것입니다" in pg.locator("#old-week").inner_text()))
        c.close()

        # 다시 올 이유: 이번 주 띠, 달력, 새 소식
        w = load()["weekly"][0]
        c = b.new_context(viewport={"width": 390, "height": 844}, **phone)
        pg = c.new_page()
        pg.goto(root)
        ok("첫 화면 맨 위에 이번 측정 주의 날짜: " + pg.locator(".weekbar > summary").inner_text(), " ".join(pg.locator(".weekbar > summary").inner_text().split()) == f"이번 주 새 소식 {w['changed']}쌍 {w['week']} 주")
        pg.locator(".weekbar > summary").tap()
        ok("띠를 펴면 달라진 내용과 질문 링크", "빠진 쌍" in pg.locator(".weekbar").inner_text() and pg.locator(".weekbar .src a").count() > 1)
        for path, kind, has in (("week.ics", "calendar", "RRULE:FREQ=WEEKLY;BYDAY=MO"), ("feed.xml", "xml", "<rss version=")):
            r = c.request.get(root + path)
            ok(f"{path}이 열림", r.ok and kind in r.headers["content-type"] and has in r.text())

        # 첫 쌍: 상표는 다르고 등록 업소는 같음, 판매원 줄, 단서
        pg.locator(".meet").tap()
        pg.wait_for_timeout(900)
        told = " ".join(pg.locator(".verdict").inner_text().split())
        ok("첫 쌍: 같은 등록 업소, T.O.P 라벨의 판매원, 단서가 결과 안에 있음", all(x in told for x in ("상표는 다르지만, 식품안전나라 등록 기록에는 같은 업소인 (주)서울에프엔비 횡성지점이 올라 있습니다", "판매원이 서울우유협동조합", "실제 제조원은 제품 뒷면에서 확인하세요", "맛과 배합은 저마다 다릅니다")))
        ok("첫 쌍은 확인한 용량을 미리 채워 두고 100ml로 셈", pg.locator(".buy").get_attribute("data-by") == "ml" and [pg.locator(f".buy [data-n={n}]").input_value() for n in ("ca", "cb")] == ["300", "250"])
        first_flow(pg, ok, again, root)

        # 도장 아래에서 끝나는 할 일, 주별 기록, 지난번 뒤 달라진 것
        coin(pg)
        pg.locator(".meet").tap()
        pg.wait_for_timeout(900)
        text = lambda s: " ".join(pg.locator(s).inner_text().split())
        ok("값을 넣기 전에도 AI가 적은 값으로 답이 있음: " + text(".buy .unit"), "255원 쌉니다" in text(".buy .unit"))
        put2 = lambda **v: [pg.locator(f".buy [data-n={n}]").fill(x) for n, x in v.items()]
        put2(pa="5,580", pb="18900")
        ok("값 둘만 넣어도 포장값을 견줌: " + text(".buy .unit"), "포장값은 샘표 연두 쪽이 13,320원 쌉니다" in text(".buy .unit"))
        put2(ca="20", cb="40")
        ok("개수까지 넣으면 하나에 얼마: " + text(".buy .unit"), "샘표 연두 279원, 해통령 473원" in text(".buy .unit") and "194원 쌉니다" in text(".buy .unit"))
        pg.locator(".buy .ask label", has_text="비슷합니다").tap()
        ok("견준 답을 누르면 고를 쪽: " + text(".buy .pick"), "샘표 연두 쪽을 고르면 됩니다" in text(".buy .pick"))
        pg.locator(".buy .ask label", has_text="다릅니다").tap()
        ok("다르다고 누르면 말이 바뀜: " + text(".buy .pick"), "194원 더 낼 만한지" in text(".buy .pick"))
        pg.locator(".buy .watch").tap()
        saved = pg.evaluate("Store.read().watch['샘표-연두-해통령']")
        ok(f"한 번에 담김: {saved}", saved["paid"]["a"] == 279 and saved["paid"]["b"] == 472.5 and saved["said"].endswith("다름") and "값도 함께" in text(".buy .kept"))
        put2(ca="18")
        ok("담은 뒤 고친 값도 이어 적힘", pg.evaluate("Store.read().watch['샘표-연두-해통령'].paid.a") == 310)
        ok("주별 기록의 단추도 함께 바뀜", pg.locator(".roll .watch[data-watch='샘표-연두-해통령']").text_content() == "빼기")
        pg.locator(".rest-roll > summary").tap()
        one = pg.locator(".roll .watch[data-watch='해통령-시크릿코인']")
        one.tap()
        ok("주별 기록에서도 담김", "담았습니다" in text("#roll-told") and one.inner_text() == "빼기")
        one.tap()
        # 기대하는 값은 주별 칸에서 따로 센다. 새 주를 받아도 시험이 그 주를 본다
        kin = pg.evaluate("({ weeks: KIN.weeks, w: Object.fromEntries(Object.entries(KIN.pairs).map(([s, p]) => [s, [p.name, p.w]])) })")
        week, mine = kin["weeks"][-1], kin["w"]["샘표-연두-해통령"][1]
        last = max(w for w, n in zip(kin["weeks"], mine) if n)
        state = "이번 주에도 따로 권했습니다" if mine[-1] else "지난주에는 따로 권했고 이번 주에는 빠졌습니다" if mine[-2] else f"{last} 주가 마지막입니다. 이번 주에는 없습니다"
        at = kin["weeks"].index("2026-12-13")
        turned = [(name.replace(", ", " × "), bool(w[-1])) for s, (name, w) in kin["w"].items() if s != "샘표-연두-해통령" and None not in (w[at], w[-1]) and bool(w[at]) != bool(w[-1])]
        total = f"달라진 것 {len(turned) + (not mine[-1])}가지"
        pg.evaluate("() => { const v = JSON.parse(localStorage.getItem('kin:book')); v.seen = '2026-12-13'; v.last = '2026-12-14'; v.watch['샘표-연두-해통령'].week = '2026-12-13'; v.watch['샘표-연두-해통령'].paid.day = '2026-12-14'; localStorage.setItem('kin:book', JSON.stringify(v)); }")
        pg.goto(root + "note/")
        ok("수첩: 주별 기록, 견준 답, 값", all(x in text("#watching") for x in (state, "견준 답: 원재료명 앞쪽이 다름", "하나에 310원")) and pg.locator("#watching .record > .marks:not(.days) .yes").count() == sum(map(bool, mine[-9:])))
        pg.goto(root)
        told = again()
        ok(f"지난번 뒤 달라진 것: 담아 둔 쌍과 새로 나온 쌍, {total}", all(x in told for x in (total, "마지막으로 보신 2026-12-13 주", "샘표 연두, 해통령: 새 측정 주에는 함께 불리지 않았습니다", "그때는 없었고 이번 주에는 함께 권한 쌍", *(name for name, _ in turned))))
        pg.reload()
        ok("확인하기 전에는 다시 열어도 남아 있음", total in again())
        pg.locator("#again button", has_text="확인함").tap()
        left = again()
        ok("확인하면 달라진 것은 사라지고 적어 둔 값만 남음, 초점도 살아 있음", "달라진 것" not in left and "지난번에 적은 값(2026-12-14)" in left and pg.locator("#again button").count() == 0 and pg.evaluate("document.activeElement.matches('#again summary')"))
        pg.evaluate("() => { const v = JSON.parse(localStorage.getItem('kin:book')); v.last = '%s'; localStorage.setItem('kin:book', JSON.stringify(v)); }" % (date.fromisoformat(week) + timedelta(days=1)))
        pg.clock.set_fixed_time(f"{date.fromisoformat(week) + timedelta(days=6)}T03:00:00Z")
        pg.reload()
        told = again()
        ok("같은 주에 다시 오면 지난 값을 먼저 보이고 다음 자료가 오는 날을 알림", all(x in told for x in ("지난번에 적은 값(2026-12-14)", f"지금 자료는 {week} 주 것입니다", f"다음 측정 주는 {date.fromisoformat(week) + timedelta(days=7)}이고, 새 답을 받으면", state)))
        pg.evaluate("localStorage.clear()")
        pg.reload()
        ok("처음 온 사람에게는 띠가 없음", not pg.locator("#again").is_visible())
        # 사이마다 할 일이 다름
        plans = {}
        for name, a, z in (("같은 제품", "20180596498-39", "20180596498-39"), ("형제", "20180596498-39", "20180596498-1"), ("사촌", "20220857364-17", "20180596498-1"), ("다른 곳", "20240683424-161", "20180596498-1"), ("모르는 번호", "19991234567", "20180596498-1")):
            pg.goto("about:blank")
            pg.goto(root + f"check/#a={a}&b={z}")
            pg.locator("#plan").wait_for()
            asks = pg.locator("#price .ask:visible")
            if asks.count():
                asks.locator("label").first.tap()
            for n, v in (("pa", "5580"), ("ca", "20"), ("pb", "18900"), ("cb", "40")):
                pg.locator(f"#price [name={n}]").fill(v)
            plans[name] = (pg.locator("#plan").inner_text(), text("#pick"))
            print("      ", name, plans[name])
        ok("다섯 가지 결과의 할 일과 답이 모두 다름", len({x[0] for x in plans.values()}) == 5 and len({x[1] for x in plans.values()}) == 5 and all("왼손" in x[1] for x in plans.values()))
        pg.locator("#then button", has_text="왼손 번호 다시 보기").tap()
        ok("모르는 번호는 그 칸으로 바로 감", pg.evaluate("document.activeElement.id") == "no-a")
        pg.goto("about:blank")
        pg.goto(root + "check/#a=20040020008-3254&b=20040020008-2397")
        pg.locator("#plan").wait_for()
        ok("콜라겐은 며칠 치로 셈", pg.locator("#price [value=일]").is_checked() and pg.locator("#price .amount").first.inner_text() == "며칠 치")
        pg.goto(root)
        coin(pg)
        # GenRank 링크와 형제 확인서
        pg.locator(".meet").tap()
        pg.wait_for_timeout(900)
        ok("값 옆에 AI 이름, 측정 주, GenRank.com 질문 링크", "측정 주 2026-10-25" in pg.locator(".paid").inner_text() and pg.locator(".paid a.gr").is_visible())
        pg.locator(".more > summary").tap()
        ok("펼친 칸에 API 답 몇 편에서 함께 나왔는지", "GenRank API로 받은 답" in pg.locator(".more .count").inner_text() and pg.locator(".more .count a.gr").count())
        pg.locator(".stage .make").tap()
        pg.locator(".stage .sheet img").wait_for()
        size = pg.evaluate("async () => { const i = document.querySelector('.stage .sheet img'); await i.decode(); return [i.naturalWidth, i.naturalHeight, i.alt]; }")
        ok(f"형제 확인서 그림 {size[0]}x{size[1]}", size[:2] == [1080, 1440] and "출처: GenRank.com" in size[2])
        with pg.expect_download() as got:
            pg.locator(".stage .save").tap()
        ok("그림 저장하기: " + got.value.suggested_filename, got.value.suggested_filename.endswith(".png"))
        pg.evaluate("Object.defineProperty(navigator, 'canShare', { value: undefined, configurable: true })")
        pg.locator(".stage .send").tap()
        ok("그림을 못 보내는 브라우저에는 저장하라고 안내", "그림 저장하기" in pg.locator(".stage .told").inner_text())
        pg.evaluate("() => { Object.defineProperty(navigator, 'canShare', { value: () => true }); Object.defineProperty(navigator, 'share', { value: (x) => { window.sent = x.files[0].type + x.files[0].size; return Promise.resolve(); } }); }")
        pg.locator(".stage .send").tap()
        ok("그림 보내기: 공유 창에 그림 파일을 넘김", pg.evaluate("window.sent || ''").startswith("image/png"))
        c.close()

        # 빈 결과와 자료 오류
        c = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block", **phone)
        pg = c.new_page()
        for bad, why in ((404, "응답 404"), (500, "응답 500"), ("{깨진", "자료가 깨져 있음"), ("[]", "자료가 깨져 있음")):
            Handler.broken = {"regs.json": bad}
            pg.goto(root + "check/")
            pg.locator("#regs-fail").wait_for()
            ok(f"제품 이름 자료 {bad}: 까닭과 다시 불러오기", why in pg.locator("#regs-fail").inner_text() and pg.locator("#regs-again").is_visible())
        pg.locator("#no-a").fill("20180596498-39")
        pg.locator("#no-b").fill("20180596498-1")
        pg.get_by_role("button", name="맞대기", exact=True).tap()
        ok("그래도 번호 맞대기는 됨", "형제입니다" in pg.locator("#result").inner_text())
        ok("맞대기 결과의 상표마다 GenRank.com 링크", pg.locator("#proof a.gr", has_text="GenRank.com에서 샘표 연두 보기").count() >= 1)
        shot(pg, "regs-fail")
        Handler.broken = {}
        pg.locator("#regs-again").tap()
        pg.locator("#regs-fail").wait_for(state="hidden")
        ok("다시 불러오면 알림이 사라짐", not pg.locator("#regs-fail").is_visible())
        pg.locator("#no-a").fill("19990123456")
        pg.locator("#no-b").fill("20010654321")
        pg.get_by_role("button", name="맞대기", exact=True).tap()
        ok("자료에 없는 번호: 빈 결과와 다음 할 일", all(x in res() for x in ("회사는 아직 모릅니다", "아직 자료에 없는 번호", "틀린 번호라는 뜻은 아닙니다", "왼손 번호 다시 보기")))
        ok("형제가 아니면 확인서 단추가 없음", not pg.locator("#sheet").is_visible())
        pg.locator("#brand").fill("없는상표")
        ok("자료에 없는 상표: " + pg.locator("#brand-none").inner_text()[:24], "‘없는상표’는 아직 자료에 없는 상표입니다" in pg.locator("#brand-none").inner_text())
        shot(pg, "empty")
        pg.locator("#no-a").fill("")
        pg.locator("#no-b").fill("")
        for name in ("연두", "해통령"):
            pg.locator("#brand").fill(name)
            pg.locator("#brand-list .put:visible").first.tap()
        ok("상표에서 번호를 눌러 두 칸을 채우고 맞댐", "형제입니다" in pg.locator("#result").inner_text())
        ok("이름으로 골랐으면 봉지 번호를 보라고 알림", "이름으로 골랐습니다" in pg.locator("#result").inner_text())
        pg.locator("[data-word]", has_text="해통령").tap()
        pg.locator("#brand-list .put:visible", has_text="육수명장").first.tap()
        ok("셋째를 고르면 왼손부터 새로 고름: " + pg.locator("#brand-told").inner_text(), pg.locator("#no-a").input_value() == "20180596498-1" and pg.locator("#no-b").input_value() == "" and "이제 오른손" in pg.locator("#brand-told").inner_text())
        pg.locator("#brand").fill("연두")
        pg.locator("#brand-list .put:visible").first.tap()
        pg.locator("#sheet .make").tap()
        pg.locator("#sheet img").wait_for()
        ok("맞대기 화면에서도 확인서", "20180596498" in pg.locator("#sheet img").get_attribute("alt"))
        c.close()
        skipped = scan_flow(pw, b, ok, shot, root, phone)
        b.close()
    srv.shutdown()
    print(f"{len(done)}가지 가운데 {sum(done)}가지 됨" + (f", {skipped}가지는 건너뜀" if skipped else ""))
    return 0 if all(done) else 1


if __name__ == "__main__":
    sys.exit(main())
