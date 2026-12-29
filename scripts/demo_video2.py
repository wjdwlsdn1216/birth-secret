"""2판(번호 비추기) 시연 영상을 만든다. 실제 휴대폰 화면 녹화의 짧은 구간과, 저장소의 지금 코드로 만든 사이트를 눌러 가며 한 장씩 찍은 화면을 잇는다.

쓰는 법: python scripts/demo_video2.py --clip 녹화.mp4                 # video/출생의비밀_시연_2판.mp4 (1920×1080, 초당 30장)
         python scripts/demo_video2.py --clip 녹화.mp4 --fps 10 --out 폴더   # 빨리 훑어보기
         python scripts/demo_video2.py --voice                         # 목소리만 만들어 길이를 본다
다시 녹화했으면 구간을 함께 준다(시작-끝 초, @는 빠르기. @0.5면 두 배 느리게):
         python scripts/demo_video2.py --clip 새녹화.mp4 --hook 12.0-14.0 --aim 3.2-4.5@0.5 --glare-clip 옛녹화.mp4

녹화에서 쓰는 구간은 셋뿐이다. 나머지는 영상에 들어가지 않는다. 집 안이 비치지 않고 번호 줄이 틀에 들어온 때만 고른다.
  --hook   첫 장면. 오로나민C의 번호 줄에 틀이 맞은 때(약 1.5초)
  --aim    쓰는 법. 아무 제품이나 번호 줄에 틀이 맞은 때(내보낼 길이 약 2.5초)
  --glare  끝자리에 빛이 번진 때. 이 구간의 한 장을 앱에 넣어 실제로 읽히고, 그 결과를 이어서 보인다
쓴 구간의 모든 장은 --frames 폴더에 clip_*.png로 남긴다. 올리기 전에 눈으로 확인한다.

찍는 방법, 필요한 것, 목소리는 1판 영상(demo_video.py)과 같고 그 도구를 그대로 불러 쓴다.
말을 고치려면 SCENES만 고친다. 자막에 옮긴 말과 숫자가 쪽이나 data/와 다르면 멈춘다.
"""
import argparse
import base64
import json
import mimetypes
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import demo_video as v1
from demo_video import CLOCK, GAP, LIVE, QUICK, ROOT, SITE, TAIL, run

NAME = "출생의비밀_시연_2판"
DAY = "2026-12-29"
NO, HOME_NO = "1996061705354", "20100543066"  # 오로나민C, 첫 화면 카드의 업소
ASK = "https://www.genrank.com/ko-kr/q/food-energy-drinks-transactional-stamina-fatigue"
FRAME = (58, 540, 536, 612)  # 592×1280 녹화에서 붉은 틀 안쪽
HEAD = (172, 216)  # 녹화가 옛 제목일 때 그 자리(위에서부터, 높이)를 종이색으로 덮는다. 지금 제목으로 다시 녹화했으면 (0, 0)
QUICK.update(hook=0.05)

