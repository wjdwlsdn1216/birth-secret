"""쪽을 휴대폰 폭으로 찍고 옆으로 넘치는 곳을 찾는다. Playwright 필요(개발할 때만).

python scripts/capture.py          모든 쪽을 320·360·375·390·412·768·1280 폭으로 열어 넘침, 잘린 글, 작은 단추, 콘솔 오류를 센다
python scripts/capture.py 폴더     위에 더해 390 폭 화면을 폴더에 찍는다
"""
import sys
import threading
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from serve import SITE, serve  # noqa: E402

WIDTHS = (320, 360, 375, 390, 412, 768, 1280)
PROBE = """() => {
  const bad = [], w = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth > w) bad.push('쪽 넘침 ' + document.documentElement.scrollWidth);
  for (const n of document.querySelectorAll('main *, header *, footer *')) {
    if (n.closest('svg, .scroll, .sr, .skip') || !n.checkVisibility()) continue;
    const r = n.getBoundingClientRect();
    if (r.width && !n.closest('.turn') && (r.right > w + 1 || r.left < -1)) bad.push('밖으로 나감 ' + n.tagName + '.' + n.className);
    if (n.scrollWidth > n.clientWidth + 1 && getComputedStyle(n).overflowX === 'hidden' && n.clientWidth) bad.push('잘림 ' + n.tagName + '.' + n.className);
    if (n.matches('button, .btn, input:not([type=radio]), .units label, nav a, .chips a') && r.height < 44) bad.push('작은 단추 ' + n.textContent.slice(0, 12) + ' ' + Math.round(r.height));
    if (n.childElementCount === 0 && n.textContent.trim() && parseFloat(getComputedStyle(n).fontSize) < 12.5) bad.push('작은 글자 ' + n.textContent.slice(0, 12));
  }
  for (const i of document.images) if (i.complete && !i.naturalWidth) bad.push('그림 없음 ' + i.src);
  // 글끼리 겹치는 곳: 글을 바로 담은 칸들의 자리를 둘씩 견준다
  const t = [...document.querySelectorAll('main *')].filter(n => !n.closest('svg, .packs, .act, .sr, .scroll') && n.checkVisibility() && [...n.childNodes].some(c => c.nodeType === 3 && c.textContent.trim()) && getComputedStyle(n).display !== 'inline')
    .map(n => [n, n.getBoundingClientRect()]);
  for (let i = 0; i < t.length; i++) for (let k = i + 1; k < t.length; k++) {
    const [a, r] = t[i], [b, q] = t[k];
    if (a.contains(b) || b.contains(a)) continue;
    if (Math.min(r.right, q.right) - Math.max(r.left, q.left) > 2 && Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top) > 2) bad.push('겹침 ' + a.textContent.slice(0, 14) + ' / ' + b.textContent.slice(0, 14));
  }
  const seen = [...document.querySelectorAll('main *, header *, footer *')].filter(n => !n.closest('svg, .sr, .skip') && n.checkVisibility());
  const size = seen.filter(n => [...n.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())).map(n => parseFloat(getComputedStyle(n).fontSize));
  const tap = seen.filter(n => n.matches('button, .btn, nav a, .chips a, input:not([type=radio])')).map(n => n.getBoundingClientRect().height);
  return { bad: [...new Set(bad)], font: Math.min(...size), tap: Math.min(...tap), over: document.documentElement.scrollWidth - w };
}"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    srv = serve()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    root = f"http://127.0.0.1:{srv.server_address[1]}/"
    paths = sorted(p.relative_to(SITE).as_posix().removesuffix("index.html") for p in SITE.rglob("*.html"))
    wrong = seen = 0
    print("| 폭 | 연 쪽 | 옆으로 넘침 | 가장 낮은 단추 | 가장 작은 글자 | 문제 있는 쪽 |\n|--:|--:|--:|--:|--:|--:|")
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w in WIDTHS:
            c = b.new_context(viewport={"width": w, "height": 844}, device_scale_factor=2 if w == 390 else 1, service_workers="block")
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
                    bad += probe()
                if pg.locator("details").count():  # 접힌 것도 모두 펼쳐서 다시 잰다
                    pg.evaluate("document.querySelectorAll('details').forEach(n => { n.open = true; })")
                    bad += probe()
                bad += logs
                logs.clear()
                seen += 1
                if bad:
                    wrong += 1
                    print(w, p or "/", bad[:4])
                if shots and w == 390:
                    shots.mkdir(parents=True, exist_ok=True)
                    pg.evaluate("Promise.all([...document.images].map(i => { i.loading = 'eager'; return i.decode().catch(() => 0); }))")
                    pg.screenshot(path=shots / f"{(p.strip('/') or 'home').replace('/', '_')}.png", full_page=True)
            print(f"| {w} | {len(paths)} | {max(x['over'] for x in facts)}px | {min(x['tap'] for x in facts):.0f}px | {min(x['font'] for x in facts):g}px | {wrong - before} |", flush=True)
            c.close()
        b.close()
    srv.shutdown()
    print(f"화면 {seen}개(쪽 {len(paths)} x 폭 {len(WIDTHS)}) 가운데 문제 있는 화면 {wrong}개")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
