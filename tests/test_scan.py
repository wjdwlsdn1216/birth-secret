"""번호와 바코드로 찾는 자료(scripts/build_scan.py, data/scan/)의 검사. 실행: python -m unittest tests.test_scan

원본(data/foodsafety/raw, data/genrank/results)이 없는 곳에서는 원본이 필요한 검사만 건너뛴다.
"""
import gzip
import hashlib
import json
import os
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_scan as s  # noqa: E402

SCAN = ROOT / "data" / "scan"
read = lambda name: json.loads((SCAN / name).read_text(encoding="utf-8"))
RAW = (s.RAW / "I1250.csv.gz").exists() and (s.GENRANK / "results").is_dir()


def reg(*rows):
    """작은 등록 기록: (번호, 업소번호, 업소, 제품명, 유형, 고친 날, 첨가물)."""
    return {no: (lic, firm, name, kind, "20240101", at, add) for no, lic, firm, name, kind, at, add in rows}


def join(name, rows, category="products-food-snacks", ended=(), slug="q"):
    out, why = s.link(reg(*rows), dict.fromkeys(ended, "20250101"), {slug: {"text": "", "category": category}}, {"x": {"name": name, "asks": [(slug, "AI", "2026-12-27", "")]}}, "20261227")
    return (out["x"]["kind"], out["x"]["nos"]) if out else next(iter(why))


def row(i, name, kind="과자", firm=None, at="20260101", add=False):
    return (f"2024000000{i}{i}", f"2024000000{i}", firm or f"업소{i}", name, kind, at, add)


