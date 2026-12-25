"""시연 영상을 처음부터 끝까지 다시 찍는다. 배포된 사이트를 휴대폰 폭으로 눌러 녹화하고, 큰 글 자막과 목소리를 붙인다.

쓰는 법: python scripts/demo_video.py               # video/출생의비밀_시연.mp4 (1920×1080)
         python scripts/demo_video.py --frames 폴더 # 자막마다 한 장씩 뽑아 눈으로 확인

필요한 것: playwright(Chromium), pillow, imageio-ffmpeg, edge-tts, Windows 맑은 고딕.
  python -m pip install playwright pillow imageio-ffmpeg edge-tts
edge-tts는 아래 SCENES의 읽을 말을 외부 음성 서비스로 보낸다. 개인정보나 키를 적지 않는다.

말을 고치려면 SCENES만 고친다. {n}처럼 중괄호로 적은 숫자는 배포된 첫 화면에서 읽고, data/verified.json과 다르면 멈춘다.
"""
import argparse
import asyncio
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://wjdwlsdn1216.github.io/birth-secret/"
HOST = "https://wjdwlsdn1216.github.io/"
VOICE, RATE = "ko-KR-InJoonNeural", "+8%"
GAP = 0.35  # 한 문장이 끝나고 다음 문장까지 쉬는 시간(초)
TAIL = 1.2  # 마지막 문장 뒤에 머무는 시간(초)
MADE_UP = "봉지 이름과 값은\n시연하려고 넣은 것입니다"

# (이름, 왼쪽 큰 글 자막, 읽을 말, 오른쪽 큰 글, 오른쪽 작은 글, 왼쪽 아래 작은 글)
SCENES = [
    ("hold", "마트에서\n비슷한 두 봉지를\n들었습니다", "마트에서 비슷한 두 봉지를 들었습니다. 뭘 고를까요?", "뭘 고르지?", "코인육수 두 봉지", ""),
    ("said", "AI는 한 답에서\n둘을 따로\n소개했습니다", "AI는 한 답에서, 이 둘을 따로 소개했습니다.", "한 답, 두 줄", "Microsoft Copilot\n측정 주 2026-10-25", ""),
    ("price", "“맛 균형 최고” 279원\n“비싼 편” 534원", "하나는, 맛 균형 최고, 279원. 하나는, 프리미엄이지만 비싼 편, 534원.", "279 / 534", "AI가 적은 한 알 값(원)\n알 크기가 다르면\n값 차이도 달라집니다", ""),
    ("meet", "뒷면을\n맞대 봅니다", "뒷면을 맞대 봅니다.", "", "", ""),
    ("stamp", "번호 앞 11자리가\n똑같습니다\n형제입니다", "등록 번호 앞 열한 자리가 똑같습니다. 형제입니다.", "형제", "같은 곳에\n올라 있는 제품\n(등록 기록으로 견줌)", ""),
    ("twelve", "AI 답 {n}편 중 {sib}편이\n같은 번호의 둘을\n나란히 권했습니다", "코인육수를 추천한 AI 답 {n}편 중 {sib}편이, 같은 번호로 올라 있는 두 제품을 나란히 권했습니다.", "{sib}편", "코인육수 AI 답 {n}편 중\n(봉지에 따라 번호가\n다를 수 있는 이름 포함)", ""),
    ("zero", "같은 곳이라고\n말한 답은\n{said}편입니다", "같은 곳이라고 말한 답은, 영 편입니다.", "{said}편", "“같은 곳”이라고\n말한 답", ""),
    ("todo", "그래서\n할 일 세 가지가\n나옵니다", "그래서 할 일 세 가지가 나옵니다. 원재료명 앞쪽 다섯 가지를 견주고, 하나에 얼마인지 세고, 수첩에 적습니다.", "3가지", "1. 원재료 앞쪽 다섯 가지\n2. 하나에 얼마\n3. 수첩에 적기", ""),
    ("bag", "내 봉지가\nF1인지 F2인지\n고릅니다", "같은 이름도 봉지에 따라 번호가 다를 수 있습니다. 소비기한 옆 글자를 고르면, 다시 판정합니다.", "F1 / F2", "소비기한 옆 글자\n같은 회사의 두 업소", ""),
    ("honest", "같은 곳에서\n만들었다고\n같은 제품은 아닙니다", "같은 곳에서 만들었다고, 같은 제품은 아닙니다.", "", "", ""),
    ("kin", "내 손에 든 둘은\n번호를 넣습니다\n앞자리가 같으면 형제", "내 손에 든 둘은, 번호를 넣어 봅니다. 앞자리가 같으면 형제.", "형제", "번호 앞 11자리가 같음", ""),
    ("cousin", "회사만 같으면\n사촌", "회사는 같고, 등록된 곳이 다르면 사촌.", "사촌", "회사는 같고\n등록된 곳이 다름", ""),
    ("apart", "둘 다 아니면\n다른 곳", "둘 다 아니면, 번호로는 다른 곳입니다.", "다른 곳", "번호로 본 결과", ""),
    ("write", "값을 넣고\n수첩에 적습니다", "값을 넣고, 수첩에 적어 둡니다. 이 브라우저에만 남습니다.", "수첩", "적은 것은\n이 브라우저에만 남음", MADE_UP),
    ("again", "다음 장날\n다시 열면\n지난 값이 있습니다", "다음 장날 다시 열면, 지난번에 적은 값이 나옵니다.", "지난 값", "첫 화면 맨 위에", MADE_UP),
    ("diff", "새 값을 넣으면\n오르내린 만큼\n보입니다", "새 값을 넣으면, 오르내린 만큼이 보입니다.", "오늘 값", "지난번 값과 나란히", MADE_UP),
    ("source", "AI가 한 말에는\nGenRank 원문 링크가\n있습니다", "AI가 한 말에는, 젠랭크 원문 링크가 있습니다.", "GenRank", "AI 답을 모은 곳\n출처: GenRank.com", ""),
    ("end", "고르기 직전에\n뒷면을\n맞대 보세요", "고르기 직전에, 뒷면을 맞대 보세요. 출생의 비밀.", "출생의 비밀", "wjdwlsdn1216.github.io\n/birth-secret", ""),
]
BANNED = ["AI 기반", "한눈에", "인사이트", "스마트한", "틀렸", "속였", "속이"]
ON_PAGE = ["맛 균형 최고", "프리미엄이지만 비싼 편", "279원/알", "534원/알", "Microsoft Copilot", "같은 곳에서 만들었다고 같은 제품은 아닙니다"]
FIRST_DAY, NEXT_DAY = "2026-12-18T15:00:00+09:00", "2026-12-25T15:00:00+09:00"  # 수첩에 적은 날과 다시 연 날

