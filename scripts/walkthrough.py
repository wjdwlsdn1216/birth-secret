"""실제로 써 보는 시험. 손가락 끌기와 두드리기, 키보드, 잘못된 입력, 저장 막힘, 인터넷 끊김, 스크립트 꺼짐까지 일으켜 화면의 글을 확인한다.

python scripts/walkthrough.py [화면을 찍어 둘 폴더]   (Playwright 필요, 개발할 때만)
"""
import re
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_site import registered  # noqa: E402
from serve import SITE, Handler, serve  # noqa: E402
from site_core import load  # noqa: E402

BRANDS = {m["brand"]: m["name"] for m in load()["members"].values()}
NAMED = [[no, tail, BRANDS.get(own, "")] for (no, tail), own in registered().items()]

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
            if pg.locator("#again summary").is_visible() and not pg.locator("#again details[open]").count():
                pg.locator("#again summary").tap()
            return pg.locator("#again").inner_text()

        met = lambda pg: pg.locator(".stage.met").count() == 1
        for w, h in ((360, 740), (375, 667), (390, 844), (412, 915)):
            c = b.new_context(viewport={"width": w, "height": h}, **phone)
            pg = c.new_page()
            pg.goto(root)
            btn = pg.locator(".meet").bounding_box()
            floor = h - pg.locator(".nav").bounding_box()["height"]  # 아래쪽 메뉴에 가리지 않는 곳까지
            ok(f"{w}x{h}: 단추가 첫 화면 안, 아래쪽 메뉴 위에 보임 ({btn['y'] + btn['height']:.0f} / {floor:.0f})", btn["y"] + btn["height"] <= floor)
            hook = pg.locator(".stage .tags").first
            ok(f"{w}: AI가 적은 두 값이 단추 위에 보임", hook.bounding_box()["y"] < btn["y"] and all(x in "".join(hook.inner_text().split()) for x in ("279원/알", "534원/알")))
            ok(f"{w}: 맞대기 전에는 빈 번호 칸이 보이지 않음", not pg.locator(".digits").first.is_visible())
            cell = pg.locator(".digits .ra li").first
            shot(pg, f"first-{w}")
            swipe(pg, pg.locator(".pack.a .turn").bounding_box(), 24)
            pg.wait_for_timeout(700)
            ok(f"{w}: 조금만 끌면 제자리로 돌아감", not met(pg))
            swipe(pg, pg.locator(".pack.a .turn").bounding_box(), 150)
            pg.wait_for_timeout(700)
            ok(f"{w}: 손가락으로 끌면 맞물림", met(pg) and pg.locator(".verdict").is_visible())
            pg.wait_for_timeout(900)  # 결과가 보이게 부드럽게 내려간다. 멈춘 뒤에 다음 손짓
            ok(f"{w}: 번호 11칸이 한 줄, 한 칸 {cell.bounding_box()['width']:.0f}px, 글자 {cell.evaluate('n => parseFloat(getComputedStyle(n).fontSize)'):.0f}px", cell.bounding_box()["width"] >= 26 and pg.evaluate("new Set([...document.querySelectorAll('.digits .ra li')].map(n => n.getBoundingClientRect().top)).size") == 1)
            box = pg.locator(".digits").bounding_box()
            ok(f"{w}: 맞물린 번호 두 줄이 가려지지 않고 화면 안에 다 보임", box["y"] >= 0 and box["y"] + box["height"] <= floor)
            head = pg.locator(".verdict h2").bounding_box()
            todo = pg.locator(".verdict .todo li").first.bounding_box()
            ok(f"{w}: 도장 뒤 결과 문장과 첫 할 일이 같은 화면에 보임", head["y"] > 0 and todo["y"] + todo["height"] <= floor)
            shot(pg, f"met-{w}")
            y = pg.evaluate("scrollY")
            swipe(pg, pg.locator(".pack.b .turn").bounding_box(), 0, -90)
            pg.wait_for_timeout(500)
            ok(f"{w}: 맞물린 뒤에도 포장 위에서 쪽이 넘어감", pg.evaluate("scrollY") > y)
            pg.locator(".apart").tap()
            pg.wait_for_timeout(700)
            ok(f"{w}: 다시 떼어 놓기", not met(pg))
            pg.evaluate("scrollTo(0, 0)")
            swipe(pg, pg.locator(".pack.b .turn").bounding_box(), 0, -120)
            pg.wait_for_timeout(400)
            ok(f"{w}: 포장 위에서 위로 밀면 쪽이 내려감", pg.evaluate("scrollY") > 20 and not met(pg))
            pg.evaluate("scrollTo(0, 0)")
            pg.wait_for_timeout(100)
            pg.locator(".pack.b .turn").tap()
            pg.wait_for_timeout(700)
            ok(f"{w}: 포장을 두드려도 맞물림", met(pg))
            c.close()

        c = b.new_context(viewport={"width": 390, "height": 844}, **phone)
        c.grant_permissions(["clipboard-read", "clipboard-write"], origin=root.rstrip("/"))
        pg = c.new_page()
        pg.goto(root)
        for name in ("콜라겐", "선크림", "유산균", "코인육수"):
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
        res = lambda: pg.locator("#result").inner_text()
        fill("20180596498", "")
        ok("하나만 넣어도 그 번호의 제품을 보여 줌", "샘표 연두" in res() and "번호를 넣어" in err("b"))
        fill("19991234567", "20180596498")
        ok("자료에 없는 번호", "아직 자료에 없는 번호" in res() and pg.locator("#result a[href*=foodsafetykorea]").count() == 1)
        shot(pg, "unknown")
        fill("20180596498-48", "2018 0596 4981")
        ok("형제 판정", "형제입니다" in res() and "같은 제품은 아닙니다" in res())
        order = [res().find(x) for x in ("형제입니다", "534원/알", "GenRank.com에서 이 질문 보기", "이제 이렇게 고르세요", "여기에 올라 있는")]
        ok("결과 바로 아래 할 일, 이어서 그 번호의 AI 문장과 원문 링크", -1 not in order and order[0] < order[3] < order[1] < order[4] and pg.locator('#result .say a[href*="genrank.com/ko-kr/q/"]').count() == 2)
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
        wrong = pg.evaluate("""(regs) => regs.filter(([no, tail, own]) => saysFor(parse(no + "-" + tail)).some((s) => own !== s.name)).map((x) => x.join("-"))""", NAMED)
        ok(f"등록된 번호 {len(NAMED)}개에 붙는 AI 문장이 모두 그 상표의 것 {wrong[:3]}", len(NAMED) > 500 and not wrong)
        fill("20180596498-9", "20220857364-1")
        ok("육수명장 사골에 연두 소개가 붙지 않음", "이 제품을 소개한 AI 문장은 아직" in res() and "시크릿코인이 더 간단해요" in res() and "연두링" not in res() and "사골육수" in res())
        fill("20180596498", "20180596498-1")
        near = pg.locator("#result .near")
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
        ok("g으로 견줌: " + pg.locator("#unit").inner_text(), pg.locator("#unit").inner_text().startswith("1g에 왼손 39.9원"))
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
        ok("새 측정 주가 들어오면 알림", "새 측정 주가 들어왔습니다" in again())
        pg.evaluate("""() => { const v = JSON.parse(localStorage.getItem('kin:book')); v.watch = { '해통령-시크릿코인': { week: '2026-12-13', both: 8 }, '샘표-연두-해통령': { week: '2026-12-13', both: 5 } }; v.kin = { '20180596498': ['해통령'] }; localStorage.setItem('kin:book', JSON.stringify(v)); }""")
        pg.reload()
        told = again()
        ok("담아 둔 쌍이 달라지면 맨 위에서 알림", all(x in told for x in ("달라진 것 3가지", "8편에서 9편", "함께 불리지 않았습니다", "새로 찾은 이름")))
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
        ok("빈 수첩: 안내가 나오고, 보기 표에는 지어낸 보기라고 적음", pg.locator(".empty").is_visible() and "아직 적은 쌍이 없습니다" in pg.locator(".empty").inner_text() and "지어낸 보기" in pg.locator("#demo").inner_text())
        pg.evaluate("localStorage.setItem('kin:book', '{깨진')")
        pg.reload()
        ok("깨진 저장 값이 있어도 열림", pg.locator(".empty").is_visible() and "아직 적은 쌍이 없습니다" in pg.locator(".empty").inner_text())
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
        ok("수첩에 번호가 보임", "번호 20180596498-39, 20180596498-1" in pg.locator("#book").inner_text())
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
        ok("g 칸의 150그램을 읽음", "왼손 20원" in unit())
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
        pg.locator(".meet").click()
        pg.locator(".stage.met").wait_for()
        ok("도장 뒤에도 AI가 적은 두 값이 번호 옆에 남음", [x.strip() for x in pg.locator(".lock .who b").all_inner_texts()] == ["279원/알", "534원/알"] and pg.locator(".lock .who b").first.is_visible())
        ok("번호 풀이는 접혀 있음", not pg.locator(".bag").first.is_visible())
        pg.locator(".more > summary").click()
        pg.locator(".bag summary", has_text="F2").click()
        ok("첫 장면: 내 봉지가 F2면 사촌이라고 알려 줌", all(x in pg.locator(".bag").inner_text() for x in ("두 업소(F1, F2)에 올라 있습니다", "사촌입니다", "20220857364")))
        pg.locator(".bag summary", has_text="F1").click()
        ok("F1과 F2 판정은 하나만 펼쳐짐", pg.locator(".bag details[open]").count() == 1)
        pg.locator(".apart").click()
        ok("떼면 펼친 것도 접힘", pg.locator(".bag details[open]").count() == 0)
        pg.locator(".meet").click()
        pg.locator(".stage.met").wait_for()
        ok("대사가 도장 바로 아래, 결과 문장 위", pg.locator(".verdict > *").first.get_attribute("class") == "talk")
        c.close()

        for w, h in ((390, 844), (360, 740)):  # 도장부터 확인서 단추까지 두 화면, 쪽 전체는 여섯 화면 안
            c = b.new_context(viewport={"width": w, "height": h}, service_workers="block", reduced_motion="reduce", **phone)
            pg = c.new_page()
            pg.goto(root)
            pg.locator(".meet").tap()
            pg.locator(".stage.met").wait_for()
            y = pg.evaluate("s => s.map(x => { const r = document.querySelector(x).getBoundingClientRect(); return [r.top + scrollY, r.bottom + scrollY]; })", [".stage .bench", ".talk", ".verdict h2", ".verdict .honest", ".verdict .todo", ".verdict .make"])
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
            box = pg.locator(".meet").bounding_box()
            ok(f"{w}x{h}: 다시 온 사람에게도 단추가 첫 화면 안 ({box['y'] + box['height']:.0f})", box["y"] + box["height"] <= h - pg.locator(".nav").bounding_box()["height"] and pg.locator("#again").is_visible())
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
        ok("첫 화면 맨 위에 이번 측정 주의 날짜: " + pg.locator(".weekbar > summary").inner_text(), " ".join(pg.locator(".weekbar > summary").inner_text().split()) == f"이번 주 새 소식 {w['week']} 주")
        pg.locator(".weekbar > summary").tap()
        ok("띠를 펴면 달라진 내용과 질문 링크", "빠진 쌍" in pg.locator(".weekbar").inner_text() and pg.locator(".weekbar .src a").count() > 1)
        for path, kind, has in (("week.ics", "calendar", "RRULE:FREQ=WEEKLY;BYDAY=MO"), ("feed.xml", "xml", "<rss version=")):
            r = c.request.get(root + path)
            ok(f"{path}이 열림", r.ok and kind in r.headers["content-type"] and has in r.text())

        # GenRank 링크와 형제 확인서
        pg.locator(".meet").tap()
        pg.wait_for_timeout(900)
        ok("값 옆에 AI 이름, 측정 주, GenRank.com 질문 링크", "측정 주 2026-10-25" in pg.locator(".paid").inner_text() and pg.locator(".paid a.gr").is_visible())
        pg.locator(".more > summary").tap()
        ok("펼친 칸에 API 답 몇 편에서 함께 나왔는지", "GenRank API로 받은 답" in pg.locator(".more .count").inner_text() and pg.locator(".more .count a.gr").count())
        pg.locator(".stage .make").tap()
        pg.locator(".stage .sheet img").wait_for()
        size = pg.evaluate("async () => { const i = document.querySelector('.stage .sheet img'); await i.decode(); return [i.naturalWidth, i.naturalHeight, i.alt]; }")
        ok(f"형제 확인서 그림 {size[0]}x{size[1]}", size[:2] == [1080, 1350] and "출처: GenRank.com" in size[2])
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
        ok("맞대기 결과의 상표마다 GenRank.com 링크", pg.locator("#result a.gr", has_text="GenRank.com에서 샘표 연두 보기").count() >= 1)
        shot(pg, "regs-fail")
        Handler.broken = {}
        pg.locator("#regs-again").tap()
        pg.locator("#regs-fail").wait_for(state="hidden")
        ok("다시 불러오면 알림이 사라짐", not pg.locator("#regs-fail").is_visible())
        pg.locator("#no-a").fill("19990123456")
        pg.locator("#no-b").fill("20010654321")
        pg.get_by_role("button", name="맞대기", exact=True).tap()
        ok("자료에 없는 번호: 빈 결과와 다음 할 일", "아직 자료에 없는 번호" in pg.locator("#result").inner_text() and "틀린 번호라는 뜻은 아닙니다" in pg.locator("#result").inner_text())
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
        b.close()
    srv.shutdown()
    print(f"{len(done)}가지 가운데 {sum(done)}가지 됨")
    return 0 if all(done) else 1


if __name__ == "__main__":
    sys.exit(main())
