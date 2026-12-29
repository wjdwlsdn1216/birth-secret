"""data/siblings.json으로 정적 사이트(site/)를 만든다. 서버 없이 열리는 HTML만 만든다. 설치할 패키지 없음.

환경 변수
- SITE_URL: 배포 주소(예: https://이름.github.io/저장소). canonical, og:image, sitemap에 쓴다.
- BASE: 하위 경로에 놓일 때 그 경로(예: /저장소). 없으면 빈 값.
"""
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import htfs  # noqa: E402
import scan_join  # noqa: E402
import site_home  # noqa: E402
import site_pages as pages  # noqa: E402
import site_scan  # noqa: E402
from site_art import wordmark  # noqa: E402
from site_core import BASE, OUT, ROOT, SITE_URL, SRC, load  # noqa: E402
from site_feed import calendar, feed  # noqa: E402
from site_og import og_images  # noqa: E402

PRIVATE = ["note/"]  # 이 기기에 적은 것을 보는 화면이라 sitemap에 넣지 않는다


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    d = load()
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "assets").mkdir(parents=True)
    for f in ("style.css", "app.js", "icon.svg"):
        shutil.copy(SRC / f, OUT / "assets" / f)
    for f in ("title.woff2", "OFL.txt"):
        shutil.copy(ROOT / "static" / "fonts" / f, OUT / "assets" / f)
    (OUT / "assets" / "wordmark.svg").write_text(wordmark(), encoding="utf-8", newline="\n")
    regs = {"makers": {}, "items": {}}  # 받은 건강기능식품 등록 제품. 맞대기 화면이 번호로 제품 이름을 찾는다
    for p in htfs.read("products.json", {"products": []})["products"]:
        regs["makers"][p["no"]] = p["maker"]
        regs["items"].setdefault(p["no"], []).append([p["tail"], p["name"]])
    (OUT / "assets" / "regs.json").write_text(json.dumps(regs, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    shutil.copytree(ROOT / "static" / "photos", OUT / "photos")
    og_images()
    site_scan.build_scan()  # 수첩이 조각의 판 이름을 쓰므로 먼저 만든다
    for make in (pages.build_index, pages.build_check, pages.build_play, pages.build_note, pages.build_where, pages.build_market, pages.build_found, pages.build_week, pages.build_about, pages.build_404, pages.build_offline, feed, calendar):
        make()
    for f in d["fields"].values():
        pages.build_field(f)
    for p in d["pairs"].values():
        pages.build_pair(p)
    for q in d["questions"].values():
        pages.build_question(q)
    for fam in d["families"].values():
        pages.build_family(fam)
    site_home.build_houses()
    for h in scan_join.recommended():
        site_home.build_house(h)
    paths = ["", "scan/", "check/", "play/", "where/", "market/", "found/", "week/", "about/"] + [f"f/{f['slug']}/" for f in d["fields"].values()] + [f"pair/{s}/" for s in d["pairs"]] + [f"q/{q}/" for q in d["questions"]] + [f"family/{k}/" for k in d["families"]] + ["home/"] + [f"home/{h}/" for h in scan_join.recommended()]
    shots = sorted({p for x in ("index.html", "check/index.html", "play/index.html", "note/index.html", "where/index.html") for p in re.findall(r'src="[^"]*(/photos/[^"]+)"', (OUT / x).read_text(encoding="utf-8"))})  # 오프라인에서도 보일 사진
    stamp = hashlib.sha256(b"".join(p.read_bytes() for p in sorted(OUT.rglob("*")) if p.is_file())).hexdigest()[:10]  # 내용이 바뀌면 보관함도 새로 만든다
    sw = (SRC / "sw.js").read_text(encoding="utf-8")
    for a, b in (("__BASE__", BASE), ("__SCAN__", site_scan.VERSION), ("__BUILD__", f"{d['latest_week']}-{stamp}"), ('"__PHOTOS__"', ", ".join(f'"{x}"' for x in shots))):
        sw = sw.replace(a, b)
    (OUT / "sw.js").write_text(sw, encoding="utf-8", newline="\n")
    if SITE_URL:
        sm = "".join(f"<url><loc>{SITE_URL}/{quote(p)}</loc><lastmod>{d['latest_week']}</lastmod></url>\n" for p in paths)
        (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}</urlset>\n', encoding="utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n" + (f"Sitemap: {SITE_URL}/sitemap.xml\n" if SITE_URL else ""), encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"쪽 {len(paths) + len(PRIVATE)}개(검색에 내는 주소 {len(paths)}개) → {OUT}")


if __name__ == "__main__":
    main()