W, H, ZOOM = 390, 844, 2
PHONE_H = 1040
PHONE_W = round(PHONE_H * W / H / 2) * 2
PHONE_X, PHONE_Y = (1920 - PHONE_W) // 2, 20
INK, PAPER, GOLD, SEAL, GRAY = "#17211d", "#ffffff", "#f0b51e", "#c3142d", "#b9c6be"
START = (255, 0, 255)  # 이 색이 사라지는 순간이 영상의 0초
MARK = 12  # 왼쪽 아래 모서리의 작은 네모. 문장이 바뀔 때마다 색을 뒤집어 목소리와 화면을 맞춘다(완성본에서는 둥근 모서리에 가려진다)

# 또렷하게 찍으려고 사이트를 휴대폰 폭 그대로 안쪽 틀에 띄우고 두 배로 키운다. 누르는 점도 이 틀에 그린다.
SHELL = f"""<!doctype html><meta charset="utf-8"><style>
html,body{{margin:0;overflow:hidden;background:#d9e5dc}}
iframe{{position:fixed;left:0;top:0;border:0;width:{W}px;height:{H}px;transform:scale({ZOOM});transform-origin:0 0}}
#dot{{position:fixed;z-index:2;width:64px;height:64px;margin:-32px;border-radius:50%;background:rgba(0,98,255,.42);border:4px solid #fff;box-shadow:0 0 0 2px rgba(0,60,160,.55);opacity:0;pointer-events:none;transition:left .3s ease,top .3s ease,opacity .2s,transform .12s}}
#dot.on{{opacity:1}} #dot.down{{transform:scale(.68)}}
#start{{position:fixed;inset:0;z-index:3;background:rgb{START}}}
#mark{{position:fixed;left:0;bottom:0;z-index:4;width:{MARK}px;height:{MARK}px;background:#fff}}
#mark.on{{background:#000}}
</style><iframe name="phone"></iframe><div id="dot"></div><div id="start"></div><div id="mark"></div>"""
SCROLL = """([y, ms]) => new Promise(done => { const a = scrollY, b = Math.max(0, Math.min(y, document.documentElement.scrollHeight - innerHeight)); let t0;
  if (Math.abs(a - b) < 2) return done();
  requestAnimationFrame(function step(t) { t0 ??= t; const k = Math.min(1, (t - t0) / ms), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2; scrollTo({ top: a + (b - a) * e, behavior: 'instant' }); k < 1 ? requestAnimationFrame(step) : done(); }); })"""