# (이름, 읽을 말, 오른쪽 자막). class는 1판과 같다. hold는 정한 때에 나온다.
SCENES = [
    ("hook", "이 번호 한 줄을 비추면,", "<p class=k>실제 휴대폰 녹화</p><p class=t>이 번호<br>한 줄을<br>비추면</p><p class=s>오로나민C 뒷면의<br>품목보고번호</p>"),
    ("home", "이 제품을 만든 집이 나옵니다.", "<p class=k>비추기 결과</p><p class='t'>만든 집이<br>나옵니다</p><p class='s hold' id=who><b>동아오츠카(주)</b><br>경상남도 함안군</p><p class=x>결과는 녹화 속 번호를<br>주소로 넣어 연 화면입니다.</p>"),
    ("why", "상표는 앞면에 크게 있습니다. 만든 집은 뒷면의 번호 한 줄이 말해 줍니다. 앞 열한 자리가 업소, 나머지가 제품입니다.",
     "<p class=k>번호가 말해 주는 것</p><p class='t mid'>상표는 앞면에,<br>만든 집은<br>뒷면 번호에</p><div class='code hold' id=code><p><b>19960617053</b><i>54</i></p><p><span>앞 11자리, 업소</span><span>제품</span></p></div>"),
    ("open", "쓰는 법은 하나입니다. 번호 비추기를 누르고, 틀을 줄에 맞춥니다.", "<p class=k>쓰는 법</p><p class='t'>누르고,<br>틀을 줄에<br>맞춥니다</p><p class='s hold' id=real>설치도 가입도 없이<br>휴대폰 브라우저에서</p>"),
    ("inside", "읽는 일은 휴대폰 안에서 끝납니다. 영상도 사진도 보내지 않습니다.", "<p class=k>카메라 영상과 사진은</p><p class=t>이 기기<br>안에서만<br>읽습니다</p><p class=s>저장하거나 보내지 않습니다</p>"),
    ("roof", "오로나민씨와 한 지붕에, 오란씨와 데미소다가 있습니다. 상표가 달라도, 등록 기록에는 같은 업소입니다.",
     "<p class=k>한 지붕의 다른 제품</p><p class='t mid'>오로나민C 옆에<br>오란씨, 데미소다</p><p class='s hold' id=same><b>상표가 달라도, 등록 기록에는<br>같은 업소입니다</b></p><p class='x hold' id=taste>맛과 배합은 저마다 다릅니다.</p>"),
    ("ai", "이 집에서 에이아이가 권한 제품도 나옵니다. 누르면, 어떤 물음에 뭐라고 답했는지 보이고, 원문은 젠랭크에서 봅니다.",
     "<p class=k>AI가 권한 제품</p><p class='t mid'>AI가 뭐라고<br>했는지까지</p><div class='tag hold' id=q><b>“{asked}”</b><q>{quote}</q></div><p class='x hold' id=q2>{ai}, 측정 주 {week}. 자료: GenRank.com<br>AI가 권한 것은 품질이나 판매 순위가 아닙니다.</p>"),
    ("many", "이런 집도 있습니다. 한 지붕에 팔백한 개, 그 가운데 에이아이가 권한 제품이 열두 개. 하이트제로도, 부르르도, 블루이글도 이 집 번호입니다.",
     "<p class=k>오케이에프음료 주식회사</p><div class=two><p><strong>801<small>개</small></strong>등록된 제품</p><p class=hold id=twelve><strong>12<small>개</small></strong>AI가 권한 제품</p></div><p class='s hold' id=names><b>하이트제로 0.00<br>부르르 제로 사이다<br>블루 이글 밸런스</b></p><p class='x hold' id=how>AI 답의 이름과 등록 제품 이름을 맞춰 이었습니다.<br>AI가 권한 것은 품질이나 판매 순위가 아닙니다.</p>"),
    ("careful", "빛이 번져 끝자리가 흐리면, 넘겨짚지 않습니다. 업소까지만 말하고, 읽은 줄을 보여 포장과 견주게 합니다.",
     "<p class=k>잘못 읽지 않으려고</p><p class=t>흐리면<br>업소까지만</p><p class='s hold' id=twice>같은 번호가 두 번 이상<br>똑같이 읽혀야 제품을 보입니다</p><p class='x hold' id=truly>녹화의 이 장면 한 장을<br>앱에 넣어 실제로 읽힌 결과입니다.</p>"),
    ("keep", "담기를 누르면 수첩에 쌓입니다. 새 자료가 나온 주에 다시 열면, 에이아이가 권한 제품이 달라졌는지 적혀 있습니다.",
     "<p class=k>수첩</p><p class=t>내가<br>찾은 집</p><p class='s hold' id=later>다음에 열면 AI가 권한 제품이<br>달라졌는지 적힙니다</p>"),
    ("pair", "두 제품을 맞대면, 형제인지도 봅니다.", "<p class=k>뒷면 맞대기</p><p class='t'>둘이<br>형제인지<br>맞대 봅니다</p><p class=x>맥심 T.O.P와 서울우유 커피타운,<br>등록 기록에는 같은 업소입니다.</p>"),
    ("scale", "등록 제품 백구만 개, 업소 삼만여 곳. 여기에 먹을거리 질문 백여든세 개, 에이아이 답 천아흔여덟 편을 맞댔습니다.",
     "<p class=k>맞댄 자료</p><dl class=sums><div><dt>{registry}</dt><dd>식품안전나라 등록 제품</dd></div><div><dt>{homes}</dt><dd>등록 업소</dd></div><div class=hold id=g1><dt>{questions}</dt><dd>GenRank 먹을거리 질문</dd></div><div class=hold id=g2><dt>{answers}</dt><dd>AI 답, {week} 주</dd></div></dl>"),
    ("end", "다음에 장 볼 때, 뒷면을 비춰 보세요. 출생의 비밀.",
     "<img class=logo src='{site}assets/wordmark.svg'><p class='t'>뒷면을<br>비춰 보세요</p><p class='s url'>wjdwlsdn1216.github.io<br>/birth-secret</p><p class='s src2'>출처: GenRank.com, 식품안전나라</p>"),
]
BANNED = ["AI 기반", "한눈에", "인사이트", "스마트한", "틀렸", "속였", "속이", "최고", "1위", "경쟁", "다른 회사", "같은 공장"]
# 자막에 옮긴 말이 쪽에 그대로 있는지 본다. 결과 화면은 찍을 때 must()로 다시 본다
ON_PAGE = {
    "": ["만든 집이 나옵니다", "번호 비추기", "오케이에프음료 주식회사", "한 지붕에 등록된 제품 801개, 그 가운데 AI가 권한 제품 12개", "형제입니다. 등록 기록에는 같은 업소입니다"],
    "scan/": ["카메라 영상과 사진은 이 기기 안에서만 읽습니다. 저장하거나 보내지 않습니다", "앞 11자리가 업소, 나머지가 제품을 가리킵니다", "같은 번호가 두 번 이상 똑같이 읽혀야 제품을 보입니다", "업소까지만 보입니다",
              "질문 {questions}개의 답 {answers}편", "등록 업소 {homes}곳, 제품 {registry}개", "모인 수는 품질이나 판매 순위가 아닙니다", "이름을 맞춰 이었습니다"],
    "note/": ["찾은 집은 AI가 권한 제품이 달라졌는지 적힙니다"],
}