class Link(unittest.TestCase):
    def test_same(self):
        self.assertEqual(join("별바람 감자칩", [row(1, "별바람감자칩")]), ("same", ["202400000011"]))

    def test_same_wins(self):
        self.assertEqual(join("별바람 감자칩", [row(1, "별바람감자칩"), row(2, "별바람 감자칩 양파맛")]), ("same", ["202400000011"]))

    def test_inside(self):
        self.assertEqual(join("별바람 감자칩", [row(1, "별바람 감자칩 양파")])[0], "in")
        self.assertEqual(join("별바람 감자칩", [row(1, "별바람감자칩매운맛")])[0], "in")

    def test_inside_needs_word_edges(self):
        self.assertEqual(join("별바람 감자칩", [row(1, "별바람 감자칩스틱")]), "이름 앞자리나 낱말이 안 맞음")
        self.assertEqual(join("별바람 감자칩", [row(1, "밤하늘별바람 감자칩")]), "이름 앞자리나 낱말이 안 맞음")

    def test_one_word_is_not_inside(self):
        self.assertEqual(join("별바람감자칩", [row(1, "별바람감자칩 양파")]), "이름 앞자리나 낱말이 안 맞음")

    def test_brand(self):
        rows = [row(i, f"별바람 감자칩 {i}") for i in range(1, 5)]
        self.assertEqual(join("별바람 감자칩", rows), "업소 3곳 넘음")
        self.assertEqual(join("별바람 감자칩", rows[:3])[0], "in")
        self.assertEqual(join("별바람 감자칩", rows, ended=[rows[0][0]]), "업소 3곳 넘음")  # 끝난 등록도 넓이에는 센다

    def test_line(self):
        many = [(f"20240000001{i}", "20240000001", "업소", f"별바람 감자칩 {i}호", "과자", "20260101", False) for i in range(s.MAX_NAMES + 1)]
        self.assertEqual(join("별바람 감자칩", many), "이은 제품명 15가지 넘음")
        self.assertEqual(join("별바람 감자칩", many[:-1])[0], "in")

    def test_short_or_latin(self):
        self.assertEqual(join("별칩", [row(1, "별칩")]), "짧거나 한글이 없는 이름")
        self.assertEqual(join("StarChip", [row(1, "StarChip")]), "짧거나 한글이 없는 이름")
        self.assertEqual(join("버터와플", [row(1, "버터와플"), row(2, "버터와플")]), "짧은 이름이 여러 회사에 있음")

    def test_common_words(self):
        rows = [row(1, "하루 견과")] + [(f"202300000{i:02d}1", f"202300000{i:02d}", f"가게{i}", f"{w} {i}", "과자", "20260101", False) for i in range(20) for w in ("하루", "견과")]
        rows = [(no + str(k), *r) for k, (no, *r) in enumerate(rows)]
        self.assertEqual(join("하루 견과", rows), "흔한 말뿐인 이름")

    def test_type_and_age(self):
        self.assertEqual(join("별바람 라거", [row(1, "별바람 라거", "과자")], "products-food-beer"), "식품 유형이 질문과 다름")
        self.assertEqual(join("별바람 감자칩", [row(1, "별바람 감자칩", add=True)]), "식품 유형이 질문과 다름")
        self.assertEqual(join("별바람 감자칩", [row(1, "별바람 감자칩", at="20191226")]), "끝났거나 오래됐거나 수출용인 등록뿐")
        self.assertEqual(join("별바람 감자칩", [row(1, "별바람 감자칩")], ended=["202400000011"]), "끝났거나 오래됐거나 수출용인 등록뿐")

        self.assertEqual(join("별바람 감자칩", [row(1, "별바람 감자칩(수출용)")]), "끝났거나 오래됐거나 수출용인 등록뿐")

    def test_brands(self):
        self.assertEqual(len(s.brands(["드림 카카오 72%", "드림카카오 82%"])), 1)
        self.assertEqual(len(s.brands(["카누 라떼", "카누 돌체 라떼", "제로 라떼"])), 1)
        self.assertEqual(len(s.brands(["환타 제로", "스프라이트 제로"])), 2)

        self.assertEqual(s.brands(["일동후디스 하이뮨 액티브", "하이뮨 프로틴 밸런스"]), ["일동후디스"])  # 뒤 낱말로 나온 이름은 같은 상표
        self.assertEqual(len(s.brands(["씨리오 그래놀라", "헤이씨리 오리지널"])), 2)
        self.assertEqual(s.brand_names(["T.O.P 라떼", "누들핏W 짬뽕"]), ["T.O.P", "누들핏W"])

    def test_core(self):
        """등록 이름에서 업소의 핵심 이름만 남긴다."""
        for name, want in (("오케이에프음료 주식회사", "오케이에프음료"), ("(주)서울에프엔비 횡성지점", "서울에프엔비"), ("(주)오리온제4청주공장", "오리온"), ("건강한사람들 주식회사 2사업장", "건강한사람들"), ("빅마마씨푸드(주)F1", "빅마마씨푸드"), ("매일유업(주)평택공장", "매일유업"), ("농업회사법인주식회사두리두리", "두리두리"), ("(주) 팔도", "팔도")):
            self.assertEqual(s.core(name), want)

    def test_area(self):
        self.assertEqual(s.area("경기도 수원시 장안구 어디로 1"), "경기도 수원시 장안구")
        self.assertEqual(s.area("부산광역시 동구 충장대로 293"), "부산광역시 동구")
        self.assertEqual(s.area("어디인지 모름"), "")
        self.assertEqual(s.where({"경기도 안성시": 3}), "경기도 안성시")
        self.assertEqual(s.where({"대구광역시 달서구": 8, "경상북도 영천시": 12, "대구광역시 수성구": 2}), "경상북도 영천시, 대구광역시 달서구 등 3곳")


