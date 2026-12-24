"""만든 사이트(site/)를 검사한다. 문제가 하나라도 있으면 1로 끝나고, 주간 갱신은 거기서 멈춘다.

화면 글 ↔ data ↔ 따로 센 값(data/verified.json) ↔ AI 답 원문을 차례로 맞댄다.
1 숫자: data-f 칸은 적힌 자리의 값과 같은가. 그 밖의 숫자는 자료 파일이나 screen_facts.json에 있는가. 제목과 설명의 숫자는 그 쪽 본문에 있는가
2 인용: 화면의 인용은 자료의 인용과, 자료의 인용은 AI 답 원문과 글자 그대로 같은가(원문이 있을 때)
3 근거: 대표 숫자의 쌍이 모두 직접 조회했거나 실물로 본 번호인가. 확인 중인 것이 섞이지 않았는가. 사진과 등록 기록이 같은 제품인가
4 쪽: 제목, 설명, 공유 그림, 안쪽 링크와 #자리, 출처 표기, 금지어, 이모지, 키 모양
"""
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_data import RESULTS, flavor, load_answers, plain  # noqa: E402
from site_core import BASE, HONEST, OUT, ROOT, at, load, webp_size  # noqa: E402

BANNED = ["AI 기반", "한눈에", "인사이트", "스마트한", "AI가 틀렸", "AI가 속였", "속았", "싸구려", "꼼수", "바가지", "들통", "폭로", "판매 1위", "품질 1위", "정반대", "소문", "둔갑", "들켰", "들킨", "숨겼", "몰래", "처음 나타난 쌍", "만든 곳이 같은 두 제품"]
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")
SECRET = re.compile(r"serviceKey=|Bearer [A-Za-z0-9]|gr_(?:live|test)_|[A-Za-z0-9+/]{60,}={0,2}|\b[0-9a-f]{64}\b")
OUTSIDE = ("https://www.genrank.com", "https://www.foodsafetykorea.go.kr/", "https://www.data.go.kr/")
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
VOID = {"meta", "link", "br", "img", "input", "hr", "path", "rect", "circle", "ellipse"}


class Page(HTMLParser):
    """한 쪽에서 글, data-f 칸, 링크, id, 인용, 사진을 뽑는다."""

    def __init__(self, html):
        super().__init__()
        self.stack, self.text, self.free, self.cells, self.links, self.ids, self.metas = [], [], [], [], [], set(), {}
        self.quotes, self.photos, self.images, self.title, self.pair = [], [], [], "", ""
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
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
            if any("front" in c for _, c, _ in self.stack):
                self.photos.append((self.pair, a["src"].rsplit("/", 1)[-1]))
        if "data-f" in a:
            self.cells.append([a["data-f"], ""])
        if tag == "blockquote":
            self.quotes.append("")
        if tag not in VOID:
            self.stack.append((tag, a.get("class") or "", "data-f" in a))
            if tag not in ("a", "b", "span", "i"):
                self.text.append(" ")
                self.free.append(" ")

    def handle_endtag(self, tag):
        while self.stack:
            if self.stack.pop()[0] == tag:
                break

    def handle_data(self, data):
        tags = [t for t, _, _ in self.stack]
        if "title" in tags:
            self.title += data
        if {"script", "style", "title"} & set(tags):
            return
        self.text.append(data)
        if any(f for _, _, f in self.stack):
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
    """첫 화면 쌍: 한 답 안의 두 줄이고, 두 제품 이름이 조회 기록과 같고, 맛 이름이 같은 다른 번호가 있으면 그 번호까지 화면에 적혀 있으며, 한 줄 소개가 인용에서 나왔는지."""
    p = next(x for x in d["pairs"].values() if (x["a"], x["b"]) == ("yondu", "haetong"))
    out = [] if p["one_answer"] else ["첫 화면 쌍이 한 답에서 나오지 않음"]
    regs = json.loads((ROOT / "data" / "foods" / "records.json").read_text(encoding="utf-8"))["rows"]
    lines = {m["id"]: m for m in json.loads((ROOT / "data" / "makers.json").read_text(encoding="utf-8"))["members"]}
    for s in "ab":
        r, m = p["reg_" + s], lines[p[s]]
        same = {(x["no"], x["tail"]) for x in regs if flavor(m, x["name"]) == flavor(m, r["reg_name"])}  # 띄어쓰기와 줄 이름을 떼고 견준다
        if (r["no"], r["tail"]) not in same:
            out.append(f"첫 화면 제품 {r['reg_name']}의 조회 기록이 없음")
        block = re.search(r'<section class="stage" data-pair="' + re.escape(p["slug"]) + r'".*?</section>', html, re.S)
        shown = re.sub(r"<[^>]+>", "", block[0]) if block else ""
        out += [f"첫 화면 제품 {r['reg_name']}과 맛 이름이 같은 다른 번호 {no} {tail}가 화면에 없음" for no, tail in sorted(same) if no != r["no"] and f"{no} {tail}" not in shown]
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
    for part in list(known):  # 날짜 2026-12-24는 2026, 12, 24로도 읽힌다
        known.add(part.lstrip("0") or "0")
    bad += [("자료", x) for x in check_verified(verified, d["latest_week"], at) + check_evidence(d, verified) + check_first(d, (OUT / "index.html").read_text(encoding="utf-8")) + check_says(d, kin_of((OUT / "check" / "index.html").read_text(encoding="utf-8"))["nos"])]
    texts = {q["text"] for p in d["pairs"].values() for q in (p["quote_a"], p["quote_b"])}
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
        for x in check_cells(pg) + check_free(pg, known):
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
        for q in pg.quotes:
            if q.strip().strip("“”") not in texts:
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
            if w in text + pg.title + desc:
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
            elif frag and frag not in pages[target].ids:
                say(f"없는 자리 {h}")
    for p in OUT.rglob("*"):
        if p.suffix in (".html", ".js", ".json", ".css", ".txt", ".xml"):
            m = SECRET.search(p.read_text(encoding="utf-8"))
            if m:
                bad.append((p.name, f"키로 보이는 글 {m.group()[:6]}…"))
    for p in (OUT / "photos").glob("*"):
        raw = p.read_bytes()
        if max(webp_size(p)) > 1200 or b"EXIF" in raw[:400] or b"Exif" in raw:
            bad.append((p.name, "사진이 크거나 촬영 정보가 남아 있음"))
    for where, what in bad:
        print(f"- {where}: {what}")
    print(f"쪽 {len(pages)}개, 자료와 맞댄 숫자 {cells}개, 링크 {links}개, 따로 센 값 {len(verified['values'])}개, 원문과 맞댄 인용과 항목 {checked}개" + ("" if checked else "(원문이 없어 건너뜀)") + f": 문제 {len(bad)}개")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