STAGE = v1.STAGE.replace("</style>", """#fridge{display:none}#clip{position:absolute;inset:0;width:390px;height:844px;z-index:2;visibility:hidden;pointer-events:none}
.code{width:700px;border-top:3px solid #1F1B16;padding-top:22px}.code p{display:flex;gap:18px}.code b,.code i{font:800 74px/1.3 "Pretendard","Noto Sans KR",sans-serif;font-variant-numeric:tabular-nums;padding:6px 14px;border-radius:8px}.code b{background:#FBE9E5;color:#B8232F}.code i{background:#F1ECE0}
.code span{font-size:32px;font-weight:600;padding:8px 14px}.code span:first-child{width:var(--w,520px);color:#B8232F}
.sums{width:860px;border-top:3px solid #1F1B16}.sums div{display:grid;grid-template-columns:400px 1fr;align-items:baseline;padding:14px 0 18px;border-bottom:2px solid #DAD1C0}.sums dt{font-size:76px;line-height:1.2;font-weight:800;letter-spacing:-.03em;color:#B8232F}.sums dd{font-size:34px;font-weight:600}
.src2{font-size:40px;font-weight:700}
#desk{position:absolute;inset:0;background:#F1ECE0;z-index:4;transform:translateY(-1100px);overflow:clip}#desk figure{position:absolute;left:50%;box-shadow:0 14px 40px #1f1b1640}#desk img{width:100%;height:auto}#front{width:640px;top:150px;margin-left:-320px}#label{width:900px;top:330px;margin-left:-450px;opacity:0}#label::after{content:"";position:absolute;left:.2%;top:31%;width:82%;height:27%;border:7px solid #B8232F;border-radius:10px;opacity:var(--o,0)}
</style>""").replace('<div id="fridge">', '<div id="desk"><figure id="front"><img src="photos/matseon-teabag.webp"></figure><figure id="label"><img src="photos/label-matseon-teabag.webp"></figure></div><div id="fridge">').replace("const look = (x, y, z, dur, delay = 0) => { let a; tween(dur, (k) => {", "let shot = 0; const snap = (x, y, z) => { shot++; Object.assign(cam, { x, y, z }); wake = true; };\nconst look = (x, y, z, dur, delay = 0) => { let a; const me = ++shot; tween(dur, (k) => { if (me !== shot) return;").replace('<div id="dot">', '<canvas id="clip" width="592" height="1280"></canvas><div id="dot">').replace('<p id="from">출처: GenRank.com</p>', '<p id="from">출처: GenRank.com, 식품안전나라</p>').replace("</script>", r"""
const reel = {};
async function getReel(name, n) { reel[name] = await Promise.all(Array.from({ length: n }, async (_, i) => { const x = new Image(); x.src = `__clip/${name}/${String(i + 1).padStart(4, "0")}.png`; await x.decode(); return x; })); }
let playing = null;
const still = (name, i) => $("#clip").getContext("2d").drawImage(reel[name][i], 0, 0, 592, 1280);
/** 녹화 구간을 처음부터 끝까지 한 번 튼다. 끝나면 마지막 장에 머문다. */
const roll = (name, dur) => { const n = reel[name].length; playing = name; still(name, 0); $("#clip").style.visibility = "visible"; tween(dur, (k) => { if (playing === name) still(name, Math.min(n - 1, Math.floor(k * n))); }, 0, "line"); };
/** 사진을 놓은 매대가 위에서 내려오고, 뒷면으로 바뀌고, 다시 올라간다. */
const desk = (down) => tween(.5, (k) => { $("#desk").style.transform = `translateY(${-1100 * (down ? 1 - k : k)}px)`; });
const front3 = (dur) => tween(dur, (k) => { $("#front").style.transform = `rotate(-2deg) scale(${1 + .06 * k})`; }, 0, "line");
const label3 = (dur) => { tween(.4, (k) => { $("#label").style.opacity = k; $("#front").style.opacity = 1 - .75 * k; }); tween(dur, (k) => { $("#label").style.transform = `scale(${1 + .1 * k})`; }, 0, "line"); tween(.35, (k) => { $("#label").style.setProperty("--o", k); }, .55); };
const cut = () => { playing = null; wake = true; $("#clip").style.visibility = "hidden"; };
/** 미끄러지지 않고 다른 쪽 화면으로 바로 바꾼다. */
const swap = () => { const a = $("#p" + front), b = $("#p" + (1 - front)); front = 1 - front; a.style.visibility = "hidden"; b.style.visibility = "visible"; b.style.transform = ""; b.style.zIndex = 1; a.style.zIndex = 0; wake = true; };
/** 끝 장면의 등록 도장. */
const seal = (svg) => { const m = $("#mark"); m.innerHTML = svg; Object.assign(m.style, { width: "230px" }); m.querySelector("svg").style.cssText = "width:230px;height:auto;animation:none;rotate:0deg"; tween(.2, (k) => { m.style.opacity = Math.min(1, k * 2); m.style.transform = `translate(1560px,300px) rotate(-8deg) scale(${mix(2.6, 1, k)})`; }, 0, "hit"); };
</script>""")


