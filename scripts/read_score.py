"""번호를 읽는 도구의 성적을 잰다. 직접 찍은 뒷면 사진 7장(photos_raw/, 저장소에 없음)을 만든 사이트의 /scan/에서 그대로 읽는다.

python scripts/read_score.py    사이트를 만든 뒤에 돌린다. Playwright와 Pillow 필요
(가) 틀 맞춤: 번호 둘레를 틀로 잘랐을 때. 번호가 틀 너비의 85%, 70%, 60%를 채우고 조금씩 비껴간 세 자리에서, 화면과 같은 규칙(steady)으로 정해질 때까지 읽는다
(나) 사진으로: 사진을 올리고 아무 데도 짚지 않은 채 훑기에 맡겼을 때
(다) 기울기: 번호가 틀의 80%를 채운 채 사진을 0, ±2, ±3, ±4, ±5도 돌렸을 때. 63번
(라) 반사: 번호가 하나인 사진 5장에서, 번호 끝 0.4~3자리를 흰 타원으로 덮었을 때. 흰빛을 그려 넣은 합성이고 진짜 반사 사진이 아니다. 110번. 끝이 가려진 번호는 맞힐 수 없으므로 업소까지만이나 못 읽음이 바른 답이다
정답은 data/makers.json의 번호이고, photos_raw/읽은값.md가 있으면 사람이 눈으로 적은 번호와도 같은지 먼저 본다
한 번마다 다섯 가지로 가른다. 맞음: 적힌 번호를 모두, 그것만. 업소까지만: 업소는 맞고 뒷번호는 사람에게 묻는다. 일부: 번호가 둘인 포장에서 하나만. 못 읽음. 틀림: 적히지 않은 번호나 업소로 정함
틀림이 한 번이라도 있으면 끝에 1을 돌려준다
"""
import json
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_photos import BACK, RAW, ROOT  # noqa: E402
from serve import serve  # noqa: E402


def cases():
    """(사진, 번호 줄의 자리 [왼쪽, 위, 너비, 높이], 적힌 번호들). makers.json에는 앞 11자리의 자리만 있어 뒷번호만큼 늘린다."""
    out = []
    for x in json.loads((ROOT / "data" / "makers.json").read_text(encoding="utf-8"))["real"]:
        src, box = BACK[x["crop"].removesuffix(".webp")][:2]
        w, h, parts = box[2] - box[0], box[3] - box[1], [x] + ([x["also"]] if x["also"] else [])
        nos = [p["no"] + p["tail"] for p in parts]
        left, top = min(p["box"][0] for p in parts), min(p["box"][1] for p in parts)
        right, low = max(p["box"][0] + p["box"][2] for p in parts), max(p["box"][1] + p["box"][3] for p in parts)
        wide = (right - left) * w / 100 * (1.04 if len(parts) > 1 else (len(nos[0]) + ("teabag" in src)) / 11)
        out.append((src, [box[0] + left * w / 100, box[1] + top * h / 100, wide, (low - top) * h / 100], nos))
    return out


FRAME = """async ([src, box, fill, dx, dy, turn]) => {
  const im = new Image(); im.src = src; await im.decode();
  const cx = box[0] + box[2] / 2, cy = box[1] + box[3] / 2, w = box[2] / fill, h = w / 6, W = Math.ceil(w * 1.4), H = Math.ceil(w * .7), cv = document.createElement("canvas"), g = cv.getContext("2d");
  cv.width = W; cv.height = H; g.fillStyle = "#fff"; g.fillRect(0, 0, W, H); g.translate(W / 2, H / 2); g.rotate(turn * Math.PI / 180); g.drawImage(im, -cx, -cy);
  const d = await scanRead.steady(cv, scanRead.nine({ x: W / 2 - w / 2 + dx * w, y: H / 2 - h / 2 + dy * h, w, h }), 9);
  return d && { nos: d.nos, part: d.part };
}"""
GLARE = """async ([src, box, digits, n, soft, fill = .8, right = 1.2, alpha = 1, turn = 0]) => {
  const im = new Image(); im.src = src; await im.decode();
  const cx = box[0] + box[2] / 2, cy = box[1] + box[3] / 2, k = 1100 * fill / box[2], W = 1540, H = 770, cv = document.createElement("canvas"), g = cv.getContext("2d");
  cv.width = W; cv.height = H; g.fillStyle = "#fff"; g.fillRect(0, 0, W, H); g.translate(W / 2, H / 2); g.rotate(turn * Math.PI / 180); g.scale(k, k); g.drawImage(im, -cx, -cy); g.setTransform(1, 0, 0, 1, 0, 0);
  const wide = box[2] * k, one = wide / n, end = W / 2 + wide / 2, x0 = end - one * digits, x1 = end + one * right, light = g.createRadialGradient(0, 0, 0, 0, 0, 1), white = `rgba(255,255,255,${alpha})`;
  light.addColorStop(0, white); light.addColorStop(soft, white); light.addColorStop(1, "rgba(255,255,255,0)");
  g.translate((x0 + x1) / 2, H / 2); g.scale((x1 - x0) / 2, box[3] * k * .9); g.fillStyle = light; g.beginPath(); g.arc(0, 0, 1, 0, 7); g.fill();
  const d = await scanRead.steady(cv, scanRead.nine({ x: W / 2 - 550, y: H / 2 - 1100 / 12, w: 1100, h: 1100 / 6 }), 9);
  return d && { nos: d.nos, part: d.part };
}"""
HIDE, SOFT = (.4, .6, .8, 1, 1.2, 1.5, 1.8, 2, 2.3, 2.6, 3), (.6, .85)
TURNS = (0, 2, -2, 3, -3, 4, -4, 5, -5)
KINDS = ("맞음", "업소까지만", "일부", "못 읽음", "틀림")