class Pack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t, cls.items, cls.numbers = read("totals.json"), read("items.json"), read("numbers.json")
        cls.homes, cls.codes = {}, {}
        for d in "0123456789":
            h, b = read(f"homes/{d}.json"), read(f"barcodes/{d}.json")
            assert all(k[-1] == d for k in [*h, *b])
            cls.homes.update(h)
            cls.codes.update(b)

    def test_totals(self):
        t, book = self.t, self.items["items"]
        self.assertEqual(t["linked"], len(book))
        self.assertEqual((t["linked_same"], t["linked_in"]), tuple(sum(x["kind"] == k for x in book.values()) for k in ("same", "in")))
        self.assertEqual(t["items"], len(book) + sum(t["not_linked"].values()))
        of = {}
        for slug, x in book.items():
            for r in x["regs"]:
                of.setdefault(r[2], set()).add(slug)
        self.assertEqual(t["homes_ai"], len(of))
        self.assertEqual(t["homes_ai_2"], sum(len(s.bundles(book, v, h)) > 1 for h, v in of.items()))
        self.assertEqual(t["homes_ai_brands_2"], sum(len(s.brands([book[x]["name"] for x in v])) > 1 for v in of.values()))
        self.assertEqual({h: sorted(v) for h, v in of.items()}, {h: v["ai"] for h, v in self.homes.items() if v["ai"]})
        self.assertEqual(t["barcodes"], len(self.codes))
        self.assertEqual(t["barcodes_to_home"], sum(bool(r[2]) for r in self.codes.values()))
        self.assertEqual(t["homes_by_barcode"], len({r[2] for r in self.codes.values() if r[2]}))
        self.assertEqual(t["homes"], len(self.homes))
        self.assertEqual(t["quotes_by_shape"], dict(sorted(Counter(a[4] for x in book.values() for a in x["asks"]).items())))

    def test_found(self):
        """업소마다의 발견과 그 합계가 서로 맞고, 다시 세도 같다."""
        book, wide = self.items["items"], {}
        for h, v in self.homes.items():
            self.assertEqual("found" in v, bool(v["ai"]), h)
            if not v["ai"]:
                continue
            f, told = v["found"], {tuple(a[:3]) for x in v["ai"] for a in book[x]["asks"]}
            self.assertEqual((f["told"], len(f["brands"])), (len(told), len(s.brands([book[x]["name"] for x in v["ai"]]))), h)
            self.assertLessEqual({tuple(a) for a in f["named"]}, told)
            if len(f["brands"]) > 1:
                wide[h] = (told, {tuple(a) for a in f["named"]})
        t = self.t
        self.assertEqual((len(wide), len(set().union(*(a for a, _ in wide.values()))), len(set().union(*(b for _, b in wide.values()))), sum(not b for _, b in wide.values())), (t["homes_ai_brands_2"], t["brands_2_told"], t["brands_2_named"], t["brands_2_homes_unnamed"]))

    @unittest.skipUnless(RAW and not os.environ.get("KIN_WEEKLY"), "답 원문이 없음")
    def test_finding_in_the_answers(self):
        """화면의 '이 업소 이름을 적은 답 N편'을 답 파일에서 바로 다시 찾는다. build_scan.py와 build_data.py가 적어 둔 것을 믿지 않는다."""
        import scan_join
        import build_data
        for h in scan_join.recommended():
            f = scan_join.finding(h)
            if not f:
                continue
            fam = scan_join.siblings()["families"].get(h) or {}
            told = {tuple(a[:3]) for x in scan_join.homes()[h]["ai"] for a in self.items["items"][x]["asks"]} | {tuple(a) for a in fam.get("told", [])}
            hit = 0
            for q, ai, week in told:
                d = json.loads((s.GENRANK / "results" / q / f"{week}.json").read_text(encoding="utf-8"))
                name = {m["model_id"]: m["name"] for m in d["models"]}
                hit += f["call"] in build_data.plain(next(build_data.body(r) for r in d["responses"] if name[r["model_id"]] == ai and build_data.body(r).strip()))
            self.assertEqual((f["told"], f["named"]), (len(told), hit), h)

    def test_homes(self):
        self.assertEqual(set(self.homes), set(self.numbers))
        self.assertEqual((len(self.homes), sum(v["n"] for v in self.homes.values())), (self.t["registry_homes"], self.t["registry"]))  # 등록 업소와 등록 제품 전부
        for h, v in self.homes.items():
            tails = self.numbers[h].split(",")
            self.assertEqual(v["n"], len(tails))
            self.assertEqual(len(v["items"]), min(v["n"], max(s.SHOW, len({r[1] for x in v["ai"] for r in self.items["items"][x]["regs"] if r[2] == h})) if v["ai"] else s.SHOW_REST))
            self.assertTrue({i[1] for i in v["items"]} <= {x[1:] if x[0] == "=" else h + x for x in tails})
        for r in self.codes.values():
            self.assertTrue(r[2] == "" or r[2] in self.homes)
        for x in self.items["items"].values():
            for name, no, h in x["regs"]:
                self.assertIn([name, no], [i[:2] for i in self.homes[h]["items"]])

    def test_size(self):
        sizes = [f.stat().st_size for f in SCAN.rglob("*") if f.is_file()]
        self.assertLess(sum(sizes), 60_000_000)
        self.assertLess(max(sizes), 25_000_000)

    def test_names(self):
        """이름 묶음의 줄과 칸이 번호 묶음과 하나씩 맞고, 업소 자료의 이름과 같다."""
        lines = gzip.decompress((SCAN / "names.txt.gz").read_bytes()).decode("utf-8").splitlines()
        self.assertEqual(len(lines), len(self.numbers))
        for (h, tails), line in zip(self.numbers.items(), lines):
            row, kind, got = line.split("\t"), "", {}
            tails = tails.split(",")
            self.assertEqual(len(row), len(tails))
            for x, cell in zip(tails, row):
                k, name = cell.split(":", 1)
                kind = k or kind
                got[x[1:] if x[0] == "=" else h + x] = (name, int(kind))
            for name, no, k, *_ in self.homes[h]["items"]:
                self.assertEqual(got[no], (" ".join(name.split()), k))

    def test_pieces(self):
        """사이트 조각의 줄이는 규칙: 범위로 줄인 뒷번호, 보기 사진, 받은 그대로인 읽는 도구."""
        import site_scan
        self.assertEqual(site_scan.ranges(["1", "2", "3", "7", "39", "0040"]), "1-3,7,39,0040")
        self.assertEqual((site_scan.base36(0), site_scan.base36(35), site_scan.base36(36)), ("0", "z", "10"))
        sums = dict(line.split("  ")[::-1] for line in (site_scan.VENDOR / "SHA256SUMS").read_text(encoding="utf-8").splitlines())
        self.assertEqual(set(sums), set(site_scan.ENGINE))
        for name, want in sums.items():
            self.assertEqual(hashlib.sha256((site_scan.VENDOR / name).read_bytes()).hexdigest(), want, name)

    def test_quotes_kept(self):
        """원문이 없는 곳에서도: 인용은 원문과 맞대 본 때(quotes.json)에서 한 글자도 바뀌지 않았다."""
        seals, book = read("quotes.json"), self.items["items"]
        self.assertEqual({k: s.seal(x) for k, x in book.items()}, seals["items"])
        self.assertEqual({f"{a[0]}/{a[2]}/{a[1]}" for x in book.values() for a in x["asks"]}, set(seals["answers"]))
        one = json.loads(json.dumps(next(x for x in book.values() if x["asks"][0][3])))
        was = s.seal(one)
        one["asks"][0][3] += "."
        self.assertNotEqual(s.seal(one), was)

    @unittest.skipUnless(RAW, "답 원문이 없음")
    def test_quotes(self):
        seals = read("quotes.json")["answers"]
        cache = {}
        for x in self.items["items"].values():
            for q, ai, week, say, how, *cut in x["asks"]:
                if q not in cache:
                    d = json.loads((s.GENRANK / "results" / q / f"{week}.json").read_text(encoding="utf-8"))
                    name = {m["model_id"]: m["name"] for m in d["models"]}
                    cache[q] = {name[r["model_id"]]: r for r in d["responses"]}
                r = cache[q][ai]
                self.assertIn(x["name"], [e["name"] for e in r["entities"]])
                self.assertIn(say, s.plain(s.body(r)))
                self.assertEqual(how == "없음", say == "")
                whole = s.plain(s.body(r))
                self.assertEqual(s.sha(whole), seals[f"{q}/{week}/{ai}"])
                for side, near in (("<", whole[:whole.index(say)]), (">", whole[whole.index(say) + len(say):])):  # 잘린 쪽에는 원문에 말이 더 있다
                    if side in "".join(cut):
                        self.assertTrue(near.strip())

    def test_bundles(self):
        """같은 업소의 같은 등록 제품에 이은 이름은 한 묶음. 이어 이어 겹치는 것도 하나로."""
        x = lambda *nos: {"name": "", "asks": [], "regs": [["", n, "A"] for n in nos] + [["", "9", "B"]]}
        book = {"a": x("1"), "b": x("2"), "c": x("1", "2"), "d": x("3")}
        self.assertEqual(sorted(map(sorted, s.bundles(book, list("abcd"), "A"))), [["a", "b", "c"], ["d"]])
        for h, n in (("20200401439", 2), ("20220683129", 3)):  # 서울에프엔비, 함소아: 테이크핏 맥스는 맛 이름이 달라도 하나
            self.assertEqual(len(s.bundles(self.items["items"], self.homes[h]["ai"], h)), n, h)

    def test_dropped(self):
        """사람이 의심한 잇기가 되살아나지 않는다."""
        book = self.items["items"]
        self.assertNotIn("남양 초코에몽", [x["name"] for x in book.values()])
        self.assertFalse([r for x in book.values() if x["name"] == "카스 프레시" for r in x["regs"] if "아이스" in r[0]])
        self.assertFalse([x["name"] for x in book.values() if "90%" in x["name"] for a in x["asks"] if "72%" in a[3]])

    def test_together(self):
        """가족 자료와 이름으로 맞춘 자료를 합치면, 가족 쪽에 답이 있는 제품이 모두 들어 있고 한 등록 제품은 한 번만 나온다."""
        import scan_join
        d = scan_join.siblings()
        for key, fam in d["families"].items():
            if not fam["number"] or key not in self.homes:
                continue
            got = scan_join.together(key)
            self.assertEqual({(x["names"][0][1], x["kin"][0]) for x in got if x["kin"]}, {(m["name"], m["n"]) for m in fam["members"] if m["n"]}, key)
            tails = [t for x in got for t in {scan_join.plain0(t) for t in x["regs"]}]
            self.assertEqual(len(tails), len(set(tails)), key)

    def test_together_once(self):
        """한 제품에 같은 답(질문, AI, 주)이 두 번 실리지 않고, 이름으로만 이은 등록은 번호를 확인한 등록과 나뉜다."""
        import scan_join
        import site_scan
        mixed = {}
        for h, got in scan_join.recommended().items():
            for x in got:
                asks = [(a[0], a[1], a[3]) for a in x["q"]]
                self.assertEqual(len(asks), len(set(asks)), (h, x["names"]))
                if not x["kin"]:
                    self.assertTrue(all(len(r) == 2 for r in site_scan.slim(x)["r"]))
                    continue
                want = {r["tail"] for m in scan_join.siblings()["families"][h]["members"] if m["name"] == x["names"][0][1] for r in scan_join.siblings()["members"][m["id"]]["regs"] if r["no"] == h}
                self.assertEqual({r[1] for r in site_scan.slim(x)["r"] if len(r) == 2}, want, h)
                if x["named"]:
                    mixed[h] = x["names"][0][1]
        self.assertLessEqual({"20200401439", "20220683129"}, set(mixed))

    def test_tidy(self):
        import scan_join
        self.assertEqual(scan_join.tidy("크랜베리 &amp; 호두 | 고소함 ([mt.co.kr])", "<>"), "…크랜베리 & 호두 / 고소함…")
        self.assertEqual(scan_join.tidy("", ""), "")

    @unittest.skipUnless(RAW and not os.environ.get("KIN_WEEKLY"), "원본이 없음, 또는 다음 주를 흉내 내느라 답을 바꿔 놓음")
    def test_same_again(self):
        """다시 만들어도 저장된 묶음과 한 글자도 다르지 않다."""
        import tempfile
        files = s.build()
        with tempfile.TemporaryDirectory() as tmp:
            for name, table in files.items():
                if name == "totals.json":
                    self.assertEqual(table, self.t)
                    continue
                if name.endswith(".gz"):  # 압축한 꼴은 파이썬마다 달라 푼 글을 견준다
                    self.assertEqual(hashlib.sha256(table.encode("utf-8")).hexdigest(), hashlib.sha256(gzip.decompress((SCAN / name).read_bytes())).hexdigest(), name)
                    continue
                s.dump(Path(tmp) / name, table)
                self.assertEqual(*(hashlib.sha256((p / name).read_bytes()).hexdigest() for p in (Path(tmp), SCAN)), name)


if __name__ == "__main__":
    unittest.main()