def span(text):
    """'23.6-24.85@0.5' → (23.6, 24.85, 0.5)"""
    m = re.fullmatch(r"([\d.]+)-([\d.]+)(?:@([\d.]+))?", text)
    if not m or float(m[1]) >= float(m[2]):
        raise argparse.ArgumentTypeError("구간은 시작-끝(초)으로 적습니다. 보기: 49.97-51.42 또는 23.6-24.85@0.5")
    return float(m[1]), float(m[2]), float(m[3] or 1)


def cut_clip(ff, clip, part, fps, out):
    """구간만 장으로 푼다. 맨 위 상태 표시줄과 맨 아래 주소 띠는 종이색으로 덮는다."""
    a, b, speed = part
    out.mkdir(parents=True)
    run(ff, "-ss", a, "-to", b, "-i", clip, "-vf", f"fps={fps / speed},scale=592:1280,drawbox=0:0:592:92:0xFBFAF6:fill,drawbox=0:{HEAD[0]}:592:{HEAD[1]}:0xFBFAF6:fill,drawbox=0:1132:592:148:0xFBFAF6:fill", out / "%04d.png")
    return len(list(out.glob("*.png")))


def facts():
    """자막에 쓸 숫자를 data/scan/totals.json에서 읽고, 옮긴 말이 쪽에 그대로 있는지 본다."""
    t = json.loads((ROOT / "data" / "scan" / "totals.json").read_text(encoding="utf-8"))
    v = {**{k: f"{t[k]:,}" for k in ("registry", "homes", "questions", "answers")}, "week": t["week"], "site": SITE}
    if (t["registry"] // 10000, t["homes"] // 10000, t["questions"], t["answers"]) != (109, 3, 183, 1098):
        raise SystemExit("자료의 수가 바뀌었습니다. 'scale'의 읽을 말을 고치세요.")
    bare = lambda s: re.sub(r"\s+", "", s)
    for p, words in ON_PAGE.items():
        text = bare(re.sub(r"<[^>]+>", "", v1.get(p)))
        gone = [w for w in words if bare(w.format(**v)) not in text]
        if gone:
            raise SystemExit(f"쪽({p or '첫 화면'})에 없는 말입니다. SCENES를 고치세요: {gone}")
    return v


def make_cues(v):
    cues = []
    for name, say, page in SCENES:
        c = {"name": name, "say": say, "html": re.sub(r"\{(\w+)\}", lambda m: str(v.get(m[1], m[0])), page)}
        plain = re.sub(r"<[^>]+>", " ", c["html"])
        for w in BANNED:
            if w in say or w in plain:
                raise SystemExit(f"쓰지 않기로 한 말 '{w}'이 '{name}'에 있습니다.")
        cues.append(c)
    return cues


def film(cues, fps, ff, silent, reels, glare):
    """1판의 film과 같은 방법으로 찍는다. reels: {이름: (폴더, 장 수, 내보낼 초)}, glare: 앱에 읽힐 사진."""
    from playwright.sync_api import sync_playwright
    errors, seats, sounds, left = [], [], [], []
    enc = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "png", "-i", "-",
                            "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-bf", "2", "-g", str(fps * 2),
                            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709", str(silent)], stdin=subprocess.PIPE)
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--lang=ko-KR"])
        ctx = br.new_context(viewport={"width": 1920, "height": 1080}, locale="ko-KR", timezone_id="Asia/Seoul", has_touch=True, service_workers="block")

        def outside(r):
            if r.request.is_navigation_request():
                left.append(r.request.url)
                r.fulfill(status=204)
            else:
                r.abort()

        def ours(r):
            path = r.request.url[len(SITE):]
            f = reels[path.split("/")[1]][0] / path.split("/")[2] if path.startswith("__clip/") else v1.local(path)
            kind = {".js": "text/javascript", ".woff2": "font/woff2", ".webp": "image/webp", ".wasm": "application/wasm"}.get(f.suffix) or mimetypes.guess_type(f.name)[0] or "application/octet-stream"
            r.fulfill(body=f.read_bytes(), content_type=kind + ("; charset=utf-8" if kind.startswith("text/") else "")) if f.is_file() else r.fulfill(status=404)
        ctx.route(lambda u: not u.startswith((SITE, "data:", "blob:")), outside)
        ctx.route(lambda u: u.startswith(SITE), ours)
        ctx.route("**/__stage", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body=STAGE))
        ctx.add_init_script(CLOCK)
        page = ctx.new_page()
        page.set_default_timeout(20000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(SITE + "__stage")
        cdp = ctx.new_cdp_session(page)
        js = page.evaluate
        now = [0.0, 0, b""]

        def go(dt):
            now[0] += dt
            while now[1] < round(now[0] * fps):
                now[1] += 1
                busy, seat = js("t => [tick(t), seat()]", now[1] / fps)
                if busy or not now[2]:
                    now[2] = base64.b64decode(cdp.send("Page.captureScreenshot", {"format": "png", "optimizeForSpeed": True})["data"])
                seats.append(seat)
                enc.stdin.write(now[2])

        def shown():
            return page.frame(name=f"p{js('front')}")

        def ready(f):
            f.evaluate("""async () => { await document.fonts.ready; await Promise.all([...document.images].map((x) => { x.loading = 'eager'; x.decoding = 'sync'; return x.decode().catch(() => {}); }));
              if (window.__arm) __arm(); }""")
            js("wake = true")

        def load(path, wait=None, photo=None):
            """보이지 않는 쪽 화면에 미리 받아 둔다. wait가 나올 때까지 쪽의 시계를 실제 시간만큼 넘긴다(이 동안은 찍지 않는다)."""
            js("d => { window.__day = d }", DAY + "T15:00:00+09:00")
            f = page.frame(name=f"p{1 - js('front')}")
            f.goto("about:blank")
            f.goto(SITE + path, wait_until="load")
            if photo:
                f.locator("#file").set_input_files(str(photo))
            for _ in range(900 if wait else 0):
                if f.locator(wait).count():
                    break
                f.evaluate("__tick(50)")
                page.wait_for_timeout(50)
            else:
                if wait:
                    raise RuntimeError(f"화면이 나오지 않습니다: {path} {wait}")
            ready(f)
            f.evaluate("__tick(1)")
            return f

        RECORD = "#record:not([hidden]) .birth"

        def must(f, *words):
            """자막에 옮긴 말이 지금 화면에 있는지 본다. 접힌 곳의 글도 본다."""
            text = re.sub(r"\s+", "", f.locator("body").evaluate("e => e.textContent"))
            gone = [w for w in words if re.sub(r"\s+", "", w) not in text]
            if gone:
                raise RuntimeError(f"화면에 없는 말입니다: {gone}")

        def glide(sel, top, dur=0.8):
            f = shown()
            f.evaluate("([y, ms]) => __glide(y, ms)", [f.locator(sel).first.evaluate("e => e.getBoundingClientRect().top + scrollY") - top, dur * 1000])

        def at(f, sel, top):
            f.evaluate("y => scrollTo({ top: y, behavior: 'instant' })", f.locator(sel).first.evaluate("e => e.getBoundingClientRect().top + scrollY") - top)

        def tap(sel, stay=False):
            """손가락 점을 옮겨 실제로 누른다. stay면 쪽을 옮기지 않고 가려던 주소만 돌려준다."""
            f = shown()
            js("([x, y]) => dot(x, y)", f.locator(sel).first.evaluate("e => { const r = e.getClientRects()[0]; return [r.left + r.width / 2, r.top + r.height / 2] }"))
            go(0.36)
            js("press()")
            go(0.12)
            f.evaluate("""(stay) => { window.__hit = false; window.__went = ''; addEventListener('click', (e) => { window.__hit = true; const a = e.target.closest('a'); if (stay && a) { window.__went = a.href; e.preventDefault(); e.stopPropagation(); } }, { once: true, capture: true }); }""", stay)
            f.locator(sel).first.tap()
            f.wait_for_function("window.__hit", timeout=5000)
            ready(f)
            js("lift(.16)")
            return f.evaluate("window.__went")

        def box(sel, last=None):
            """sel(부터 last까지)에 붉은 테를 두른다."""
            js("r => box(r)", shown().evaluate("""([a, b]) => { const p = document.querySelector(a).getBoundingClientRect(), q = (b ? [...document.querySelectorAll(b)].at(-1) : document.querySelector(a)).getBoundingClientRect(); return [p.left, p.top, Math.max(p.right, q.right), q.bottom]; }""", [sel, last]))

        def sfx(delay=0.0):
            sounds.append((now[0] + delay, "thud"))

        by, order, live = {c["name"]: c for c in cues}, [], [None]

        def cue(name, tight=False, **more):
            finish()
            c = live[0] = by[name]
            c["start"] = now[0]
            order.append(name)
            js("([h, t]) => say(h, t)", [re.sub(r"\{(\w+)\}", lambda m: more[m[1]], c["html"]), tight])

        def until(t):
            go(max(0, live[0]["start"] + t - now[0]))

        def word(text, nth=0):
            return [t for t, _, w in live[0]["words"] if w.startswith(text)][nth]

        def finish():
            c = live[0]
            if c:
                gap = QUICK.get(c["name"], GAP)
                over = now[0] - c["start"] - c["len"] - gap
                if over > 0.25:
                    print(f"  '{c['name']}': 화면이 목소리보다 {over:.1f}초 깁니다")
                until(c["len"] + gap)

        try:
            for name, (_, n, _) in reels.items():
                js("([a, n]) => getReel(a, n)", [name, n])
            js("document.fonts.load('800 80px Title', '형제').then(() => document.fonts.ready)")

            # 첫 장면: 실제 녹화에서 번호 줄이 틀에 맞고, 만든 집과 등록 도장이 뜬다
            f = load(f"scan/#no={NO}", RECORD)
            must(f, "이 제품을 만든 집", "동아오츠카(주)", "경상남도 함안군", "오로나민C")
            stamp = f.locator("#record .stamp").evaluate("e => e.outerHTML")
            js("P = 1120; snap(195, 372, 1.95)")
            cue("hook", tight=True)
            js("d => roll('hook', d)", reels["hook"][2])
            js("look(195, 372, 2.2, %f)" % reels["hook"][2])
            until(by["hook"]["len"] + QUICK["hook"])
            js("cut(); swap()")
            cue("home", tight=True)
            js("snap(195, 250, 1.9)")
            sfx(0.3)
            go(0.35)
            js("look(195, 215, 2.05, 1.6)")
            go(0.2)
            js("reveal('#who')")

            # 번호의 앞 11자리와 나머지
            js("Promise.all([...document.querySelectorAll('#desk img')].map((x) => x.decode()))")
            cue("why")
            js("bench(1000, .5)")
            js("desk(true)")
            js("front3(3.4)")
            until(word("만든") - 0.2)
            js("label3(4)")
            glide(".checkup .nos", 380, 0.4)
            js("snap(195, 400, 1.8)")
            until(word("앞", 1) - 0.4)
            js("desk(false)")
            js("look(195, 400, 2.0, 2.2)")
            go(0.4)
            box(".checkup .nos .home", ".checkup .nos .home")
            js("reveal('#code')")
            js("$('#code').style.setProperty('--w', $('#code b').offsetWidth + 'px')")
            until(by["why"]["len"])
            js("unbox()")

            # 쓰는 법: 첫 화면의 단추를 누르고, 다시 실제 녹화
            load("")
            cue("open")
            js("bench(900, .6)")
            js("look(195, 300, 1.45, .6)")
            js("flip(1)")
            until(word("번호") - 0.35)
            if tap(".acts .btn.go", stay=True) != SITE + "scan/#shoot":
                raise RuntimeError("번호 비추기 단추가 다른 곳으로 갑니다")
            go(0.12)
            js("d => roll('aim', d)", reels["aim"][2])
            js("snap(195, 372, 1.6)")
            js("look(195, 372, 1.9, %f)" % reels["aim"][2])
            until(max(word("맞춥니다"), now[0] - live[0]["start"] + 0.5))
            js("reveal('#real')")

            # 기기 안에서만 읽는다
            shown().evaluate("localStorage.clear()")
            f = load("scan/")
            f.evaluate("() => { const p = [...document.querySelectorAll('main p')].find((x) => x.textContent.startsWith('카메라 영상과 사진은')); p.id = 'only-here'; }")
            finish()
            js("swap(); cut()")
            cue("inside")
            js("snap(195, 380, 1.45)")
            js("look(195, 420, 1.75, 1.2)")
            glide("#only-here", 400, 1.1)
            go(1.15)
            box("#only-here")
            until(by["inside"]["len"])
            js("unbox()")

            # 한 지붕의 다른 제품
            f = load(f"scan/#no={NO}", RECORD)
            must(f, "한 지붕의 다른 제품", "오란씨 키위", "데미소다 청포도", "상표가 달라도, 등록 기록에는 같은 업소입니다. 맛과 배합은 저마다 다릅니다.")
            f.evaluate("__tick(800)")
            cue("roof")
            js("bench(820, .6)")
            js("look(195, 330, 1.5, .6)")
            js("flip(1)")
            go(0.65)
            glide(".roofmates h3", 230, 0.9)
            until(word("오란씨") - 0.1)
            box(".roofmates .kin li", ".roofmates > .kin:first-of-type li")
            until(word("상표가") - 0.15)
            js("unbox()")
            js("reveal('#same'); reveal('#taste', .1)")
            glide(".birth > .honest", 380, 0.9)
            go(0.95)
            box(".birth > .honest")
            until(by["roof"]["len"])
            js("unbox()")

            # AI가 권한 제품을 펼치고, 원문 링크를 누른다
            ask = f.locator(".picks .ask").first
            asked = re.match(r"“(.+)” 물음에 (.+)\((\d{4}-\d\d-\d\d) 주\)$", ask.locator(".asked").evaluate("e => e.textContent"))
            quote = ask.locator("blockquote").evaluate("e => e.textContent").strip("“”")
            must(f, "AI가 권한 것은 품질이나 판매 순위가 아닙니다.")
            cue("ai", asked=asked[1], ai=asked[2], quote=quote)
            if asked[3] not in by["ai"]["html"]:
                raise RuntimeError("측정 주가 자막과 다릅니다")
            js("look(195, 330, 1.5, .7)")
            glide(".picks summary", 250, 0.9)
            until(word("누르면") - 0.4)
            tap(".picks summary")
            go(0.15)
            glide(".picks summary", 130, 0.6)
            until(max(word("뭐라고") - 0.3, now[0] - live[0]["start"]))
            js("reveal('#q'); reveal('#q2', .15)")
            box(".picks .ask .asked", ".picks .ask blockquote")
            until(word("원문") - 0.3)
            js("unbox()")
            tap(".picks .ask .src a")
            for _ in range(50):
                if left:
                    break
                page.wait_for_timeout(100)
            if left != [ASK]:
                raise RuntimeError(f"링크가 다른 곳으로 갑니다: {left}")

            # AI가 권한 제품이 가장 많이 모인 집: 첫 화면의 카드에서 들어간다
            f = load("")
            f.evaluate("() => { localStorage.clear(); }")
            at(f, "a[href*='#no=']", 330)
            cue("many")
            js("look(195, 380, 1.5, .5)")
            js("flip(1)")
            go(0.6)
            if tap("a[href*='#no=']", stay=True) != f"{SITE}scan/#no={HOME_NO}":
                raise RuntimeError("카드가 다른 업소로 갑니다")
            f = load(f"scan/#no={HOME_NO}", RECORD)
            must(f, "한 지붕에 제품 801개, 그 가운데 AI가 권한 제품은 12개입니다.", "하이트제로 0.00", "부르르 제로 사이다", "블루 이글 밸런스")
            js("look(195, 290, 1.6, .6)")
            js("flip(1)")
            sfx(0.3)
            until(word("에이아이가") - 0.1)
            js("reveal('#twelve')")
            box(".birth .verdict-line")
            until(word("하이트제로") - 0.9)
            js("unbox()")
            tap(".picks summary")
            js("reveal('#names', .2); reveal('#how', .3)")
            f.evaluate("() => [...document.querySelectorAll('.picks .said > li')].forEach((x, i) => { x.id = 'said' + i; })")
            names = f.locator(".picks .said h4").all_text_contents()
            for w, n in (("하이트제로", "하이트제로 0.00"), ("부르르", "부르르 제로 사이다"), ("블루이글", "블루 이글 밸런스")):
                until(max(word(w) - 0.35, now[0] - live[0]["start"]))
                glide(f"#said{names.index(n)}", 210, 0.55)
            go(0.5)

            # 빛이 번진 번호: 녹화의 한 장을 앱의 [사진으로]에 넣어 실제로 읽힌다
            f = load("scan/", RECORD, photo=glare)
            must(f, "업소까지만 찾았습니다", "앞 11자리는 거듭 같게 읽혔지만 뒷번호는 그렇지 않았습니다.", "포장의 번호와 같은지 견주세요.")
            f.evaluate("__tick(-1)")
            finish()
            js("roll('glare', %f)" % reels["glare"][2])
            js("snap(195, 372, 1.6)")
            cue("careful")
            js("look(195, 372, 1.72, 2.4)")
            until(word("넘겨짚지") - 0.1)
            js("cut(); swap()")
            js("snap(195, 260, 1.6)")
            sfx(0.3)
            go(0.3)
            js("look(195, 240, 1.75, 1.2)")
            until(word("업소까지만") - 0.1)
            box(".birth .kicker")
            js("reveal('#twice'); reveal('#truly', .15)")
            until(word("읽은") - 0.7)
            js("unbox()")
            js("look(195, 400, 1.6, .8)")
            glide(".checkup .proof", 430, 0.9)
            go(0.95)
            box(".checkup .proof canvas")
            until(by["careful"]["len"])
            js("unbox()")

            # 담고 수첩에서 본다
            f.evaluate("localStorage.clear()")
            f = load(f"scan/#no={NO}", RECORD)
            f.evaluate("__tick(800)")
            cue("keep")
            js("look(195, 520, 1.4, .5)")
            js("flip(1)")
            go(0.55)
            tap("#keep-it")
            must(f, "담았습니다.")
            go(0.5)
            if tap(".dock .told a", stay=True) != SITE + "note/":
                raise RuntimeError("수첩 링크가 다른 곳으로 갑니다")
            f = load("note/", "text=내가 찾은 집")
            must(f, "내가 찾은 집", "동아오츠카(주)")
            f.evaluate("() => { const h = [...document.querySelectorAll('h2')].find((x) => x.textContent === '내가 찾은 집'); h.id = 'my-homes'; h.nextElementSibling.id = 'my-list'; }")
            js("look(195, 400, 1.5, .5)")
            js("flip(1)")
            go(0.6)
            glide("#my-homes", 300, 0.8)
            until(max(word("다시") - 0.1, now[0] - live[0]["start"]))
            js("reveal('#later')")
            go(0.3)
            box("#my-list")
            until(by["keep"]["len"])
            js("unbox()")

            # 두 제품 맞대기
            f.evaluate("localStorage.clear()")
            f = load("")
            at(f, ".packs", 150)
            cue("pair")
            js("look(195, 330, 1.35, .5)")
            js("flip(1)")
            go(0.5)
            tap(".meet")
            sfx(1.35)
            go(1.35)
            js("look(195, 330, 1.5, .9)")
            until(by["pair"]["len"] + 0.75)  # 도장을 읽을 틈

            # 자료의 크기
            f = load("scan/")
            at(f, "#tops", 90)
            cue("scale")
            js("look(195, 330, 1.35, .6)")
            js("flip(1)")
            go(0.8)
            f.evaluate("([y, ms]) => __glide(y, ms)", [f.evaluate("scrollY") + 900, (by["scale"]["len"] - 1.2) * 1000])
            until(word("먹을거리") - 0.1)
            js("reveal('#g1')")
            until(word("답") - 0.4 if any(w.startswith("답") for *_, w in by["scale"]["words"]) else word("천아흔여덟") - 0.2)
            js("reveal('#g2')")

            # 끝: 첫 화면으로 돌아가고 등록 도장이 찍힌다
            load("")
            cue("end")
            js("back(.8)")
            js("flip(-1)")
            js("tween(.3, (k) => { $('#brand').style.opacity = $('#from').style.opacity = 1 - k; }, 0, 'line')")
            until(word("비춰") - 0.1)
            js("s => seal(s)", stamp)
            sfx(0.18)
            finish()
            go(TAIL)
        except Exception:
            lost = Path(tempfile.gettempdir()) / "birth-secret-멈춘화면.png"
            page.screenshot(path=lost)
            print(f"'{order[-1] if order else '처음'}'에서 멈췄습니다. 그때 화면: {lost}")
            raise
        finally:
            enc.stdin.close()
            enc.wait()
        br.close()
    if errors:
        raise SystemExit(f"찍는 동안 화면 오류: {errors[:3]}")
    if order != [c["name"] for c in cues]:
        raise SystemExit("SCENES의 차례와 누르는 차례가 다릅니다.")
    return seats, sounds, now[1] / fps


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="2판 시연 영상 만들기")
    ap.add_argument("--clip", type=Path, help="아이폰 화면 녹화(세로 화면 전체)")
    ap.add_argument("--hook", type=span, default="49.97-51.42", help="첫 장면: 오로나민C 번호 줄이 틀에 맞은 구간")
    ap.add_argument("--aim", type=span, default="23.6-24.85@0.5", help="쓰는 법: 번호 줄이 틀에 맞은 구간")
    ap.add_argument("--glare", type=span, default="8.22-8.52@0.15", help="빛이 번진 번호 줄 구간")
    ap.add_argument("--glare-clip", type=Path, help="빛이 번진 장면만 다른 녹화에서 가져올 때")
    ap.add_argument("--out", type=Path, default=ROOT / "video")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--frames", type=Path, help="쓴 녹화 장 전부와 2초마다 한 장씩을 둘 폴더")
    ap.add_argument("--voice", action="store_true", help="목소리만 만들어 길이를 본다")
    args = ap.parse_args()
    if not args.voice and not args.clip:
        ap.error("--clip 녹화파일이 필요합니다")
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="birth-secret-2-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        v1.MADE = v1.build(tmp / "made")
        values = facts()
        cues = make_cues(values)
        v1.voices(cues, ff)
        for c in cues:
            print(f"  {c['name']:7} {c['len']:4.1f}초: {c['say']}")
        print(f"목소리와 쉼 {sum(c['len'] + QUICK.get(c['name'], GAP) for c in cues) + TAIL:.1f}초")
        if args.voice:
            return 0
        reels = {}
        for name in ("hook", "aim", "glare"):
            part = getattr(args, name)
            n = cut_clip(ff, args.glare_clip if name == "glare" and args.glare_clip else args.clip, part, args.fps, tmp / "clip" / name)
            reels[name] = (tmp / "clip" / name, n, n / args.fps)
            print(f"  녹화 {name}: {part[0]}~{part[1]}초, {n}장, 내보낼 길이 {n / args.fps:.1f}초")
        from PIL import Image
        mid = sorted(reels["glare"][0].glob("*.png"))[reels["glare"][1] // 2]
        glare = tmp / "glare.png"
        Image.open(mid).convert("RGB").crop(FRAME).save(glare)
        args.out.mkdir(parents=True, exist_ok=True)
        mp4, silent, sound, began = args.out / f"{NAME}.mp4", tmp / "v.mp4", tmp / "a.wav", time.time()
        seats, sounds, total = film(cues, args.fps, ff, silent, reels, glare)
        v1.mix(cues, sounds, total, sound)
        run(ff, "-i", silent, "-i", sound, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-15:TP=-1.5:LRA=9", "-ar", v1.SR, "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", mp4)
        if args.frames:
            args.frames.mkdir(parents=True, exist_ok=True)
            for name, (folder, n, _) in reels.items():
                run(ff, "-i", folder / "%04d.png", "-vf", f"scale=296:-1,tile=10x{-(-n // 10)}", "-frames:v", 1, args.frames / f"clip_{name}.png")
            run(ff, "-i", mp4, "-vf", "fps=1/2:round=down,scale=640:-1,tile=4x4", args.frames / "tile_%d.png")
    print(f"{time.time() - began:.0f}초 걸려 만들었습니다: {mp4}, {mp4.stat().st_size / 1048576:.1f}MB")
    for c in cues:
        print(f"  {int(c['start'] // 60)}:{c['start'] % 60:05.2f} {c['name']}")
    video, audio = v1.length(ff, mp4, "0:v"), v1.length(ff, mp4, "0:a")
    print(f"화면 {video:.2f}초, 소리 {audio:.2f}초")
    bad = v1.report(v1.blanks(ff, mp4, seats), args.fps)
    if not 60 <= total <= 90:
        print(f"길이가 60~90초를 벗어났습니다({total:.1f}초).")
        bad = True
    if abs(video - audio) > 0.15:
        print("화면과 소리의 길이가 다릅니다.")
        bad = True
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