def grade(d, nos):
    """정한 것 d({nos, part})를 적힌 번호 nos와 견준다."""
    if not d or not d["nos"]:
        return "못 읽음"
    homes = {n[:11] for n in nos}
    if any(n[:11] not in homes or (len(n) > 11 and n not in nos) for n in d["nos"]):
        return "틀림"
    return "맞음" if set(d["nos"]) == set(nos) else "업소까지만" if d["part"] else "일부"


def by_eye():
    """사람이 사진에서 읽어 적은 번호(photos_raw/읽은값.md)와 시험의 정답이 다른 사진. 적은 것이 없으면 None."""
    note = RAW / "읽은값.md"
    if not note.is_file():
        return None
    rows = [x.split("|") for x in note.read_text(encoding="utf-8").splitlines() if x.startswith("|") and "_*" in x]
    seen = {x[6].strip().removesuffix("_*"): {re.sub(r"\D", "", re.sub(r"F\d\)", "", n)) for n in x[2].split("/")} for x in rows}
    return [src for src, _, nos in cases() if seen.get(src.rsplit("_back", 1)[0]) != set(nos)]


def tally(name, board):
    whole = sum(board.values())
    print(f"{name} {whole}번: " + ", ".join(f"{k} {n}번({n / whole:.0%})" for k, n in board.items()))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from playwright.sync_api import sync_playwright
    if not RAW.is_dir():
        print("photos_raw/가 없어 재지 못함")
        return 0
    off = by_eye()
    print("눈으로 읽어 적은 번호와 견줌: " + ("적은 것이 없음" if off is None else f"다름 {', '.join(off)}" if off else f"사진 {len(cases())}장 모두 같음"))
    if off:
        return 1
    srv = serve()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    root = f"http://127.0.0.1:{srv.server_address[1]}"
    good, spots, swept, wrong, board, shine = 0, 0, 0, 0, {k: 0 for k in KINDS}, {k: 0 for k in KINDS}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block").new_page()
        pg.route("**/raw/*", lambda r: r.fulfill(path=str(RAW / r.request.url.rsplit("/", 1)[-1])))
        for src, box, nos in cases():
            pg.goto("about:blank")
            pg.goto(root + "/scan/")
            read = lambda *x: grade(pg.evaluate(FRAME, ["/raw/" + src, box, *x]), nos)
            row = [read(*x, 0) for x in ((.85, 0, 0), (.7, .05, .15), (.6, -.06, -.15))]
            tilt = {a: read(.8, 0, 0, a) for a in TURNS}
            for x in tilt.values():
                board[x] += 1
            if len(nos) == 1:
                for hide in HIDE:
                    for soft in SOFT:
                        shine[grade(pg.evaluate(GLARE, ["/raw/" + src, box, hide, len(nos[0]) + ("teabag" in src), soft]), nos)] += 1
            start = time.time()
            pg.locator("#file").set_input_files(str(RAW / src))
            pg.wait_for_function("document.body.classList.contains('found-it') || document.querySelector('#now').textContent.includes('찾지 못했습니다')", timeout=180000)
            got = [x for x in pg.evaluate("location.hash").removeprefix("#no=").split(",") if x]
            sweep = grade({"nos": got, "part": [x for x in got if len(x) == 11]}, nos)
            good, spots, swept, wrong = good + (row[0] == "맞음"), spots + row.count("맞음"), swept + (sweep == "맞음"), wrong + (row + [sweep]).count("틀림")
            print(f"{src}: (가) {', '.join(row)} / (나) {sweep} {time.time() - start:.1f}초 / (다) " + ", ".join(f"{a:+d}도 {x}" if a else f"0도 {x}" for a, x in tilt.items()), flush=True)
        b.close()
    srv.shutdown()
    print(f"사진 7장: (가) 틀 맞춤 {good}장, 비껴간 자리까지 21번 가운데 {spots}번 / (나) 사진으로 {swept}장 / (가)(나)에서 틀림 {wrong}번")
    tally("(다) 기울기", board)
    tally("(라) 합성 반사", shine)
    return 1 if wrong or board["틀림"] or shine["틀림"] else 0


if __name__ == "__main__":
    sys.exit(main())
