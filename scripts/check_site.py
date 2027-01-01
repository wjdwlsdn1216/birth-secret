"""만든 사이트(site/)를 검사한다. 문제가 하나라도 있으면 1로 끝나고, 주간 갱신은 거기서 멈춘다.

화면 글 ↔ data ↔ 따로 센 값(data/verified.json) ↔ AI 답 원문을 차례로 맞댄다.
1 숫자: data-f 칸은 적힌 자리의 값과 같은가. 그 밖의 숫자는 자료 파일이나 screen_facts.json에 있는가. 제목과 설명의 숫자는 그 쪽 본문에 있는가
2 인용: 화면의 인용은 자료의 인용과, 자료의 인용은 AI 답 원문과 글자 그대로 같은가(원문이 있을 때)
3 근거: 대표 숫자의 쌍이 모두 직접 조회했거나 실물로 본 번호인가. 확인 중인 것이 섞이지 않았는가. 사진과 등록 기록이 같은 제품인가
4 링크: GenRank 답에서 온 수와 인용마다 같은 묶음(data-gr) 안에 그 질문이나 상표의 GenRank.com 쪽 링크가 있는가
5 주별: 달라진 쌍의 수를 답 표에서 다른 방법으로 다시 세어도 같은가. feed.xml과 week.ics가 그 값을 담았는가
6 모양: 그라데이션, 흐린 유리, 한쪽 색 띠, 큰 둥근 모서리, 보라색, 같은 칸 격자가 style.css에 없는가
8 비추기: /scan/의 숫자를 묶음에서 다시 센다. 조각(site/scan/)에서 등록 업소와 제품을 scan.js와 같은 길로 모두 찾아 묶음과 맞대고, 한 번에 받는 양이 300KB를 넘지 않는지 본다. 읽는 도구가 받은 그대로인지 본다
9 업소 쪽: /home/{번호}/마다 AI가 권한 제품, 인용과 물음, AI, 측정 주, GenRank.com 링크, 한 지붕의 제품이 묶음과 같은가. 쪽이 있어야 할 업소가 목록과 sitemap에 모두 있는가
7 쪽: 채워지지 않은 {빈칸}, 첫 HTML에 미리 나온 상태 알림, 제목, 설명, 공유 그림, 안쪽 링크와 #자리, 출처 표기, 금지어, 이모지, 키 모양
"""
import hashlib
import json
import os
import re
import sys
from datetime import date, timedelta
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_data import RESULTS, flavor, load_answers, plain  # noqa: E402
from make_font import title_text  # noqa: E402
from site_core import BASE, HONEST, OUT, ROOT, SRC, at, gr_entity_url, gr_q_url, load, scan_facts, webp_size  # noqa: E402
from site_pages import LOOK, lead  # noqa: E402
import build_scan  # noqa: E402
import scan_join as join  # noqa: E402
import site_home  # noqa: E402
import site_scan  # noqa: E402

BANNED = ["AI 기반", "한눈에", "인사이트", "스마트한", "AI가 틀렸", "AI가 속였", "속았", "싸구려", "꼼수", "바가지", "들통", "폭로", "판매 1위", "품질 1위", "정반대", "소문", "둔갑", "들켰", "들킨", "숨겼", "몰래", "처음 나타난 쌍", "만든 곳이 같은 두 제품", "경쟁 상표", "경쟁 제품", "경쟁사", "서로 다른 회사"]
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")
EMOJI_CUT = re.compile("\\s*[\U0001F000-\U0001FAFF\u2600-\u27BF]\uFE0F?\\s*")  # 업소 쪽은 인용 속 그림 글자를 줄임표로 바꿔 옮긴다
BLANK = re.compile(r"\{\s*[A-Za-z_]\w*\s*\}")  # app.js가 채우기 전의 빈칸
EARLY = ("주 전 것입니다", "인터넷이 끊겨 있습니다", "받아 둔 화면을 먼저 보입니다", "저장이 막혀 있", "이름을 불러오지 못했습니다")  # app.js가 때가 됐을 때만 만드는 알림
SECRET = re.compile(r"serviceKey=|Bearer [A-Za-z0-9]|gr_(?:live|test)_|[A-Za-z0-9+/]{60,}={0,2}|\b[0-9a-f]{64}\b")
OUTSIDE = ("https://www.genrank.com", "https://www.foodsafetykorea.go.kr/", "https://www.data.go.kr/", "https://lottemartzetta.com/products/")
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
GR_PAGE = re.compile(r"https://www\.genrank\.com/ko-kr/[qe]/[^/]+$")
GR_CELL = re.compile(r"(?!totals\.(?:number_pairs|pairs|families|members|real|real_matched)$)(?:fields|questions|pairs|members|families|cousins|now|weekly|totals|play\.decks\.\d+\.boards)\.|scan\.(?:totals\.(?:questions|answers|items|linked|homes_ai)|houses$|found\.|homes\.\d+\.(?:ai$|said\.|found\.)|top\.\d+\.ai$)")  # GenRank 답에서 센 값의 자리. 나머지는 등록 기록과 사진에서 센 값
VOID = {"meta", "link", "br", "img", "input", "hr", "path", "rect", "circle", "ellipse"}


class Page(HTMLParser):
    """한 쪽에서 글, data-f 칸, 링크, id, 인용, 사진을 뽑는다."""

    def __init__(self, html):
        super().__init__()
        self.stack, self.text, self.free, self.cells, self.links, self.ids, self.metas = [], [], [], [], [], set(), {}
        self.quotes, self.photos, self.images, self.title, self.pair = [], [], [], "", ""
        self.attrs, self.msgs = [], ""  # 속성에 적힌 글, app.js가 골라 보이는 문구(#msgs의 JSON)
        self.groups, self.need = [], []  # data-gr 묶음마다 든 GenRank 링크 수, 링크가 있어야 하는 자리(이름, 묶음 번호들)
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.attrs += [v for v in a.values() if v]
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "section" and "data-pair" in a:
            self.pair = a["data-pair"]
        if tag == "meta":
            self.metas[a.get("name") or a.get("property") or ""] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.metas["canonical"] = a["href"]
        if tag in ("a", "link") and "href" in a:
            self.links.append(a["href"])
        if tag in ("img", "script") and "src" in a:
            self.links.append(a["src"])
        if tag == "img":
            self.images.append(a)
            if any("front" in c for _, c, *_ in self.stack):
                self.photos.append((self.pair, a["src"].rsplit("/", 1)[-1]))
        inside = [g for _, _, _, g in self.stack if g is not None]
        if "data-gr" in a:
            self.groups.append(0)
        if tag == "a" and GR_PAGE.match(a.get("href", "")):
            for g in inside:
                self.groups[g] += 1
        if "data-f" in a:
            self.cells.append([a["data-f"], ""])
            if GR_CELL.match(a["data-f"]):
                self.need.append((a["data-f"], inside))
        if tag == "blockquote":
            self.quotes.append("")
            self.need.append(("인용", inside))
        if tag not in VOID:
            self.stack.append((tag, (a.get("id") if tag == "script" else a.get("class")) or "", "data-f" in a, len(self.groups) - 1 if "data-gr" in a else None))
            if tag not in ("a", "b", "span", "i"):
                self.text.append(" ")
                self.free.append(" ")

    def handle_endtag(self, tag):
        while any(t == tag for t, *_ in self.stack):  # 스스로 닫는 태그(<path/>)는 쌓지 않으므로 지나간다
            if self.stack.pop()[0] == tag:
                break

    def handle_data(self, data):
        tags = [t for t, *_ in self.stack]
        if "title" in tags:
            self.title += data
        if self.stack and self.stack[-1][:2] == ("script", "msgs"):
            self.msgs += data
        if {"script", "style", "title"} & set(tags):
            return
        self.text.append(data)
        if any(f for _, _, f, _ in self.stack):
            self.cells[-1][1] += data
            self.free.append(" ")
        else:
            self.free.append(data)
        if "blockquote" in tags:
            self.quotes[-1] += data