def facts():
    """자막에 쓸 숫자와 인용을 배포된 첫 화면에서 읽고, 따로 센 값과 같은지 본다."""
    with urllib.request.urlopen(SITE, timeout=30) as r:
        html = r.read().decode("utf-8")
    missing = [x for x in ON_PAGE if x not in html]
    if missing:
        raise SystemExit(f"배포된 첫 화면에 없는 말입니다. SCENES를 고치세요: {missing}")
    v = {k: int(re.search(rf'data-f="fields\.coin\.{k}">(\d+)<', html).group(1)) for k in ("n", "sib", "said")}
    want = json.loads((ROOT / "data" / "verified.json").read_text(encoding="utf-8"))["values"]
    if any(want[f"fields.coin.{k}"] != v[k] for k in v):
        raise SystemExit(f"배포된 화면과 data/verified.json이 다릅니다: {v} / {want}")
    return v


def make_cues(v):
    keys = ("name", "cap", "say", "big", "small", "note")
    cues = [dict(zip(keys, (x.format(**v) for x in row))) for row in SCENES]
    for c in cues:
        for w in BANNED:
            if w in " ".join(c.values()):
                raise SystemExit(f"쓰지 않기로 한 말 '{w}'이 '{c['name']}'에 있습니다.")
    return cues


def run(ff, *args):
    r = subprocess.run([ff, "-hide_banner", "-y", *map(str, args)], capture_output=True)
    if r.returncode:
        raise SystemExit("ffmpeg 오류:\n" + r.stderr.decode("utf-8", "replace")[-1500:])
    return r


def seconds(ff, path, stream="0"):
    """소리나 화면을 끝까지 풀어 실제 길이를 잰다."""
    text = run(ff, "-i", path, "-map", stream, "-f", "null", "-").stderr.decode("utf-8", "replace")
    h, m, s = re.findall(r"time=(\d+):(\d+):([\d.]+)", text)[-1]
    return int(h) * 3600 + int(m) * 60 + float(s)


def voices(cues, ff, work):
    """읽을 말을 목소리로 만들고 길이를 잰다. 같은 말은 임시 폴더에 남겨 다시 쓴다."""
    import edge_tts
    box = Path(tempfile.gettempdir()) / "birth-secret-voice"
    box.mkdir(exist_ok=True)
    for c in cues:
        mp3 = box / (hashlib.sha1(f"{VOICE}{RATE}{c['say']}".encode()).hexdigest() + ".mp3")
        for turn in range(3):
            if mp3.exists():
                break
            try:
                part = mp3.with_suffix(".part")
                asyncio.run(edge_tts.Communicate(c["say"], VOICE, rate=RATE).save(str(part)))
                part.replace(mp3)
            except Exception:
                if turn == 2:
                    raise
                time.sleep(2)
        c["voice"] = work / f"{c['name']}.wav"  # 앞뒤 빈 소리를 자르고, 문장 사이의 긴 쉼은 0.6초로 줄인다
        trim = "silenceremove=start_periods=1:start_threshold=-45dB"
        run(ff, "-i", mp3, "-af", f"{trim},areverse,{trim},areverse,silenceremove=stop_periods=-1:stop_duration=0.6:stop_threshold=-45dB", "-ar", 48000, "-ac", 1, c["voice"])
        c["len"] = seconds(ff, c["voice"])