def check_cells(page):
    """data-f 칸의 글이 자료 안 그 자리의 값과 같은지."""
    out = []
    for path, shown in page.cells:
        try:
            real = f"{at(path):,}"
        except (KeyError, IndexError, TypeError, ValueError):
            out.append(f"자료에 없는 자리 {path}")
            continue
        if real != shown:
            out.append(f"{path}: 화면 {shown}, 자료 {real}")
    return out


def check_blanks(page):
    """app.js가 채울 {빈칸}이 글이나 속성에 그대로 나오거나, 일이 생겼을 때만 보일 알림이 첫 HTML의 글에 미리 있는지."""
    text = "".join(page.text)
    return [f"채워지지 않은 빈칸 {m}" for x in (text, page.title, *page.attrs) for m in BLANK.findall(x)] + [f"첫 HTML에 미리 나온 상태 알림: {w}" for w in EARLY if w in text]


def check_msgs(page, known):
    """화면 글과 같은 잣대로 #msgs의 문구를 본다: 근거 없는 숫자, 쓰지 않기로 한 말, 이모지, 바깥 주소."""
    if not page.msgs:
        return []
    m = json.loads(page.msgs)
    text = " ".join([*m["text"].values(), m["food"]["text"]])
    return check_free(Page(f"<p>{escape(text)}</p>"), known) + [f"쓰지 않기로 한 말: {w}" for w in BANNED if w in text] + [f"이모지 {x}" for x in EMOJI.findall(text)] + ([] if m["food"]["href"].startswith(OUTSIDE) else [f"모르는 바깥 주소 {m['food']['href']}"])


def check_links(page):
    """GenRank 자료가 든 자리마다 가장 안쪽 묶음(data-gr) 안에 genrank.com/ko-kr/q|e 링크가 있는지."""
    return [f"옆에 GenRank.com 질문·상표 링크가 없는 자료 {what}" for what, inside in page.need if not (inside and page.groups[inside[-1]])]


def check_counts(d):
    """둘을 함께 말한 답은 그 상표 하나를 말한 답보다 많을 수 없다. 쌍마다, 그리고 화면에 함께 적히는 번호마다 본다."""
    out = [f"{p['slug']}: 함께 {p['both']}편인데 {d['members'][p[s]]['name']}은 {d['members'][p[s]]['n']}편" for p in d["pairs"].values() for s in "ab" if p["both"] > d["members"][p[s]]["n"]]
    out += [f"{p['slug']}: 함께 {p['both']}편인데 이번 주까지의 답 표는 {len(p['rows'])}줄" for p in d["pairs"].values() if p["both"] != len(p["rows"])]
    for k, fam in d["families"].items():
        most = max((p["both"] for p in d["pairs"].values() if p["key"] == k), default=0)
        if not most <= fam["together"] <= sum(p["both"] for p in d["pairs"].values() if p["key"] == k):
            out.append(f"{k}: 둘 넘게 함께 말한 답 {fam['together']}편이 쌍의 편수와 맞지 않음")
    return out


def check_weekly(d):
    """주별 달라진 것을 build_data.py와 다른 길로 다시 센다: 쌍마다 답 표를 주별 날짜 모음으로 만들어 앞뒤 주를 견준다."""
    out, table = [], {}
    for s, p in d["pairs"].items():
        for r in p["rows"]:
            table.setdefault(s, []).append(r["week"])
    weeks = sorted({w for f in d["fields"].values() for w in f["weeks"]})
    if [w["week"] for w in d["weekly"]] != weeks[::-1]:
        return ["주별 표의 주가 자료의 주와 다름"]
    for w in d["weekly"]:
        k = weeks.index(w["week"])
        before = weeks[k - 1] if k else None
        got = {"first": set(), "again": set(), "left": set(), "moves": set(), "opened": set()}
        for s, at_weeks in table.items():
            now, was = at_weeks.count(w["week"]), at_weeks.count(before)
            begins = min(d["fields"][d["pairs"][s]["field"]]["weeks"]) == w["week"]
            kind = "moves" if now and was and now != was else "left" if was and not now else None if not now or was else "opened" if begins else "again" if min(at_weeks) < w["week"] else "first"
            if kind:
                got[kind].add(s)
        for kind, mine in got.items():
            if {x["slug"] if kind == "moves" else x for x in w[kind]} != mine or w["n_" + kind] != len(mine):
                out.append(f"{w['week']} {kind}: 자료 {w[kind]}, 다시 센 것 {sorted(mine)}")
        if w["changed"] != sum(len(v) for x, v in got.items() if x != "opened"):
            out.append(f"{w['week']} 달라진 쌍의 수가 다름")
        if {x["slug"]: x["n"] for x in w["pairs"]} != {s: x.count(w["week"]) for s, x in table.items() if w["week"] in x}:
            out.append(f"{w['week']} 함께 권한 쌍의 편수가 다름")
        if w["star"] and w["week"] not in table[w["star"]]:
            out.append(f"{w['week']} 이번 주의 형제가 그 주의 답에 없음")
    if d["weekly"][0]["count"] != d["now"]["count"] or date.fromisoformat(d["next"]["week"]) - date.fromisoformat(d["latest_week"]) != timedelta(days=7):
        out.append("이번 주 쌍의 수나 다음 측정 주가 맞지 않음")
    return out


def check_files(d):
    """새 소식(feed.xml)과 달력(week.ics)이 주별 표의 값을 그대로 담았는지."""
    feed, ics = (OUT / "feed.xml").read_text(encoding="utf-8"), (OUT / "week.ics").read_text(encoding="utf-8")
    out = [f"feed.xml에 {w['week']} 주가 없거나 수가 다름" for w in d["weekly"] if f"{w['week']} 측정 주: 함께 권한 형제 {w['count']}쌍, 달라진 쌍 {w['changed']}쌍" not in feed]
    if "DTSTART:" + d["next"]["update"].replace("-", "") not in ics or "RRULE:FREQ=WEEKLY;BYDAY=MO" not in ics:
        out.append("week.ics의 날짜가 다음 갱신일과 다름")
    return out


def check_letters(site):
    """제목 글꼴에 담지 않은 제목 글자. 화면은 깨지지 않고 그 글자만 기기 글꼴로 나오므로 알리기만 한다."""
    have = set((ROOT / "static" / "fonts" / "title.txt").read_text(encoding="utf-8"))
    return "".join(sorted({c for c in title_text(site) if c.isprintable()} - have))