def record(cues, work):
    """배포된 사이트를 눌러 가며 녹화한다. 문장마다 시작한 때(start)를 적는다."""
    from playwright.sync_api import sync_playwright
    by, errors, done = {c["name"]: c for c in cues}, [], []
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--lang=ko-KR"])
        size = {"width": W * ZOOM, "height": H * ZOOM}
        ctx = br.new_context(viewport=size, locale="ko-KR", timezone_id="Asia/Seoul", has_touch=True, service_workers="block",
                             record_video_dir=str(work / "rec"), record_video_size=size)
        ctx.route(lambda u: not u.startswith((HOST, "data:")), lambda r: r.abort())
        ctx.route("**/__shell", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body=SHELL))
        page = ctx.new_page()
        page.set_default_timeout(15000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(SITE + "__shell")
        f = page.frame(name="phone")

        def wait(s):
            page.wait_for_timeout(s * 1000)

        def visit(path):
            f.goto(SITE + path, wait_until="load")

        def bring(sel, top=60, ms=800):
            """sel이 화면 위에서 top만큼 떨어진 곳에 오게 부드럽게 내린다."""
            y = f.locator(sel).first.evaluate("e => e.getBoundingClientRect().top + scrollY")
            f.evaluate(SCROLL, [y - top, ms])

        def dot(on):
            page.evaluate("on => document.querySelector('#dot').classList.toggle('on', on)", on)

        def point(sel):
            x, y = f.locator(sel).first.evaluate("e => { const r = e.getClientRects()[0]; return [r.left + Math.min(r.width / 2, 150), r.top + r.height / 2] }")
            page.evaluate("([x, y]) => { const d = document.querySelector('#dot'); d.style.left = x + 'px'; d.style.top = y + 'px'; d.classList.add('on') }", [x * ZOOM, y * ZOOM])
            wait(0.35)

        def tap(sel, after=0.2):
            top, bottom = f.locator(sel).first.evaluate("e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom] }")
            if top < 0 or bottom > H:
                bring(sel, 420, 500)
            point(sel)
            page.evaluate("document.querySelector('#dot').classList.add('down')")
            wait(0.12)
            f.locator(sel).first.tap()
            page.evaluate("document.querySelector('#dot').classList.remove('down')")
            wait(0.12)
            dot(False)
            wait(after)

        def numbers(a, b, typed=False):
            """두 칸에 번호를 넣고 맞댄다."""
            f.evaluate(SCROLL, [0, 350])
            for side, no in (("a", a), ("b", b)):
                if typed:
                    f.locator(f"#no-{side}").fill("")
                    f.locator(f"#no-{side}").press_sequentially(no, delay=60)
                else:
                    f.locator(f"#no-{side}").fill(no)
            tap("#check [type=submit]", 0)
            f.wait_for_selector("#result h3")

        def prices(**v):
            for name, x in v.items():
                f.locator(f"#price [name={name}]").fill(x)
                wait(0.22)

        @contextmanager
        def cue(name):
            c = by[name]
            page.evaluate("document.querySelector('#mark').classList.toggle('on')")  # 녹화에도 바뀐 때를 남긴다
            c["start"] = time.perf_counter() - zero
            yield
            left = c["start"] + c["len"] + GAP - (time.perf_counter() - zero)
            if left < -0.3:
                print(f"'{name}': 화면이 목소리보다 {-left:.1f}초 깁니다")
            wait(max(0, left))
            done.append(name)

        try:
            visit("check/")  # 미리 받아 두어, 녹화 중에 쪽을 옮길 때 빈 화면이 보이지 않게 한다
            visit("")
            f.evaluate("scrollTo(0, document.querySelector('.packs .turn').getBoundingClientRect().top - 200)")
            wait(0.8)
            page.evaluate("new Promise(r => { document.querySelector('#start').remove(); requestAnimationFrame(() => requestAnimationFrame(r)) })")
            zero = time.perf_counter()

            # 첫 화면: 두 봉지, AI의 소개, 맞대기
            with cue("hold"):
                pass
            with cue("said"):
                f.evaluate(SCROLL, [0, 900])
            with cue("price"):
                wait(0.8)
                point(".pack.a blockquote")
                wait(2.6)
                point(".pack.b blockquote")
                wait(1.2)
                dot(False)
            with cue("meet"):
                tap(".meet", 0)
                f.wait_for_selector(".stage.met")
            with cue("stamp"):
                wait(0.3)
                bring(".packs .turn", 40, 500)
            # 찾은 것
            with cue("twelve"):
                bring(".fact", 90, 1300)
            with cue("zero"):
                wait(0.2)
                bring(".fact .versus", 330, 700)
            # 도장 뒤 할 일, 내 봉지 고르기
            with cue("todo"):
                bring(".verdict", 40, 1300)
            with cue("bag"):
                bring(".bag", 90, 800)
                wait(2.6)
                tap(".bag details:nth-of-type(2) summary")
            with cue("honest"):
                bring(".verdict .honest", 380, 700)

            # 내 둘 맞대기
            with cue("kin"):
                visit("check/")
                numbers("20180596498", "20180596498", typed=True)
            with cue("cousin"):
                numbers("20220857364", "20180596498")
            with cue("apart"):
                numbers("20180596498", "20240683424")

            # 수첩: 한 주 전에 적고, 다시 연다
            page.clock.set_fixed_time(FIRST_DAY)
            with cue("write"):
                numbers("20180596498", "20180596498")
                bring("#price fieldset.a", 60, 500)
                prices(na="빨간 봉지", pa="4000", ca="20", nb="노란 봉지", pb="4500", cb="15")
                tap("#keep")
                f.wait_for_function("document.querySelector('#kept').textContent.includes('적었습니다')")
            page.clock.set_fixed_time(NEXT_DAY)
            with cue("again"):
                visit("")
                f.wait_for_selector("#again .btn")
                wait(0.4)
                tap("#again summary")
            with cue("diff"):
                tap("#again .btn", 0)
                f.wait_for_function("document.querySelector('#price') && !document.querySelector('#price').hidden")
                bring("#price fieldset.a", 60, 400)
                prices(pa="4400", ca="20", pb="4200", cb="15")
                f.wait_for_function("/올랐습니다/.test(document.querySelector('#was').textContent)")
                bring("#was", 300, 500)
                wait(1.8)

            # 출처와 주소
            f.evaluate("localStorage.clear()")
            with cue("source"):
                visit("")
                wait(0.3)
                point(".by a.gr")
                wait(2)
                dot(False)
            with cue("end"):
                pass
            wait(TAIL + 0.5)
        except Exception:  # 사이트가 바뀌어 누를 곳을 못 찾으면 그때 화면을 남긴다
            lost = Path(tempfile.gettempdir()) / "birth-secret-멈춘화면.png"
            page.screenshot(path=lost)
            print(f"{len(done) + 1}번째 문장에서 멈췄습니다. 그때 화면: {lost}")
            raise
        video = page.video
        ctx.close()
        raw = work / "raw.webm"
        video.save_as(raw)
        br.close()
    if errors:
        raise SystemExit(f"녹화 중 화면 오류: {errors[:3]}")
    if done != [c["name"] for c in cues]:
        raise SystemExit("SCENES의 차례와 누르는 차례가 다릅니다.")
    return raw


def sync(ff, raw, cues):
    """녹화 파일의 시계는 실제와 조금 다르다. 녹화에 남긴 표시를 읽어 문장마다 시작한 때를 영상의 시계로 고친다."""
    def shades(crop):
        px = run(ff, "-v", "error", "-i", raw, "-vf", f"{crop}fps=25,scale=1:1:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-").stdout
        return [px[i:i + 3] for i in range(0, len(px) - 2, 3)]

    full = shades("")
    pink = [r > 180 and g < 90 and b > 180 for r, g, b in full]
    if True not in pink:
        raise SystemExit("녹화의 시작 표시를 찾지 못했습니다.")
    first = pink.index(True)
    begin = first + pink[first:].index(False)
    dark = [sum(x) < 384 for x in shades(f"crop={MARK - 4}:{MARK - 4}:2:in_h-{MARK - 2},")]
    turns = [i for i in range(begin, len(dark)) if dark[i] != (dark[i - 1] if i > begin else False)]
    if len(turns) != len(cues):
        raise SystemExit(f"문장 표시가 {len(cues)}개여야 하는데 {len(turns)}개를 읽었습니다.")
    slow = 0
    for c, turn in zip(cues, turns):
        at = (turn - begin) / 25
        slow, c["start"] = max(slow, abs(at - c["start"])), at
    print(f"화면과 목소리를 맞춤(가장 크게 어긋난 곳 {slow:.1f}초를 바로잡음)")
    return begin / 25, min((len(full) - begin) / 25, cues[-1]["start"] + cues[-1]["len"] + TAIL)


def card(c, path):
    """휴대폰 자리를 비운 1920×1080 판: 왼쪽 큰 글 자막, 오른쪽 핵심 말."""
    from PIL import Image, ImageDraw, ImageFont

    def font(size, bold=True):
        return ImageFont.truetype("malgunbd.ttf" if bold else "malgun.ttf", size)

    im = Image.new("RGBA", (1920, 1080), INK)
    d = ImageDraw.Draw(im)

    def fit(text, size, width, bold=True):
        while max(d.textlength(x, font=font(size, bold)) for x in text.split("\n")) > width:
            size -= 2
        return font(size, bold)

    left, side = 70, PHONE_X - 70 - 50
    d.rectangle([left, 90, left + 214, 90 + 58], fill=SEAL)
    d.text((left + 107, 118), "출생의 비밀", font=font(34), fill=PAPER, anchor="mm")
    d.multiline_text((left, 500), c["cap"], font=fit(c["cap"], 68, side), fill=PAPER, spacing=26, anchor="lm")
    if c["note"]:
        d.multiline_text((left, 800), c["note"], font=font(32, False), fill=GRAY, spacing=12)
    d.text((left, 990), "출처: GenRank.com", font=font(32, False), fill=GRAY, anchor="lm")
    x = PHONE_X + PHONE_W + 50
    if c["big"]:
        d.text((x, 480), c["big"], font=fit(c["big"], 132, side), fill=GOLD, anchor="ls")
        d.multiline_text((x, 520), c["small"], font=fit(c["small"], 44, side, False), fill=PAPER, spacing=16)
    hole = Image.new("L", im.size, 255)
    ImageDraw.Draw(hole).rounded_rectangle([PHONE_X, PHONE_Y, PHONE_X + PHONE_W - 1, PHONE_Y + PHONE_H - 1], 30, fill=0)
    im.putalpha(hole)
    im.save(path)


def compose(cues, raw, begin, total, ff, work, out):
    lines = []
    for i, c in enumerate(cues):
        card(c, work / f"card{i}.png")
        show = 0 if i == 0 else c["start"]
        end = cues[i + 1]["start"] if i + 1 < len(cues) else total
        lines += [f"file 'card{i}.png'", f"duration {end - show:.3f}"]
    lines.append(f"file 'card{len(cues) - 1}.png'")
    (work / "cards.txt").write_text("\n".join(lines), encoding="utf-8")
    args = ["-ss", f"{begin:.3f}", "-i", raw, "-f", "concat", "-safe", 0, "-i", work / "cards.txt"]
    for c in cues:
        args += ["-i", c["voice"]]
    graph = [f"[0:v]fps=25,scale={PHONE_W}:{PHONE_H}:flags=lanczos,pad=1920:1080:{PHONE_X}:{PHONE_Y}:color=0x17211d,setsar=1[p]",
             "[1:v]fps=25,format=rgba[c]", "[p][c]overlay=0:0:eof_action=repeat,format=yuv420p[v]"]
    graph += [f"[{i + 2}:a]adelay={round(c['start'] * 1000)}[a{i}]" for i, c in enumerate(cues)]
    graph.append("".join(f"[a{i}]" for i in range(len(cues))) + f"amix=inputs={len(cues)}:normalize=0,loudnorm=I=-16:TP=-1.5,aresample=48000,apad[a]")
    run(ff, *args, "-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}",
        "-c:v", "libx264", "-preset", "slow", "-crf", 18, "-movflags", "+faststart", out)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="시연 영상 만들기")
    ap.add_argument("--out", type=Path, default=ROOT / "video")
    ap.add_argument("--frames", type=Path, help="자막마다 끝나기 직전 한 장씩 뽑아 둘 폴더")
    args = ap.parse_args()
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="birth-secret-", ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        cues = make_cues(facts())
        voices(cues, ff, work)
        print(f"목소리 {sum(c['len'] for c in cues):.1f}초. 녹화 중(1~2분)")
        raw = record(cues, work)
        begin, total = sync(ff, raw, cues)
        args.out.mkdir(parents=True, exist_ok=True)
        mp4 = args.out / "출생의비밀_시연.mp4"
        compose(cues, raw, begin, total, ff, work, mp4)
    for i, c in enumerate(cues):
        print(f"{c['start']:6.2f}초 {c['name']:7} 말 {c['len']:.1f}초")
    print(f"영상: 화면 {seconds(ff, mp4, '0:v'):.2f}초, 소리 {seconds(ff, mp4, '0:a'):.2f}초, {mp4.stat().st_size / 1048576:.1f}MB")
    if args.frames:
        args.frames.mkdir(parents=True, exist_ok=True)
        for i, c in enumerate(cues):
            at = (cues[i + 1]["start"] if i + 1 < len(cues) else total) - 0.25
            run(ff, "-ss", f"{at:.2f}", "-i", mp4, "-frames:v", 1, args.frames / f"{i + 1:02d}_{c['name']}.png")
    if not 60 <= total <= 90:
        print(f"길이가 60~90초를 벗어났습니다({total:.1f}초). SCENES의 말을 고치세요.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