def check_design(css, look=LOOK):
    """이 화면에 쓰지 않기로 한 꾸밈이 style.css에 없는지, 화면의 모양을 적은 글(site_pages.LOOK)이 실제 값과 같은지."""
    css, out = re.sub(r"/\*.*?\*/", "", css, flags=re.S), []
    rules = [("그라데이션", r"gradient\("), ("흐린 유리", r"backdrop-filter|filter:\s*blur"), ("한쪽 색 띠", r"border-(?:left|right|inline-start|inline-end):\s*(?:[3-9]|\d{2,})px|inset\s+-?(?:[2-9]|\d{2,})px\s+0"), ("같은 카드를 셋 넘게 늘어놓은 격자", r"repeat\([3-9],\s*(?:minmax|1fr)")]
    for what, pattern in rules:
        out += [f"{what}: {m.group()}" for m in re.finditer(pattern, css)]
    out += [f"둥근 모서리 {m[1]}" for m in re.finditer(r"border-radius:\s*([^;}]+)", css) if any(float(n) > 8 for n in re.findall(r"([\d.]+)px", m[1])) or "em" in m[1]]
    for m in re.finditer(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", css):
        h = m[1] if len(m[1]) == 6 else "".join(c * 2 for c in m[1])
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        if b > g + 40 and r > g + 25 and b > r * .8:
            out.append(f"보라색 {m.group()}")
    return out + [f"화면 모양 설명과 다른 값: {name}의 {want}" for name, _, wants in look for want in wants if want not in css]


def check_scan():
    """뒷면 번호 비추기(/scan/). 조각을 휴대폰이 찾는 길 그대로 따라가 등록 업소와 제품이 모두 나오는지 보고, 숫자와 크기를 다시 센다."""
    out, folder, facts = [], site_scan.made(), scan_facts()
    t, read = facts["totals"], lambda name: json.loads((folder / name).read_text(encoding="utf-8"))
    homes, numbers, items = site_scan.homes(), site_scan.read("numbers.json"), site_scan.read("items.json")
    linked = {s for v in homes.values() for s in v["ai"]}
    per = [len(build_scan.bundles(items["items"], v["ai"], h)) for h, v in homes.items() if v["ai"]]
    rec = join.recommended()
    again = {"registry_homes": len(homes), "registry": sum(v["n"] for v in homes.values()), "linked": len(items["items"]), "homes_ai": len(per), "homes_ai_2": sum(n > 1 for n in per)}
    out += [f"묶음에서 다시 센 {k} {n}, 적힌 값 {t[k]}" for k, n in again.items() if n != t[k]]
    if linked != set(items["items"]):
        out.append("이은 제품과 업소의 제품이 다름")
    if [x["ai"] for x in facts["top"]] != sorted((len(x) for x in rec.values()), reverse=True)[:len(facts["top"])]:
        out.append("가장 많이 모인 업소가 아님")
    quotes = {(a[0], a[1], a[2], join.tidy(a[3], a[5] if len(a) > 5 else "")) for x in items["items"].values() for a in x["asks"]} | {(s["q"], s["ai"], s["week"], s["text"]) for s in join.siblings()["says"]}
    seals = site_scan.read("quotes.json")
    out += [f"인용이 원문과 맞대 본 때와 다름: {k}" for k in sorted(set(items["items"]) | set(seals["items"])) if k not in items["items"] or build_scan.seal(items["items"][k]) != seals["items"].get(k)]
    if {f"{a[0]}/{a[2]}/{a[1]}" for x in items["items"].values() for a in x["asks"]} != set(seals["answers"]):
        out.append("인용한 답과 원문을 맞대 본 답이 다름")
    index, last, ids = read("i.json"), 0, []
    for g in index["d"].split(","):
        last += int(g, 36)
        ids.append(str(last))
    if ids != sorted(homes):
        out.append("색인의 업소번호가 묶음과 다름")
    where = [ids[i] for i in index["h"]]
    names = [(ids[int(a)], len(b), b) for a, b in (x.split("-") for x in index["n"].split(","))]
    pieces = {d: [read(f"{d}/{i}.json") for i in range(n)] for d, n in (("h", len(where)), ("n", len(names)))}
    from bisect import bisect_right
    for h, row in site_scan.every_name(numbers):
        got = pieces["h"][bisect_right(where, h) - 1].get(h)
        if not got or (got["n"], got["c"]) != (homes[h]["name"], homes[h]["n"]):
            out.append(f"업소 조각에서 {h}를 찾지 못함")
            continue
        tails = set()
        for r in filter(None, got["t"].split(",")):
            a, _, b = r.partition("-")
            tails |= {str(n) for n in range(int(a), int(b) + 1)} if b else {a}
        if tails != {x[0] for x in row}:
            out.append(f"{h}의 뒷번호가 묶음과 다름")
        out += [f"이름 조각에서 {h}{tail}를 찾지 못함" for tail, kind, name in row if pieces["n"][bisect_right(names, (h, len(tail), tail)) - 1].get(h, {}).get(tail) != f"{kind}:{name}"][:3]
        mine = got.get("m", [])
        if not set(homes[h]["ai"]) <= {s for m in mine for s, _ in m["s"]} or len(mine) != len(rec.get(h, [])):
            out.append(f"{h}의 AI가 권한 제품이 묶음과 다름")
        tied = [t for m in mine for t in {join.plain0(x[1]) for x in m["r"]}]
        if len(tied) != len(set(tied)):
            out.append(f"{h}의 한 등록 제품이 둘로 세어짐")
        out += [f"같은 답이 두 번 실림 {h} {m['n']}" for m in mine if len({(q[0], q[1], q[3]) for q in m["q"]}) != len(m["q"])]
        out += [f"자료에 없는 인용 {h} {m['n']}" for m in mine for q in m["q"] if (q[0], q[1], q[3], q[2]) not in quotes]
    out += check_same(pieces["h"], where) + check_sample()
    last = max(w for d in pieces["h"] for v in d.values() for m in v.get("m", []) for w in [q[3] for q in m["q"]] + m.get("c", [0])[1:])
    if f'"upto":"{last}"' not in (OUT / "scan" / "index.html").read_text(encoding="utf-8") or f'data-week="{last}"></div><div id="book"' not in (OUT / "note" / "index.html").read_text(encoding="utf-8"):
        out.append(f"비추기 쪽이나 수첩이 아는 주가 조각의 가장 최근 주 {last}와 다름")
    bars = sum(len(json.loads(p.read_text(encoding="utf-8"))) for p in (folder / "b").glob("*.json"))
    if bars != t["barcodes"]:
        out.append(f"바코드 조각 {bars}개, 묶음 {t['barcodes']}개")
    big = {d: max(p.stat().st_size for p in (folder / d).glob("*.json")) for d in "hnb"}
    most = (folder / "i.json").stat().st_size + 2 * big["h"] + 2 * big["n"] + max(big["b"], (folder / "k.json").stat().st_size)
    if len([p for p in (OUT / "scan").iterdir() if p.is_dir()]) != 1 or f'/scan/{folder.name}/i.json"' not in (OUT / "sw.js").read_text(encoding="utf-8") or f'"ver":"{folder.name}"' not in (OUT / "scan" / "index.html").read_text(encoding="utf-8") or f'data-ver="{folder.name}"' not in (OUT / "note" / "index.html").read_text(encoding="utf-8"):
        out.append("조각의 판 이름이 쪽, 수첩, 서비스 워커에서 서로 다름")
    short = [f.name for f in site_scan.VENDOR.glob("*LICENSE*") if not any((OUT / "vendor" / "tesseract" / n).is_file() for n in (f.name, f.name + ".txt"))]
    out += [f"읽는 도구의 라이선스 글이 빠짐: {n}" for n in short]
    if most > site_scan.ONCE:
        out.append(f"한 번 찾을 때 받는 양 {most:,}바이트가 {site_scan.ONCE:,}바이트를 넘음")
    code = (SRC / "scan.js").read_text(encoding="utf-8")
    out += [f"scan.js에 쓰지 않기로 한 말: {w}" for w in BANNED if w in code] + (["scan.js에 바깥 주소가 있음"] if "https://" in code else [])
    want = dict(line.split("  ")[::-1] for line in (site_scan.VENDOR / "SHA256SUMS").read_text(encoding="utf-8").splitlines())
    out += [f"읽는 도구 {n}가 받은 것과 다름" for n, sha in want.items() if hashlib.sha256((OUT / "vendor" / "tesseract" / n).read_bytes()).hexdigest() != sha]
    return out, most


def check_sample():
    """/scan/의 첫 HTML에 보기 결과가 글로 들어 있는지: 업소, 찾은 것, AI가 권한 제품 전부, 답과 측정 주, 링크, 지금 할 일. 값 칸에는 숫자를 미리 채워 두지 않는다."""
    html = (OUT / "scan" / "index.html").read_text(encoding="utf-8")
    page, h = Page(re.search(r'<section class="example".*?</section>', html, re.S)[0]), site_home.SHOWN
    text, got, f = flat("".join(page.text)), join.recommended()[h], join.finding(h)
    slug, ai, _, week = got[0]["q"][0]
    want = [join.homes()[h]["name"], f"AI가 권한 {len(got)}개는 상표가 {len(f['brands'])}가지입니다", *f["brands"], f"권한 답 {f['told']}편", f"적은 답은 {f['named']}편", *(x["names"][0][1] for x in got), ai, week, "지금 할 일", "100ml(100g)에 어느 쪽이 얼마 싼지"]
    out = [f"/scan/의 보기 결과에 없는 말: {w}" for w in want if flat(w) not in text]
    out += [f"/scan/의 보기 결과에 없는 링크: {w}" for w in (gr_q_url(slug), gr_entity_url(got[0]["names"][0][0])) if w not in page.links]
    filled = [p.relative_to(OUT).as_posix() for p in [OUT / "scan" / "index.html", *(OUT / "home").glob("*/index.html")] if re.search(r'<input data-n="[^>]* value=', p.read_text(encoding="utf-8"))]
    return out + [f"값 칸에 미리 채워 둔 숫자: {x}" for x in filled]


def check_same(chunks, where):
    """가족 쪽(/family/번호/)과 비추기 결과가 같은 번호를 두고 같은 말을 하는지. 가족 쪽에 'AI 답 N편'으로 적힌 제품은 결과의 AI가 권한 제품에 같은 편수와 같은 뒷번호로 있어야 하고, 결과의 가족 자료는 모두 가족 쪽에 있어야 한다."""
    from bisect import bisect_right
    d, out, homes = load(), [], site_scan.homes()
    for key, fam in d["families"].items():
        if not fam["number"] or key not in homes:
            continue
        got = chunks[bisect_right(where, key) - 1][key]
        found = {(m["n"], m["c"][0]): {join.plain0(x[1]) for x in m["r"] if len(x) == 2} for m in got.get("m", []) if "c" in m}
        page = unescape((OUT / "family" / key / "index.html").read_text(encoding="utf-8"))
        want = {(m["name"], m["n"]): {join.plain0(r["tail"]) for r in d["members"][m["id"]]["regs"] if r["no"] == key} for m in fam["members"] if m["n"]}
        if set(found) != set(want) or any(want[k] != found[k] for k in want):
            out.append(f"가족 쪽과 비추기 결과가 다름 {key}: {sorted(set(found) ^ set(want))}")
        out += [f"가족 쪽에 없는 제품 {key} {n}" for n, _ in found if n not in page]
        if not got.get("f"):
            out.append(f"비추기 결과에서 가족 쪽으로 가는 길이 없음 {key}")
    return out


def flat(text):
    """줄바꿈 없는 칸, 한 글자 ㈜처럼 화면에 옮기며 바뀌는 것을 한 꼴로."""
    return re.sub(r"\s+", " ", text.replace("\u00a0", " ").replace("㈜", "(주)")).strip()


def own_words(text, given):
    """화면 글에서 자료를 글자 그대로 옮긴 말(인용, 물음, 제품과 업소의 이름)을 뺀 것. 우리가 쓴 말만 남는다. 날짜 앞뒤에 끼는 빈칸은 견주지 않는다."""
    for x in sorted(filter(None, map(flat, given)), key=len, reverse=True):
        text = re.sub(r"\s*".join(map(re.escape, x.replace(" ", ""))), " ", text)
    return text


def given_of(h):
    """그 업소의 쪽에 옮겨 적는 말 전부와, 그 가운데 인용."""
    v, got = join.homes()[h], join.recommended()[h]
    quotes = {EMOJI_CUT.sub(" … ", flat(q[2])).strip() for x in got for q in x["q"] if q[2]}
    names = {v["name"], v["area"], *(n for x in got for _, n in x["names"]), *(n for x in got for n in x["regs"].values()), *(join.question(q[0]) for x in got for q in x["q"]), *(q[1] for x in got for q in x["q"])}
    names |= {i[0] for i in v["items"]} | {v[k][0] for k in ("old", "new") if k in v}
    return names, quotes


def told_of(h):
    """이 업소의 제품을 권한 답 (질문, AI, 주). 이름으로 맞춘 자료와 가족 자료를 겹치지 않게 모은다."""
    book, fam = join.items()["items"], join.siblings()["families"].get(h, {})
    return {(a[0], a[1], a[2]) for x in book.values() if any(r[2] == h for r in x["regs"]) for a in x["asks"]} | {tuple(a) for a in fam.get("told", [])}


def check_house(h, page, known):
    """업소 쪽 하나. site_home.py가 고른 것을 믿지 않고 묶음에서 다시 본다."""
    v, got, out = join.homes()[h], join.recommended()[h], []
    text = flat("".join(page.text))
    names, quotes = given_of(h)
    linked = {m[1] for m in (re.search(r"/(?:home|family)/(\d{11})/$", x) for x in page.links) if m}
    beside = {join.homes()[k]["name"] for k in linked if k in join.homes()} | {n for k in linked & set(join.recommended()) for x in join.recommended()[k] for _, n in x["names"]}
    shown = {flat(q).strip("“”") for q in page.quotes}
    if shown != quotes:
        out.append(f"인용이 자료와 다름: {sorted(shown ^ quotes)[0][:40]}")
    for x in got:
        slug, name = x["names"][0]
        if flat(name) not in text or gr_entity_url(slug) not in page.links:
            out.append(f"AI가 권한 제품이나 그 링크가 없음 {name}")
        for q, ai, _, week in x["q"]:
            if gr_q_url(q) not in page.links or re.sub(r"\s", "", f"“{flat(join.question(q))}”물음에{ai}({week}주측정)") not in re.sub(r"\s", "", text):
                out.append(f"물음, AI, 측정 주나 링크가 없음 {q} {ai} {week}")
    cells = {p for p, _ in page.cells}
    want = {f"scan.homes.{h}.n"} | ({f"scan.homes.{h}.ai"} if v["n"] > 1 else set()) | {f"scan.homes.{h}.said.{i}" for i, x in enumerate(got) if x["kin"]}
    find = join.finding(h)
    if find:  # 발견: 상표 수는 화면의 이름들에서, 답과 업소 이름은 두 자료에서 다시 센다
        want |= {f"scan.homes.{h}.found.{k}" for k in ("brands", "told", "named")}
        mine = {(a[0], a[1], a[3]) for x in got for a in x["q"]}
        if at(f"scan.homes.{h}.found.brands") != len(build_scan.brands([x["names"][0][1] for x in got])) or not mine <= {tuple(a) for a in told_of(h)} or at(f"scan.homes.{h}.found.told") != len(told_of(h)) or not find["named"] <= find["told"] or f"이 업소 이름({flat(find['call'])})" not in text or find["call"] not in v["name"]:
            out.append("발견 줄의 수나 업소 이름이 자료와 다름")
    if bool(find) != ("상표는 달라도, 등록 기록에는 같은 업소입니다" in text):
        out.append("발견 줄이 있어야 할 곳에 없거나, 상표가 하나인데 있음")
    if cells != want or at(f"scan.homes.{h}.n") != v["n"] or at(f"scan.homes.{h}.ai") != len(got) or [at(f"scan.homes.{h}.said.{i}") for i, x in enumerate(got) if x["kin"]] != [x["kin"][0] for x in got if x["kin"]]:
        out.append("수를 적은 자리가 다름")
    out += [f"없는 말: {w}" for w in ([site_home.TIED] if v["n"] > 1 else []) + [site_home.RANK, v["name"], h, "식품안전나라", "지금 할 일", site_home.NOW, "두 포장의 값과 양을 넣으면"] if flat(w) not in text]
    out += [f"없는 길: {w}" for w in (f"{BASE}/scan/#no={h}", f"{BASE}/scan/#shoot", f"{BASE}/home/") if w not in page.links]
    fam = load()["families"].get(h)
    if bool(fam and fam["number"]) != (f"{BASE}/family/{h}/" in page.links):
        out.append("가족 쪽으로 가는 길이 맞지 않음")
    regs = {flat(i[0]) for i in v["items"] if i[1].startswith(h) and not i[4]}
    out += [f"한 지붕의 제품이 아님 {n}" for n, _ in site_home.others(h) if flat(n) not in regs]
    own = own_words(flat("".join(page.free)), names | quotes | beside)
    facts = {h, *linked, *(v[k][1][:4] for k in ("old", "new") if k in v)}
    for no in re.findall(r"\b\d{11}\b", own):  # 쪽이 없는 다른 업소의 번호도 이 이름의 등록에서 온 것이라야 한다
        if no in {o for x in got for o in site_home.elsewhere(h, x)}:
            facts.add(no)
    out += check_free(Page(f"<p>{escape(own)}</p>"), known | facts)
    return out + [f"쓰지 않기로 한 말: {w}" for w in BANNED if w in own or w != "소문" and w in text + page.title + page.metas.get("description", "")]


def check_house_list(pages, known, release):
    """쪽이 있어야 할 업소가 폴더, 목록, sitemap에 빠짐없이 있는지. 목록의 글도 자료와 맞댄다."""
    rec, book = set(join.recommended()), pages["home/index.html"]
    out = [f"쪽과 업소가 다름 {k}" for k in sorted(rec ^ {n.split("/")[1] for n in pages if re.fullmatch(r"home/\d{11}/index\.html", n)})]
    out += [f"목록과 업소가 다름 {k}" for k in sorted(rec ^ {m[1] for m in (re.search(r"/home/(\d{11})/$", x) for x in book.links) if m})]
    if at("scan.houses") != len(rec):
        out.append("업소의 수가 다름")
    given = {x for h in rec for x in (*given_of(h)[0], *given_of(h)[1])}
    own = own_words(flat("".join(book.free)), given)
    out += check_free(Page(f"<p>{escape(own)}</p>"), known) + [f"목록에 쓰지 않기로 한 말: {w}" for w in BANNED if w in own or w != "소문" and w in flat("".join(book.text))]
    if release:
        listed = re.findall(r"<loc>([^<]+)</loc>", (OUT / "sitemap.xml").read_text(encoding="utf-8"))
        out += [f"sitemap에 없는 쪽 {h}" for h in sorted(rec) if f"{os.environ.get('SITE_URL', '').rstrip('/')}/home/{h}/" not in listed]
    return out


def check_readme(pages, needs):
    """README의 쪽 수와 주소 수가 만든 사이트와 같은지."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    n = lambda folder: sum(bool(re.fullmatch(folder + r"/[^/]+/index\.html", x)) for x in pages)
    made = sum(x.endswith("index.html") for x in pages)
    want = [f"site/에 {made}쪽을", f"`sitemap.xml`에 {made - 1}개 주소", f"업소 {n('home')}개:", f"쌍 {n('pair')}개:", f"분야 {n('f')}개:", f"질문 {n('q')}개:", f"만든 곳 {n('family')}개:", f"수와 인용 {needs:,}곳"]
    return [f"README에 없거나 다른 수: {w}" for w in want if w not in text]


def known_numbers(*texts):
    return {n.replace(",", "") for t in texts for n in NUM.findall(t)}


def check_free(page, known):
    """data-f 칸 밖에 적힌 숫자가 자료나 까닭을 적은 목록에 있는지."""
    free = "".join(page.free)
    counts = [m.group() for m in re.finditer(r"\d[\d,]*(?:편|쌍|종(?!근)|가지|주 동안)", free)]  # 센 값은 반드시 data-f 칸에 있어야 한다
    return [f"근거 없는 숫자 {n}" for n in sorted(known_numbers(free) - known)] + [f"자료에서 오지 않은 센 값 {c}" for c in counts]


def check_verified(verified, latest, look):
    """따로 센 값과 맞댄다. look(자리)가 자료의 값을 돌려준다. 규칙은 셋이다.

    1. 최근 측정 주가 검산한 때와 같으면 모든 값이 글자 그대로 같아야 한다.
    2. 새 주가 들어온 뒤에는, 쌓이는 값(답 수, 함께 권한 답, 주 수 …)이 검산한 때보다 줄지 않아야 한다.
    3. 새 주가 들어온 뒤의 이번 주 값(….now)은 주마다 달라진다. 지난 값과 견주지 않고, 그 쌍의 답 표에서 최근 주를 다시 센 수와 같은지 본다.
    """
    if latest < verified["latest_week"]:
        return [f"자료가 검산한 때보다 오래됨: 자료 {latest}, 검증 {verified['latest_week']}"]
    same, out = latest == verified["latest_week"], []
    for path, want in verified["values"].items():
        got = look(path)
        if same:
            if got != want:
                out.append(f"따로 센 값과 다름 {path}: 자료 {got}, 검증 {want}")
        elif path.endswith(".now"):
            rows = sum(r["week"] == latest for r in look(path.removesuffix("now") + "rows"))
            if got != rows:
                out.append(f"이번 주 값이 답 표와 다름 {path}: 자료 {got}, 표 {rows}")
        elif got < want:
            out.append(f"쌓이는 값이 줄었음 {path}: 자료 {got}, 검증 {want}")
    return out


def check_evidence(d, verified):
    """대표 숫자에 약한 근거가 섞이지 않았는지, 번호와 업소가 따로 확인한 것과 같은지."""
    out = []
    pending = {x["names"] for x in d["pending"]}
    for p in d["pairs"].values():
        number = d["fields"][p["field"]]["rule"] == "number"
        for s in "ab":
            r = p["reg_" + s]
            if number and (r["level"] not in ("direct", "label") or len(r["no"]) != 11):
                out.append(f"{p['slug']}: 번호를 직접 확인하지 않은 기록 {r['label']} ({r['level']})")
            if number and verified["numbers"].get(r["no"]) != r["maker"]:
                out.append(f"{p['slug']}: {r['no']}의 업소 {r['maker']}가 검증 기록과 다름")
            if not number and r["level"] != "retail":
                out.append(f"{p['slug']}: 화장품인데 근거가 상품고시가 아님")
        a, b = (d["members"][p[s]]["name"] for s in "ab")
        if any(a in n and b in n for n in pending):
            out.append(f"{p['slug']}: 확인 중인 쌍이 섞임")
        if len(p["rows"]) != p["both"]:
            out.append(f"{p['slug']}: 함께 권한 답 표와 수가 다름")
    for f in d["fields"].values():
        rows = {(r["q"], r["week"], r["ai"]) for s in f["pairs"] for r in d["pairs"][s]["rows"]}
        if len(rows) != f["sib"]:
            out.append(f"{f['name']}: 쌍의 답을 겹치지 않게 모으면 {len(rows)}편인데 대표 숫자는 {f['sib']}편")
    return out


def check_first(d, html):
    """첫 화면에 거는 쌍들: 한 답 안의 두 줄이고, 두 제품 이름이 조회 기록과 같고, 맛 이름이 같은 다른 번호가 있으면 그 번호까지 화면에 적혀 있으며, 한 줄 소개가 인용에서 나왔는지. 등록 기록만 본 쌍에는 단서가 있는지."""
    out = []
    regs = json.loads((ROOT / "data" / "foods" / "records.json").read_text(encoding="utf-8"))["rows"]
    lines = {m["id"]: m for m in json.loads((ROOT / "data" / "makers.json").read_text(encoding="utf-8"))["members"]}
    for i in ("coffee", "protein", "coin"):
        p = lead(d["fields"][i])
        out += [] if p["one_answer"] else [f"첫 화면 쌍 {p['slug']}이 한 답에서 나오지 않음"]
        block = re.search(r'<section class="stage" data-pair="' + re.escape(p["slug"]) + r'".*?</section>', html, re.S)
        shown = re.sub(r"<[^>]+>", "", block[0]) if block else ""
        for s in "ab":
            r, m = p["reg_" + s], lines[p[s]]
            same = {(x["no"], x["tail"]) for x in regs if flavor(m, x["name"]) == flavor(m, r["reg_name"])}  # 띄어쓰기와 줄 이름을 떼고 견준다
            if (r["no"], r["tail"]) not in same:
                out.append(f"첫 화면 제품 {r['reg_name']}의 조회 기록이 없음")
            out += [f"첫 화면 제품 {r['reg_name']}과 맛 이름이 같은 다른 번호 {no} {tail}가 화면에 없음" for no, tail in sorted(same) if no != r["no"] and f"{no} {tail}" not in shown]
        if d["fields"][i].get("judged") and not all(x in shown for x in ("실제 제조원은 제품 뒷면에서 확인하세요", "맛과 배합은 저마다 다릅니다", "실물")):
            out.append(f"등록 기록으로만 견준 {p['slug']}에 단서가 없음")
    for q in d["pairs"].values():
        said = re.sub(r"\s+", " ", q["quote_a"]["text"] + " " + q["quote_b"]["text"])
        out += [f"인용에 없는 한 줄 소개 {q['slug']}: {x}" for x in re.findall(r"“([^”]+)”", q["hook"]) + re.findall(r"\d[\d,]*원", q["hook"]) if x not in said]
    return out


def registered():
    """우리 자료에 있는 등록 번호 전부: {(앞 11자리, 뒤 번호): 그 제품의 상표}. AI 추천 제품과 잇지 못한 등록은 빈 상표."""
    read = lambda f: json.loads((ROOT / "data" / f).read_text(encoding="utf-8"))
    out = {(r["no"], r["tail"].lstrip("0")): "" for r in read("foods/records.json")["rows"]}
    out |= {(p["no"], p["tail"].lstrip("0")): p["brand"] for p in read("htfs/products.json")["products"]}
    return out | {(r["no"], r["tail"].lstrip("0")): m["brand"] for m in read("makers.json")["members"] for r in m["regs"] if r["no"]}


def check_says(d, nos):
    """맞대기 화면이 번호마다 붙이는 AI 문장의 상표가, 그 번호로 등록된 제품의 상표와 같은지. 등록된 모든 번호를 하나씩 넣어 본다(app.js saysFor와 같은 규칙)."""
    out, regs = [], registered()
    brand = {}
    for m in d["members"].values():
        brand.setdefault(m["name"], m["brand"])
    linked = {(r["no"], r["tail"]) for m in d["members"].values() for r in m["regs"] if r["no"]}
    for (no, tail), own in regs.items():
        got = [s for s in nos.get(no, {}).get("says", []) if tail in s["tails"]]
        out += [f"{no}-{tail}({own or '이름만 아는 등록'})에 다른 상표 {s['name']}의 소개가 붙음" for s in got if brand[s["name"]] != own]
        if (no, tail) in linked and not got:
            out.append(f"{no}-{tail}({own})에 소개 문장이 없음")
    for no, x in nos.items():  # 앞 11자리만 넣었을 때 상표별로 보이는 것
        here = {b for (n, _), b in regs.items() if n == no}
        out += [f"{no}에 올라 있지 않은 상표 {s['name']}의 소개가 붙음" for s in x["says"] if brand[s["name"]] not in here]
        out += [f"{no}: 등록 기록에 없는 뒤 번호 {t}에 {s['name']}의 소개가 붙음" for s in x["says"] for t in s["tails"] if (no, t) not in regs]
    return out


TASTE = {  # 맛을 가르는 말. build_data.py의 표를 가져다 쓰지 않고 따로 적어, 한쪽에서 빠뜨리면 드러나게 한다
    "coin": ("멸치디포리", "멸치다시마", "다시마표고", "야채", "한우", "사골", "황태", "바지락", "해물", "꽃게"),
    "protein": ("바닐라", "모카", "초코", "바나나", "고소한맛", "커피", "카라멜", "밀크쉐이크"),
    "coffee": ("바닐라라떼", "돌체라떼", "카페라떼", "강릉커피라떼", "모카", "너티", "볼드", "마일드", "아인슈페너"),
}


def taste_gap(field, text, reg):
    """인용이 말한 맛 가운데 등록 이름에 있는 것이 하나도 없으면 그 맛들."""
    bare = lambda x: re.sub(r"[\s·]", "", x).replace("초콜릿", "초코").replace("모두의야채육수", "").replace("고소한맛입니다", "")  # 상품 이름과 느낌을 말한 것은 맛 이름이 아니다
    said = [t for t in TASTE[field] if t in bare(text)]
    return said if said and not any(t in bare(reg) for t in said) else []


def check_play(d, html):
    """놀이: 번호를 조회 화면이나 실물 포장에서 확인한 것만 있는지, 그 주까지 AI가 권한 것인지, 문장이 그 제품을 말하고 고른 주보다 뒤에 나온 것이 아닌지, 분야와 주마다 형제가 있는지, 화면이 자료와 같은지. build_data.py가 고른 결과를 믿지 않고 makers.json, play.json, 답 원문에서 다시 본다."""
    out, t = [], d["play"]
    lines = {m["id"]: m for m in json.loads((ROOT / "data" / "makers.json").read_text(encoding="utf-8"))["members"]}
    rules = {(x["field"], it["label"]): (x["q"], it) for x in json.loads((ROOT / "data" / "play.json").read_text(encoding="utf-8"))["decks"] for it in x["items"]}
    raw = {x["q"]: load_answers(x["q"]) for x in t["decks"]} if RESULTS.is_dir() else {}
    seen_as = {"direct": "조회 화면에서 확인", "label": "실물 포장에서 확인"}
    placed = {x["card"] for deck in t["decks"] for b in deck["boards"] for x in b["cards"]}
    for i, c in enumerate(t["cards"]):
        r = next((r for r in lines[c["member"]]["regs"] if (r["no"], r["tail"], r["maker"]) == (c["no"], c["tail"], c["maker"])), None)
        if not r or r["level"] not in seen_as or r["level"] != c["level"] or not r.get("count", True) or r["level"] == "direct" and not r["source"] or lines[c["member"]]["brand"] != c["brand"] or c["other"] != ("다른 번호로도 올라 있습니다" in c["care"]) or (r.get("elsewhere") or r.get("note", "").startswith("등록 이름에는")) and not c["care"]:
            out.append(f"번호를 직접 확인하지 않은 카드 {c['label']} {c['no']}-{c['tail']}")
        q, rule = rules.get((c["field"], c["label"]), ("", {"on": {}, "word": "$^"}))
        if rule["on"].get(c["no"]) != c["tail"]:
            out.append(f"play.json에 없는 카드 {c['label']} {c['no']}")
        for s in c["says"]:
            if not re.search(rule["word"], s["text"]):
                out.append(f"그 제품을 말하지 않는 AI 문장 {c['label']}: {s['text']}")
            gap = taste_gap(c["field"], s["text"], c["reg"])
            if gap and not (s["note"].endswith(f"번호를 본 등록 이름은 {c['reg']}입니다.") and all(t in s["note"] for t in gap)):
                out.append(f"AI가 말한 맛과 등록 이름의 맛이 다른데 단서가 없음 {c['label']}: {s['text']} / {c['reg']}")
            if re.search(r"(?:하고|이고|좋고|없고|맞고|으며|이며|하며|내며|있으며|나서|살려|[가-힣]으로)$", s["text"]):
                out.append(f"말이 끝나지 않은 AI 문장 {c['label']}: {s['text']}")
            if raw and not any(s["text"] in plain(a["body"]) for a in raw[q] if (a["week"], a["ai"]) == (s["week"], s["ai"])):
                out.append(f"원문에 없는 AI 문장 {c['label']}: {s['text']}")
        card = re.search(rf'<li class="cupcard" id="card-{i}".*?</li>', html, re.S)
        s = c["says"][-1]
        if card and not all(escape(x) in unescape_quotes(re.sub(r"<[^>]+>", "", card[0])) for x in (c["label"], c["no"], c["maker"], c["reg"], seen_as.get(c["level"], "?"), c["checked"], s["text"], s["ai"], s["week"], s["note"], c["care"])):
            out.append(f"카드 {i}의 화면이 자료와 다름")
        if not card and i in placed:
            out.append(f"놓인 카드 {i}의 설명이 화면에 없음")
    for deck in t["decks"]:
        weeks, name = d["fields"][deck["field"]]["weeks"], deck["name"]
        if [b["week"] for b in deck["boards"]] != sorted({b["week"] for b in deck["boards"]}, reverse=True) or not deck["boards"] or deck["boards"][0]["week"] != max(weeks):
            out.append(f"{name}: 주가 최근 측정 주부터 차례로 있지 않음")
        for b in deck["boards"]:
            cards = [t["cards"][x["card"]] for x in b["cards"]]
            kinds, named = {c["label"] for c in cards}, {t["cards"][x["card"]]["label"] for x in b["cards"] if x["last"] == b["week"]}
            if len({x["card"] for x in b["cards"]}) != len(cards) or (b["n"], b["kinds"], b["named"], b["before"]) != (len(cards), len(kinds), len(named), len(kinds - named)):
                out.append(f"{name} {b['week']}: 카드 수나 제품 수가 맞지 않음")
            groups = {}
            for c in cards:
                groups.setdefault(c["no"], set()).add(c["brand"])
            if sum(len(g) > 1 for g in groups.values()) != b["numbers"] or not b["numbers"]:
                out.append(f"{name} {b['week']}: 형제가 될 카드가 없거나 번호 수가 다름")
            for x, c in zip(b["cards"], cards):
                if c["field"] != deck["field"] or x["last"] > b["week"] or x["last"] not in weeks:
                    out.append(f"{name} {b['week']}: 그 뒤에 권한 카드 {c['label']}")
                elif raw and not any(re.search(lines[c["member"]].get("named", lines[c["member"]]["entity"]), e["name"]) for a in raw[deck["q"]] if a["week"] == x["last"] for e in a["ents"]):
                    out.append(f"{x['last']} 주의 답에 없는 상표 {c['label']}")
                if c["says"][x["say"]]["week"] > b["week"] or any(c["says"][x["say"]]["week"] < s["week"] <= b["week"] for s in c["says"]):
                    out.append(f"{name} {b['week']}: 그 주보다 뒤에 나왔거나 가장 최근이 아닌 AI 문장 {c['label']}")
    shown = json.loads(re.search(r'<script type="application/json" id="play">(.*?)</script>', html, re.S)[1])
    same = lambda a, b: all(a[k] == b[k] for k in ("field", "member", "brand", "label", "reg", "no", "tail", "maker", "care", "other")) and a["says"] == [{k: s[k] for k in ("week", "ai", "text", "note") if s[k]} for s in b["says"]]
    if {int(i) for i in shown["cards"]} != placed or not all(same(c, t["cards"][int(i)]) for i, c in shown["cards"].items()) or [(x["field"], x["boards"]) for x in shown["decks"]] != [(x["field"], [{k: b[k] for k in ("week", "cards", "n", "kinds", "named", "before")} for b in x["boards"]]) for x in t["decks"]]:
        out.append("화면에 든 놀이가 자료와 다름")
    b, pack = t["decks"][0]["boards"][0], t["decks"][0]["pack"]  # 스크립트가 돌기 전에 보이는 수
    when = re.sub(r"<[^>]+>", "", re.search(r'<p class="when">(.*?)</p>', html, re.S)[1])
    want = f"AI가 권한 제품 {b['kinds']}가지번호마다 하나씩 {pack} {b['n']}개{b['week']} 주에 {b['named']}가지" + (f", 앞선 주에 {b['before']}가지" if b["before"] else "")
    if when != want:
        out.append(f"첫 화면의 수가 자료와 다름: {when}")
    return out


def unescape_quotes(text):
    """화면은 따옴표를 그대로 두기도 하고 바꾸기도 한다. 견줄 때는 한 꼴로."""
    return escape(unescape(text))


def kin_of(html):
    """쪽 안에 들어 있는 번호표."""
    return json.loads(re.search(r'<script type="application/json" id="kin">(.*?)</script>', html, re.S)[1])


def check_quotes(d):
    """인용과 AI가 말한 이름이 그 주, 그 AI의 답 원문에 글자 그대로 있는지."""
    out, n = [], 0
    for s in d["says"]:
        n += 1
        if not any(s["text"] in plain(x["body"]) for x in load_answers(s["q"]) if (x["week"], x["ai"]) == (s["week"], s["ai"])):
            out.append(f"원문에 없는 추천 문장 {s['name']}: {s['text']}")
    for p in d["pairs"].values():
        for s in "ab":
            q = p["quote_" + s]
            body = next((plain(x["body"]) for x in load_answers(q["q"]) if (x["week"], x["ai"]) == (q["week"], q["ai"])), "")
            for t in (q["text"], p["said_" + s]):
                n += 1
                if t not in body:
                    out.append(f"원문에 없는 인용 {p['slug']}: {t}")
        for r in p["rows"]:
            ents = next((x["ents"] for x in load_answers(r["q"]) if (x["week"], x["ai"]) == (r["week"], r["ai"])), [])
            for s in "ab":
                n += 1
                if not any(x["name"] == r[s]["name"] and x["rank"] == r[s]["rank"] for x in ents):
                    out.append(f"원문에 없는 추천 항목 {p['slug']} {r['week']} {r['ai']}: {r[s]['name']}")
    return out, n


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    release = "--release" in sys.argv
    d, bad = load(), []
    verified = json.loads((ROOT / "data" / "verified.json").read_text(encoding="utf-8"))
    facts = json.loads((ROOT / "data" / "screen_facts.json").read_text(encoding="utf-8"))["facts"]
    known = known_numbers((ROOT / "data" / "siblings.json").read_text(encoding="utf-8"), json.dumps(d["totals"])) | set(facts)
    known |= {n for w in d["fields"]["coin"]["weeks"] for n in (str(int(w[5:7])), str(int(w[8:])))}
    css = (ROOT / "src" / "style.css").read_text(encoding="utf-8")
    sizes = known_numbers(css, (ROOT / "data" / "screen_sizes.json").read_text(encoding="utf-8")) | {f"{float(x) * 16:g}" for x in re.findall(r"([\d.]+)rem", css)}  # /about/의 화면 크기는 style.css와 잰 값에서
    for part in list(known):  # 날짜 2026-12-24는 2026, 12, 24로도 읽힌다
        known.add(part.lstrip("0") or "0")
    bad += [("자료", x) for x in check_verified(verified, d["latest_week"], at) + check_evidence(d, verified) + check_first(d, (OUT / "index.html").read_text(encoding="utf-8")) + check_says(d, kin_of((OUT / "check" / "index.html").read_text(encoding="utf-8"))["nos"]) + check_counts(d) + check_weekly(d) + check_files(d) + check_play(d, (OUT / "play" / "index.html").read_text(encoding="utf-8"))]
    bad += [("모양", x) for x in check_design(css) + check_design((ROOT / "src" / "scan.css").read_text(encoding="utf-8"), ())]
    scanned, most = check_scan()
    bad += [("비추기", x) for x in scanned]
    scan_known = known | known_numbers(json.dumps({k: v for k, v in scan_facts().items() if k != "homes"}, ensure_ascii=False))  # 업소마다의 수는 그 업소의 쪽에서만 본다
    texts = {q["text"] for p in d["pairs"].values() for q in (p["quote_a"], p["quote_b"])}
    cup_says = {s["text"] for c in d["play"]["cards"] for s in c["says"]}  # 놀이 쪽에만 있는 인용. 제품마다 맞는 문장인지는 check_play가 본다
    checked = 0
    if RESULTS.is_dir():
        out, checked = check_quotes(d)
        bad += [("인용", x) for x in out]
    pages = {p.relative_to(OUT).as_posix(): Page(p.read_text(encoding="utf-8")) for p in sorted(OUT.rglob("*.html"))}
    cells, links, titles, descs = 0, 0, {}, {}
    reals = {r["front"]: (r["no"], r["tail"]) for r in d["real"]}
    for name, pg in pages.items():
        say = lambda x, name=name: bad.append((name, x))
        text = re.sub(r"\s+", " ", "".join(pg.text).replace("\u00a0", " "))
        cells += len(pg.cells)
        house = name.startswith("home/")  # 업소마다의 쪽과 목록. 숫자, 인용, 금지어를 check_house와 check_house_list가 묶음과 맞댄다
        for x in check_house(name.split("/")[1], pg, scan_known) if house and name != "home/index.html" else []:
            say(x)
        for x in check_cells(pg) + ([] if house else check_free(pg, known | sizes if name == "about/index.html" else scan_known if name in ("scan/index.html", "index.html") else known)) + check_links(pg) + check_blanks(pg) + check_msgs(pg, known):
            say(x)
        desc = pg.metas.get("description", "")
        body = known_numbers(text)
        for n in known_numbers(pg.title, desc) - body:
            say(f"제목이나 설명의 숫자 {n}가 본문에 없음")
        for store, value, what in ((titles, pg.title, "제목"), (descs, desc, "설명")):
            if not value:
                say(f"{what} 없음")
            elif value in store:
                say(f"{what}이 {store[value]}와 같음")
            store[value] = name
        if pg.metas.get("og:title") != pg.title or pg.metas.get("og:description") != desc:
            say("공유용 제목이나 설명이 다름")
        og = pg.metas.get("og:image", "")
        if not (OUT / unquote(og[og.find("/og/") + 1:])).is_file():
            say(f"공유 그림 없음 {og}")
        if release and not (og.startswith("https://") and pg.metas.get("canonical", "").startswith("https://")):
            say("배포 주소가 들어가지 않음")
        if pg.metas.get("og:image", "").endswith("/family.png"):
            say("쪽마다 다른 공유 그림이 아님")
        for q in [] if house else pg.quotes:
            if q.strip().strip("“”") not in (texts | cup_says if name == "play/index.html" else texts):
                say(f"자료에 없는 인용 {q[:30]}")
        for slug, file in pg.photos:
            p = d["pairs"][slug]
            if reals.get(file) not in [(p[r]["no"], p[r]["tail"]) for r in ("reg_a", "reg_b")]:
                say(f"사진 {file}이 견준 제품이 아님")
        for im in pg.images:
            if not im.get("alt") or not im.get("width"):
                say(f"사진 설명이나 크기 없음 {im['src']}")
        if "출처: GenRank.com" not in text:
            say("“출처: GenRank.com” 표기가 없음")
        if HONEST not in text:
            say("같은 제품이 아니라는 말이 없음")
        if not any(h.startswith("https://www.genrank.com") for h in pg.links):
            say("GenRank 링크 없음")
        for w in BANNED:
            if w in text + pg.title + desc and not house:
                say(f"쓰지 않기로 한 말: {w}")
        if EMOJI.search(text):
            say(f"이모지 {EMOJI.search(text).group()}")
        for h in pg.links:
            links += 1
            if h.startswith("http"):
                shops = {r["source"] for m in d["members"].values() for r in m["regs"]}
                if not h.startswith(OUTSIDE) and h not in shops and not (os.environ.get("SITE_URL") and h.startswith(os.environ["SITE_URL"])):
                    say(f"모르는 바깥 주소 {h}")
                continue
            path, frag = urldefrag(h)
            path = unquote(path).split("?")[0]
            if path and not path.startswith(BASE + "/"):
                say(f"BASE가 빠진 주소 {h}")
                continue
            rel = path[len(BASE) + 1:] if path else name
            target = rel + "index.html" if rel == "" or rel.endswith("/") else rel
            if not (OUT / target).is_file():
                say(f"끊긴 주소 {h}")
            elif target == "check/index.html" and re.fullmatch(r"a=\d{11}", frag):  # 맞대기 화면에 번호를 건네는 주소. # 뒤라서 서버로 가지 않는다
                if frag[2:] not in d["families"]:
                    say(f"자료에 없는 번호를 건넴 {h}")
            elif target == "scan/index.html" and re.fullmatch(r"no=\d{11}", frag):
                if frag[3:] not in site_scan.homes():
                    say(f"자료에 없는 번호를 건넴 {h}")
            elif target == "scan/index.html" and frag in ("shoot", "try", "type"):  # 열자마자 카메라, 보기 제품, 번호 넣기(scan.js의 byHash)
                pass
            elif frag and frag not in pages[target].ids:
                say(f"없는 자리 {h}")
    bad += [("업소 쪽", x) for x in check_house_list(pages, scan_known, release)]
    for p in OUT.rglob("*"):
        if p.suffix in (".html", ".js", ".json", ".css", ".txt", ".xml", ".ics") and "vendor" not in p.parts:  # 남이 만든 읽는 도구는 check_scan이 sha256으로 본다
            m = SECRET.search(p.read_text(encoding="utf-8"))
            if m:
                bad.append((p.name, f"키로 보이는 글 {m.group()[:6]}…"))
    for p in [*(OUT / "photos").glob("*"), *(OUT / "scan").glob("*.webp")]:
        raw = p.read_bytes()
        if max(webp_size(p)) > 1200 or b"EXIF" in raw[:400] or b"Exif" in raw:
            bad.append((p.name, "사진이 크거나 촬영 정보가 남아 있음"))
    if d["latest_week"] == verified["latest_week"]:  # 주간 갱신이 새 주를 받으면 README의 수는 사람이 고칠 때까지 앞 주의 것이다
        bad += [("README", x) for x in check_readme(pages, sum(len(p.need) for p in pages.values()))]
    for where, what in bad:
        print(f"- {where}: {what}")
    if check_letters(OUT):
        print(f"알림: 제목 글꼴에 없는 글자 {check_letters(OUT)} (make_font.py를 다시 돌리면 담긴다)")
    print(f"쪽 {len(pages)}개, 자료와 맞댄 숫자 {cells}개, GenRank 링크를 확인한 자리 {sum(len(p.need) for p in pages.values())}개, 링크 {links}개, 따로 센 값 {len(verified['values'])}개, 비추기 한 번에 받는 양 {most:,}바이트까지, 원문과 맞댄 인용과 항목 {checked}개" + ("" if checked else "(원문이 없어 건너뜀)") + f": 문제 {len(bad)}개")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
