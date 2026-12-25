"""단위 시험. 인터넷과 키 없이 돈다: python -m unittest discover -s tests"""
import copy
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_data as bd  # noqa: E402
import check_site as cs  # noqa: E402
import fetch_foods as ff  # noqa: E402
import fetch_genrank as fg  # noqa: E402
import fetch_htfs as fh  # noqa: E402
import htfs  # noqa: E402
import site_core as core  # noqa: E402

MAKERS = json.loads((ROOT / "data" / "makers.json").read_text(encoding="utf-8"))
VERIFIED = json.loads((ROOT / "data" / "verified.json").read_text(encoding="utf-8"))
QUERIES = json.loads((ROOT / "data" / "htfs" / "queries.json").read_text(encoding="utf-8"))
BRAND = {b["brand"]: b for b in QUERIES["brands"]}


class Data(unittest.TestCase):
    def test_numbers_match_separate_count(self):
        self.assertEqual(cs.check_verified(VERIFIED, core.load()["latest_week"], core.at), [])

    def test_wrong_number_is_caught(self):
        self.assertTrue(cs.check_verified(VERIFIED, VERIFIED["latest_week"], lambda p: 999))

    def test_three_rules_for_counts(self):
        """검산한 주에는 똑같이, 새 주에는 쌓이는 값은 줄지 않게, 이번 주 값은 답 표와 같게."""
        v = {"latest_week": "2026-12-20", "values": {"pairs.가.both": 5, "pairs.가.now": 2}}
        rows = lambda *weeks: [{"week": w} for w in weeks]
        go = lambda week, both, now, table: len(cs.check_verified(v, week, {"pairs.가.both": both, "pairs.가.now": now, "pairs.가.rows": table}.get))
        self.assertEqual(go("2026-12-20", 5, 2, rows("2026-12-20", "2026-12-20")), 0)
        self.assertEqual(go("2026-12-20", 6, 1, rows("2026-12-20")), 2)  # 같은 주인데 다름: 늘어도 줄어도 잡는다
        self.assertEqual(go("2026-12-27", 5, 0, rows("2026-12-20")), 0)  # 새 주에 한 번도 함께 안 나옴
        self.assertEqual(go("2026-12-27", 6, 1, rows("2026-12-20", "2026-12-27")), 0)
        self.assertEqual(go("2026-12-27", 4, 0, []), 1)  # 쌓이는 값이 줄어듦
        self.assertEqual(go("2026-12-27", 6, 2, rows("2026-12-20", "2026-12-27")), 1)  # 이번 주 값이 표와 다름
        self.assertEqual(go("2026-12-13", 5, 2, []), 1)  # 검산한 때보다 오래된 자료

    def test_evidence(self):
        d = copy.deepcopy(core.load())
        self.assertEqual(cs.check_evidence(d, VERIFIED), [])
        p = next(iter(d["pairs"].values()))
        p["reg_a"]["level"] = "retail"
        self.assertTrue(any("직접 확인하지 않은" in x for x in cs.check_evidence(d, VERIFIED)))

    def test_every_registration_has_source(self):
        for m in MAKERS["members"]:
            for r in m["regs"]:
                self.assertIn(r["level"], ("direct", "retail", "label"))
                self.assertRegex(r["checked"], r"^\d{4}-\d\d-\d\d$")
                self.assertTrue(r["source"] or r["level"] == "label", r["label"])
                self.assertTrue(not r["no"] or re.fullmatch(r"(19|20)\d{9}", r["no"]), r["label"])

    def test_key_and_shared(self):
        a = {"regs": [{"no": "20180596498", "maker": "가"}, {"no": "20220857364", "maker": "나"}]}
        b = {"regs": [{"no": "20220857364", "maker": "나"}]}
        self.assertEqual(bd.shared(a, b), "20220857364")
        self.assertEqual(bd.key_of({"no": "", "maker": "한국콜마㈜"}), bd.key_of({"no": "", "maker": "주식회사 한국콜마"}))

    def test_firm_names(self):
        """전에 있던 잘못: 대상 기흥공장과 대상(주)를 다른 회사로 적었다."""
        self.assertEqual(bd.firm("대상 기흥공장"), bd.firm("대상(주)"))
        self.assertEqual(bd.firm("주식회사 노바렉스"), bd.firm("노바렉스㈜"))
        self.assertEqual(bd.firm("빅마마씨푸드(주)F1"), bd.firm("빅마마씨푸드(주)F2"))
        self.assertEqual(bd.made_by("대상 기흥공장", "대상(주)"), "파는 회사의 공장에서 만듦")
        self.assertEqual(bd.made_by("씨제이제일제당", "씨제이제일제당"), "파는 회사가 직접 만듦")
        self.assertEqual(bd.made_by("(주)선제", "대상(주)"), "만든 곳과 파는 곳이 다름")
        kinds = {r["name"]: r["kind"] for r in core.load()["real"]}
        self.assertEqual(kinds["청정원 맛선생 멸치국물내기 티백"], "파는 회사의 공장에서 만듦")

    def test_name_with_one_place(self):
        m = {x["id"]: x for x in MAKERS["members"]}
        self.assertEqual(bd.places(m["haetong"], "해통령 더 간편한 육수명장"), {"20180596498"})
        self.assertGreater(len(bd.places(m["haetong"], "해통령 육수한알")), 1)
        self.assertGreater(len(bd.places(m["secret"], "시크릿코인")), 1)
        # 전에 있던 잘못: '연두 비법육수링 구운멸치디포리'는 F1에만 있다고 셌지만, 같은 맛이 '연두링' 이름으로 F2에도 있다
        both = {"20180596498", "20220857364"}
        self.assertEqual(bd.places(m["yondu"], "연두 비법육수링 구운멸치디포리"), both)
        self.assertEqual(bd.places(m["yondu"], "연두 비법육수링 구운 표고다시마야채"), both)
        self.assertEqual(bd.places(m["yondu"], "없는 맛"), set())

    def test_counts_belong_to_product(self):
        fam = core.load()["families"]
        n = lambda k, i: next(x["n"] for x in fam[k]["members"] if x["id"] == i)
        got = (n("20070017035", "lifill"), n("20040020008", "desimone"))
        if core.load()["latest_week"] == VERIFIED["latest_week"]:
            self.assertEqual(got, (2, 1))
        else:  # 주마다 쌓이는 편수라 새 주에는 늘 수 있다. 줄지는 않는다
            self.assertTrue(got[0] >= 2 and got[1] >= 1, got)

    def test_question_page_knows_the_product(self):
        """상표 이름으로는 못 잇지만 제품 이름으로 만든 곳을 아는 것은 질문 쪽에도 그 번호가 나온다."""
        d = core.load()
        got = [t["place"] for q in d["questions"].values() for t in q["top"] if t["name"] == "라이필 더마 콜라겐 바이오틴맥스"]
        self.assertLessEqual(set(got), {"20070017035"})
        if d["latest_week"] == VERIFIED["latest_week"]:  # 많이 나온 이름만 싣는 표라, 새 주에는 밀려날 수 있다
            self.assertTrue(got)

    def test_first_pair_and_hooks(self):
        d = copy.deepcopy(core.load())
        import site_pages as sp
        self.assertEqual((sp.first_pair()["a"], sp.first_pair()["b"]), ("maxim", "cofftown"))
        html = "".join(sp.stage(sp.lead(d["fields"][i])) for i in ("coffee", "protein", "coin"))
        self.assertEqual(cs.check_first(d, html), [])
        self.assertTrue(any("단서가 없음" in x for x in cs.check_first(d, html.replace("실제 제조원은 제품 뒷면에서 확인하세요", ""))))
        self.assertTrue(any("20200401439 109" in x for x in cs.check_first(d, html.replace("20200401439</b> 109", ""))))
        self.assertTrue(any("20220857364 11" in x for x in cs.check_first(d, html.replace("20220857364</b> 11", ""))))
        next(iter(d["pairs"].values()))["hook"] = "하나는 “없는 말” 1원"
        self.assertTrue(cs.check_first(d, html))

    def test_pair_is_not_more_than_each_brand(self):
        """더단백 커피 6편인데 함께 14편처럼, 함께 말한 답이 상표 하나를 말한 답보다 많으면 멈춘다."""
        d = copy.deepcopy(core.load())
        self.assertEqual(cs.check_counts(d), [])
        p = max(d["pairs"].values(), key=lambda x: x["both"])
        d["members"][p["a"]]["n"] = p["both"] - 1
        self.assertEqual(len(cs.check_counts(d)), 1)
        d = copy.deepcopy(core.load())
        d["families"][p["key"]]["together"] = p["both"] - 1
        self.assertEqual(len(cs.check_counts(d)), 1)

    def test_judged_row_needs_registration(self):
        """등록 근거(뒤 번호)가 빈 판정이 있으면 자료를 만들지 않는다."""
        book = json.loads((ROOT / "data" / "judged.json").read_text(encoding="utf-8"))
        row = copy.deepcopy(next(r for r in book["rows"] if "say" in r))
        body = " ".join(t for s in row["say"].values() for t in s["text"])
        next(iter(row["say"].values()))["tails"] = []
        fake = json.dumps({"through": book["through"], "rows": [row], "alone": [], "maker_talk": []}, ensure_ascii=False)
        with mock.patch.object(bd.Path, "read_text", return_value=fake), self.assertRaisesRegex(SystemExit, "등록 근거"):
            bd.read_judged({row["q"]: [{"q": row["q"], "week": row["week"], "ai": row["ai"], "body": body}]})

    def test_changed_means_really_changed(self):
        """두 주 모두 0편이거나 값이 같은 쌍은 달라진 것에 없고, 달라진 쌍의 수가 네 갈래의 합과 같다."""
        for i, w in enumerate(core.load()["weekly"][:-1]):
            now, was = ({x["slug"]: x["n"] for x in v["pairs"]} for v in core.load()["weekly"][i:i + 2])
            told = w["first"] + w["again"] + w["left"] + [x["slug"] for x in w["moves"]]
            self.assertEqual(len(told), w["changed"])
            self.assertEqual([s for s in told if now.get(s, 0) == was.get(s, 0)], [])
        js = (ROOT / "src" / "app.js").read_text(encoding="utf-8")
        self.assertIn("!now.now && now.w[KIN.weeks.indexOf(was.week)] > 0", js)  # 담아 둔 쌍도 같은 규칙. 화면으로는 walkthrough.py가 본다

    def test_only_known_sizes_are_filled(self):
        """미리 채우는 용량은 확인한 것뿐이다."""
        import site_pages as sp
        d = core.load()
        self.assertEqual({(m["id"], t): n for m in d["members"].values() for t, n in m["ml"].items()}, {("maxim", "160"): 300, ("cofftown", "774"): 250, ("selex", "38"): 250})
        cup = sp.todo(sp.first_pair())
        self.assertIn('value="300"', cup)
        self.assertIn('value="250"', cup)
        self.assertNotIn("value=", re.sub(r"<fieldset class=.ask.*?</fieldset>", "", sp.todo(sp.lead(d["fields"]["coin"])), flags=re.S))

    def test_judged_answers(self):
        """사람이 가린 컵커피와 단백질 음료: 표시한 답만 세고, 가리지 못한 답과 이름이 또렷하지 않은 새 답은 세지 않는다."""
        f, d = core.load()["fields"], core.load()
        if d["latest_week"] == VERIFIED["latest_week"]:
            self.assertEqual((f["coffee"]["sib"], d["pairs"]["매일-셀렉스-프로핏-남양-테이크핏-맥스"]["both"], d["families"]["20200401439"]["together"]), (13, 8, 20))
        book = {"through": "2026-01-04", "said": {("q", "2026-01-04", "가"): {"1": {"m": ["7"]}}}}
        m = {"id": "m", "name": "상표", "entity": "상표", "exclude": "", "exact": {"1": "바닐라"}}
        ans = lambda week, ai, *names: {"q": "q", "week": week, "ai": ai, "ents": [{"name": n, "rank": i + 1, "slug": n} for i, n in enumerate(names)]}
        got = lambda *a: [x["name"] for x in bd.judged_item(book, m, "1", ans(*a))]
        self.assertEqual(got("2026-01-04", "가", "상표 라떼"), ["상표 라떼"])  # 사람이 가린 답
        self.assertEqual(got("2026-01-04", "나", "상표 바닐라"), [])  # 가린 기록이 없는 답
        self.assertEqual(got("2026-01-11", "가", "상표 라떼"), [])  # 새 주인데 맛이 또렷하지 않음
        self.assertEqual(got("2026-01-11", "가", "상표 바닐라"), ["상표 바닐라"])
        with self.assertRaises(SystemExit):
            got("2026-01-04", "가", "다른 것")

    def test_f2_bag_uses_f2_number(self):
        r = core.load()["real"][0]
        self.assertEqual((r["bag"], r["also"]["no"], r["also"]["tail"]), ("F2", "20220857364", "17"))

    def test_said_words(self):
        self.assertTrue(bd.SAID.search("두 제품은 같은 공장에서 나옵니다"))
        self.assertTrue(bd.SAID.search("OEM 제품이라"))
        self.assertFalse(bd.SAID.search("맛과 값이 다릅니다"))

    def test_shrinking_data_is_refused(self):
        d = core.load()
        less = copy.deepcopy(d)
        less["fields"]["coin"]["n"] -= 1
        self.assertTrue(bd.problems(d, less))
        self.assertEqual(bd.problems(d, d), [])


class Product(unittest.TestCase):
    """건강기능식품: 상표가 아니라 제품으로 가린다."""
    REGS = [{"name": "에버콜라겐 인앤업비오틴 업", "no": "20040020008"}, {"name": "에버콜라겐 타임비오틴 업", "no": "20040020008"}, {"name": "에버콜라겐 고-백", "no": "20040020004"}]

    def go(self, name, regs=None, brand="뉴트리 에버콜라겐"):
        return htfs.resolve(name, regs or self.REGS, BRAND[brand], QUERIES["drop"])

    def test_product_and_brand(self):
        self.assertEqual(self.go("뉴트리 에버콜라겐 인앤업비오틴 업"), ("product", "20040020008"))
        self.assertEqual(self.go("에버콜라겐 타임 바이오틴"), ("product", "20040020008"))
        self.assertEqual(self.go("에버콜라겐 고백"), ("product", "20040020004"))
        self.assertEqual(self.go("에버콜라겐"), ("brand", None))
        self.assertEqual(self.go("에버콜라겐 트리플비타"), ("unknown", None))

    def test_same_start_different_place(self):
        regs = self.REGS + [{"name": "에버콜라겐 타임비오틴 셀", "no": "20040020004"}]
        self.assertEqual(self.go("에버콜라겐 타임비오틴", regs), ("brand", None))

    def test_line_name_with_two_makers(self):
        regs = [{"name": "더마콜라겐 시그니처", "no": "20040020008"}, {"name": "더마콜라겐 비오틴맥스", "no": "20070017035"}]
        self.assertEqual(self.go("라이필 더마콜라겐", regs, "농심 라이필"), ("brand", None))
        self.assertEqual(self.go("라이필 더마 콜라겐 바이오틴맥스", regs, "농심 라이필"), ("product", "20070017035"))


class Site(unittest.TestCase):
    def page(self, body):
        return cs.Page(f"<html><head><title>t</title></head><body>{body}</body></html>")

    def test_cells(self):
        n = core.load()["fields"]["coin"]["n"]
        self.assertEqual(cs.check_cells(self.page(f'<p><span data-f="fields.coin.n">{n}</span>편</p>')), [])
        self.assertTrue(cs.check_cells(self.page('<p><span data-f="fields.coin.n">9999</span>편</p>')))
        self.assertTrue(cs.check_cells(self.page('<p><span data-f="fields.none.n">1</span></p>')))

    def test_free_numbers(self):
        self.assertTrue(cs.check_free(self.page("<p>77,777원</p>"), {"1"}))
        self.assertTrue(cs.check_free(self.page("<p>답 1편</p>"), {"1"}))
        self.assertEqual(cs.check_free(self.page("<p>1번째</p>"), {"1"}), [])

    def test_two_homes_wording(self):
        import site_pages as sp
        d = core.load()
        text = lambda a, b: " ".join(sp.two_homes(next(p for p in d["pairs"].values() if (p["a"], p["b"]) == (a, b))))
        self.assertIn("다른 제품이고 코스맥스엔비티(주)에", text("lifill", "ever"))
        self.assertNotIn("비오틴맥스는 코스맥스엔비티(주)에도", text("lifill", "ever"))
        self.assertNotIn("봉지", text("lifill", "ever"))
        first = text("yondu", "haetong")
        self.assertIn("육수한알 진한맛은 빅마마씨푸드(주)F1과 F2 두 곳에", first)
        self.assertNotIn("다른 제품이고", first)

    def test_next_steps_fit_the_field(self):
        """도장 아래에서 할 일 셋을 끝낸다: 견줄 것과 세는 단위가 분야에 맞고, 값 칸 넷과 담기 단추가 있다."""
        import site_pages as sp
        want = {"coffee": ("food", "ml", "원재료명"), "protein": ("food", "ml", "원재료명"), "coin": ("food", "개", "원재료명"), "collagen": ("health", "일", "기능성분"), "probiotics": ("health", "일", "기능성분"), "sunscreen": ("cosmetic", "ml", "전성분")}
        for p in core.load()["pairs"].values():
            html, (kind, by, word) = sp.todo(p), want[p["field"]]
            self.assertIn(f'data-by="{by}"', html)
            self.assertIn(f'data-ask="{kind}"', html)
            self.assertIn(word, html)
            self.assertEqual(html.count("data-n="), 4)
            self.assertIn(f'data-watch="{p["slug"]}"', html)
            self.assertNotIn(" name=\"p", html)  # 값 칸에 name이 없어 스크립트가 없어도 서버로 가지 않는다

    def test_price_before_typing_is_what_the_ai_wrote(self):
        """값을 넣기 전의 답은 인용한 문장의 두 값에서만 온다. 값을 적지 않은 쌍에는 아무 답도 없다."""
        import site_pages as sp
        d = core.load()
        x = d["facts"]["price"]
        for p in d["pairs"].values():
            first = re.search(r'<p class="unit" role="status">(.*?)</p>', sp.todo(p))[1]
            if p["slug"] == x["slug"]:
                self.assertIn(f"{x['high'] - x['low']}원 쌉니다", first)
                self.assertIn("AI가 적은 값", first)
            else:
                self.assertEqual(first, "")

    def test_each_result_has_its_own_plan(self):
        import site_pages as sp
        html = sp.checker()
        said = [re.search(f'data-m="plan-{k}">(.*?)</p>', html)[1] for k in ("same", "kin", "cousin", "apart", "maybe")]
        self.assertEqual(len(set(said)), 5)

    def test_words_in_the_script_are_checked_too(self):
        """check_site.py는 HTML만 본다. app.js가 적는 말에도 쓰지 않기로 한 말과 바깥 가게 주소가 없는지."""
        code = (ROOT / "src" / "app.js").read_text(encoding="utf-8")
        self.assertEqual([w for w in cs.BANNED if w in code], [])
        self.assertNotIn("https://", code)

    def test_sentence_belongs_to_the_number(self):
        """전에 있던 잘못: 해통령 육수명장 사골(20180596498-9)에 샘표 연두의 소개가 붙었다. 등록된 모든 번호를 넣어 본다."""
        import site_pages as sp
        d, nos = core.load(), cs.kin_of(sp.kin_data())["nos"]
        self.assertGreater(len(cs.registered()), 500)
        self.assertEqual(cs.check_says(d, nos), [])
        says = lambda no, tail: [s["name"] for s in nos[no]["says"] if tail in s["tails"]]
        self.assertEqual(says("20180596498", "9"), [])
        self.assertEqual(nos["20180596498"]["regs"]["9"][0], "더 간편한 육수명장_사골육수")
        for t in ("9", "10", "11", "12", "17", "19", "23"):
            self.assertEqual(says("20220857364", t), ["샘표 연두"])
        self.assertEqual(says("20220857364", "1"), ["시크릿코인"])
        self.assertEqual(says("20220857364", "6"), ["해통령"])
        next(s for s in nos["20220857364"]["says"] if s["name"] == "샘표 연두")["tails"].append("1")
        self.assertTrue(any("20220857364-1(" in x for x in cs.check_says(d, nos)))

    def test_numbers_never_reach_the_server(self):
        """주소의 ? 뒤는 서버로 간다. 번호는 # 뒤나 브라우저 안에만 둔다."""
        code = (ROOT / "src" / "app.js").read_text(encoding="utf-8") + (ROOT / "scripts" / "site_pages.py").read_text(encoding="utf-8")
        self.assertNotIn("?a=", code)
        self.assertNotIn("location.search", code)

    def test_no_number_button_where_there_is_no_number(self):
        import site_pages as sp
        f = core.load()["fields"]
        self.assertIn("check/", sp.look_first(f["coin"]))
        for i in ("sunscreen", "water"):
            self.assertNotIn("check/", sp.look_first(f[i]))

    def test_genrank_links_come_from_answers(self):
        """GenRank 이름 쪽의 주소는 API 답의 slug 그대로여야 한다. 지어낸 주소가 없는지 본다."""
        if not bd.RESULTS.is_dir():
            self.skipTest("원문 없음")
        d = core.load()
        real = {x["slug"] for q in d["questions"] for a in bd.load_answers(q) for x in a["ents"]}
        used = {m["gr"] for m in d["members"].values()} | {x["gr"] for f in d["families"].values() for x in f["members"]} | {t["slug"] for q in d["questions"].values() for t in q["top"]}
        self.assertEqual(used - real, set())

    def test_every_genrank_number_has_a_link_beside_it(self):
        link = '<a href="https://www.genrank.com/ko-kr/q/x">쪽</a>'
        cell = '<span data-f="fields.coin.n">1</span>'
        self.assertEqual(cs.check_links(self.page(f"<div data-gr>{cell}{link}</div>")), [])
        self.assertTrue(cs.check_links(self.page(f"<div>{cell}{link}</div>")))  # 묶음이 아님
        self.assertTrue(cs.check_links(self.page(f"<div data-gr>{link}<p data-gr>{cell}</p></div>")))  # 링크가 바깥 묶음에만 있음
        self.assertTrue(cs.check_links(self.page('<div data-gr><blockquote>말</blockquote><a href="https://www.genrank.com/">첫 쪽</a></div>')))
        self.assertEqual(cs.check_links(self.page('<span data-f="totals.real">1</span>')), [])  # 우리가 찍은 사진의 수

    def test_common_looks_are_refused(self):
        css = (ROOT / "src" / "style.css").read_text(encoding="utf-8")
        self.assertEqual(cs.check_design(css), [])
        for bad in ("a{background:linear-gradient(red,blue)}", "a{backdrop-filter:blur(4px)}", "a{border-left: 4px solid red}", "a{box-shadow: inset 5px 0 red}", "a{border-radius: 16px}", "a{color:#7c3aed}", "a{grid-template-columns: repeat(3, 1fr)}"):
            self.assertEqual(len(cs.check_design(css + bad)), 1, bad)
        self.assertTrue(cs.check_design(css.replace("--seal:#B8232F", "--seal:#B8232E")))  # 글로 적은 값과 달라짐

    def test_photo_belongs_to_pair(self):
        pg = self.page('<section data-pair="x"><div class="face front shot"><img src="/photos/a.webp" alt="a" width="1"></div></section>')
        self.assertEqual(pg.photos, [("x", "a.webp")])

    def test_josa(self):
        self.assertEqual(core.josa("해통령", "과와"), "해통령과")
        self.assertEqual(core.josa("샘표 연두", "은는"), "샘표 연두는")
        self.assertEqual(core.josa("드시모네 캡슐", "을를"), "드시모네 캡슐을")
        self.assertEqual([core.josa("맥심 T.O.P", x) for x in ("과와", "은는", "이가", "을를")], ["맥심 T.O.P와", "맥심 T.O.P는", "맥심 T.O.P가", "맥심 T.O.P를"])
        self.assertEqual([core.josa("프로틴 M", "이가"), core.josa("해통령(육수)", "은는"), core.ro("(주)서울에프엔비(강원도 횡성군)")], ["프로틴 M이", "해통령(육수)은", "(주)서울에프엔비(강원도 횡성군)로"])
        self.assertEqual([core.ro(x) for x in ("20040020016", "20180596498", "20070017035", "한국콜마㈜", "20260930104")], ["20040020016으로", "20180596498로", "20070017035로", "한국콜마㈜로", "20260930104로"])

    def test_photo_sizes(self):
        files = list((ROOT / "static" / "photos").glob("*.webp"))
        self.assertGreaterEqual(len(files), 17)
        for f in files:
            w, h = core.webp_size(f)
            self.assertTrue(20 < w <= 1200 and 20 < h <= 1200, f.name)


class Weeks(unittest.TestCase):
    """주마다 달라진 것. 작은 자료로 세는 법을, 실제 자료로 따로 센 값을 본다."""
    def small(self):
        weeks = ["2026-01-04", "2026-01-11", "2026-01-18"]
        rows = lambda *ws: {"field": "f", "rows": [{"week": w} for w in ws]}
        fields = {"f": {"weeks": weeks, "by_week": {w: {"n": 3, "sib": 1} for w in weeks}}}
        return bd.weekly(fields, {"가": rows(weeks[0], weeks[2]), "나": rows(weeks[0], weeks[1], weeks[1]), "다": rows(weeks[2])})

    def test_kinds_of_change(self):
        last, mid, first = self.small()
        self.assertEqual((first["opened"], first["changed"]), (["가", "나"], 0))
        self.assertEqual((mid["left"], mid["moves"]), (["가"], [{"slug": "나", "was": 1, "now": 2}]))
        self.assertEqual((last["first"], last["again"], last["left"], last["changed"]), (["다"], ["가"], ["나"], 3))

    def test_star_rests_a_week(self):
        """지난주에 건 쌍은 다른 쌍이 있으면 쉬고, 편수가 같으면 덜 나온 쌍을 건다."""
        self.assertEqual([w["star"] for w in self.small()], ["다", "나", "가"])

    def test_real_weeks_match_another_count(self):
        d = copy.deepcopy(core.load())
        self.assertEqual(cs.check_weekly(d), [])
        d["weekly"][0]["n_left"] += 1
        self.assertTrue(cs.check_weekly(d))

    def test_marks_match_the_weekly_table(self):
        """쌍마다의 주별 칸이 주별 표와 같고, 세지 않은 주는 0이 아니라 없음이다."""
        import site_pages as sp
        d, weeks = core.load(), sp.all_weeks()
        self.assertEqual(weeks, sorted(weeks))
        for s, p in d["pairs"].items():
            m = sp.marks(p)
            self.assertEqual(sum(n or 0 for n in m), p["both"])
            for w, n in zip(reversed(d["weekly"]), m):
                self.assertEqual(n or 0, next((x["n"] for x in w["pairs"] if x["slug"] == s), 0))
                self.assertEqual(n is None, w["week"] not in d["fields"][p["field"]]["weeks"])
            self.assertEqual(m[-1], p["now"])

    def test_state_says_this_week_and_last(self):
        import site_pages as sp
        p = {}
        with mock.patch.object(sp, "all_weeks", lambda: ["2026-01-04", "2026-01-11", "2026-01-18"]):
            for m, want in (([0, 1, 2], "지난주에 이어"), ([1, 0, 1], "이번 주에 다시"), ([0, 0, 1], "처음"), ([None, None, 1], "처음"), ([0, 1, 0], "이번 주에는 빠졌습니다"), ([1, 0, 0], "2026-01-04 주가 마지막"), ([None, 0, 0], "나온 적이 없습니다")):
                with mock.patch.object(sp, "marks", lambda _, m=m: m):
                    self.assertIn(want, sp.state(p))

    def test_health_numbers_must_be_in_the_api_answer(self):
        products = [{"no": "20040020008", "tail": "0001", "maker": "가회사"}]
        m = lambda no, tail, maker: [{"name": "가", "regs": [{"no": no, "tail": tail, "maker": maker}]}]
        self.assertEqual(bd.health_numbers(m("20040020008", "1", "가회사"), products), [])
        self.assertTrue(bd.health_numbers(m("20040020008", "2", "가회사"), products))
        self.assertTrue(bd.health_numbers(m("20040020008", "1", "나회사"), products))


class Htfs(unittest.TestCase):
    KEY = "ab+cd/ef=="

    def answer(self, items, total=None):
        return {"header": {"resultCode": "00", "resultMsg": "OK"}, "body": {"items": items, "totalCount": total if total is not None else len(items)}}

    def test_shapes(self):
        row = {"PRDUCT": "가"}
        for items in ([{"item": row}], {"item": [row]}, {"item": row}, [row]):
            self.assertEqual(fh.items_of(self.answer(items, 1))[0], [row])
        self.assertEqual(fh.items_of(self.answer("", 0)), ([], 0))
        self.assertEqual(fh.items_of({"response": self.answer([{"item": row}])})[0], [row])
        with self.assertRaises(fh.FetchError):
            fh.items_of({"header": {"resultCode": "30", "resultMsg": "NO KEY"}})

    def test_key_reading_and_hiding(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "k.txt"
            for text in (self.KEY, f"DATAGOKR_KEY={self.KEY}\n", f"\ufeff{self.KEY}\n"):
                f.write_text(text, encoding="utf-8")
                self.assertEqual(fh.read_key(f), self.KEY)
        with mock.patch.object(fh, "KEY", self.KEY):
            for leak in (f"https://x?serviceKey={self.KEY}&a=1", "https://x?serviceKey=ab%2Bcd%2Fef%3D%3D&a=1", f"값 {self.KEY}"):
                hidden = fh.redact(leak)
                self.assertIn("***", hidden)
                self.assertNotIn("cd", hidden)

    def test_no_key_skips(self):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"DATAGOKR_KEY": ""}), redirect_stdout(out):
            self.assertEqual(fh.main([]), 0)
        self.assertIn("건너뜁니다", out.getvalue())

    def test_fetch_pages_and_filters(self):
        rows = [{"ENTRPS": "주식회사 노바렉스", "PRDUCT": "에버콜라겐 가", "STTEMNT_NO": "200400200082397", "REGIST_DT": "20230101"}, {"ENTRPS": "다른 곳", "PRDUCT": "그냥 콜라겐", "STTEMNT_NO": "200400200081111"}]
        with mock.patch.object(fh, "get", side_effect=[(rows[:1], 2), (rows[1:], 2)]) as g, mock.patch.object(fh.time, "sleep"), redirect_stdout(io.StringIO()):
            got, seen = fh.fetch([BRAND["뉴트리 에버콜라겐"]])
        self.assertEqual(g.call_count, 2)
        self.assertEqual([(x["no"], x["tail"], x["maker"]) for x in got], [("20040020008", "2397", "주식회사 노바렉스")])

    def test_compare(self):
        reg = next(r for m in MAKERS["members"] if m["id"] == "ever" for r in m["regs"])
        good = {"no": reg["no"], "tail": reg["tail"], "name": reg["reg_name"], "maker": reg["maker"]}
        state = lambda products: next(x["state"] for x in fh.compare(MAKERS, products) if x["no"] == reg["no"] + reg["tail"])
        self.assertEqual(state([good]), "같음")
        self.assertEqual(state([{**good, "name": "딴 제품"}]), "이름 다름")
        self.assertEqual(state([{**good, "no": "20040020004", "tail": "1"}]), "번호 다름")
        self.assertEqual(state([]), "못 찾음")

    def test_failure_keeps_old_file_and_hides_key(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "htfs"
            d.mkdir()
            (Path(t) / "makers.json").write_text(json.dumps(MAKERS), encoding="utf-8")
            (d / "queries.json").write_text(json.dumps(QUERIES), encoding="utf-8")
            (d / "products.json").write_text('{"products": [], "fetched": "전"}', encoding="utf-8")
            err = io.StringIO()
            boom = OSError(f"serviceKey={self.KEY}")
            with mock.patch.object(htfs, "DIR", d), mock.patch.dict(os.environ, {"DATAGOKR_KEY": self.KEY}), mock.patch.object(fh.urllib.request, "urlopen", side_effect=boom), mock.patch.object(fh.time, "sleep"), redirect_stderr(err), redirect_stdout(io.StringIO()):
                self.assertEqual(fh.main([]), 2)
            self.assertNotIn(self.KEY, err.getvalue())
            self.assertIn("전", (d / "products.json").read_text(encoding="utf-8"))


class Readme(unittest.TestCase):
    def test_code_places_and_titles(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        refs = re.findall(r"\]\(((?:scripts|src)/[\w.]+)#L(\d+)\) ([A-Za-z_]+)", text)
        self.assertGreater(len(refs), 10)
        for f, n, name in refs:
            self.assertIn(name, (ROOT / f).read_text(encoding="utf-8").splitlines()[int(n) - 1], f"README의 {f}:{n}")
        css = (ROOT / "src" / "style.css").read_text(encoding="utf-8")
        from site_pages import LOOK
        for name, _, wants in LOOK:  # 화면 모양마다 적은 줄에 그 값이 있는지
            block = next(x for x in text.splitlines() if x.startswith(f"- **{name}:**"))
            lines = [css.splitlines()[int(n) - 1] for n in re.findall(r"style\.css#L(\d+)", block)]
            for want in wants:
                self.assertTrue(any(want in x for x in lines), f"README의 {name}: {want}")


    def test_first_part_says_what_and_how(self):
        """앞 60줄만 읽어도 무엇인지, 돌리는 법, API 경로, 링크, 주소, 안 될 때의 문구를 알 수 있어야 한다."""
        first = "\n".join((ROOT / "README.md").read_text(encoding="utf-8").splitlines()[:60])
        at = [first.find(x) for x in ("같은 업소입니다", "## 휴대폰 화면", "## 찾은 것", "## 써 보는 순서", "python scripts/build_site.py", "GET /questions/{slug}/results", "GET /runs", "/ko-kr/q/{slug}", "/pair/맥심-T-O-P-서울우유-커피타운/", "og:image", "아직 자료에 없는 번호입니다", "불러오지 못했습니다(응답 404)")]
        self.assertNotIn(-1, at)
        self.assertEqual(at, sorted(at))


@unittest.skipUnless(bd.RESULTS.is_dir() and not os.environ.get("KIN_WEEKLY"), "AI 답 원문이 있는 컴퓨터에서만 돈다")
class Weekly(unittest.TestCase):
    """주간 갱신 모의. 지난 네 주의 답을 하나씩 다음 주의 답인 척 넣고, weekly.yml의 차례대로 돌린다. 그다음 주의 첫 단계(단위 시험)까지 지나야 한다."""
    def run_in(self, home, *cmd):
        env = {**os.environ, "KIN_WEEKLY": "1", "PYTHONIOENCODING": "utf-8", "BASE": "/birth-secret", "SITE_URL": "https://example.github.io/birth-secret"}
        r = subprocess.run([sys.executable, *cmd], cwd=home, env=env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, f"{' '.join(cmd)}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")

    def test_next_week_can_be_published(self):
        weeks = sorted({p.stem for p in bd.RESULTS.glob("*/*.json")})
        new = (date.fromisoformat(weeks[-1]) + timedelta(days=7)).isoformat()
        for old in weeks[-4:]:
            with self.subTest(흉내_낸_주=old), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp) / "repo"
                shutil.copytree(ROOT, home, ignore=shutil.ignore_patterns(".git", "site", "photos_raw", "__pycache__"))
                for p in (home / "data" / "genrank" / "results").glob(f"*/{old}.json"):
                    j = json.loads(p.read_text(encoding="utf-8"))
                    j["week_start"] = new
                    p.with_name(f"{new}.json").write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
                tests = ("-m", "unittest", "discover", "-s", "tests")
                self.run_in(home, *tests)
                self.run_in(home, "scripts/build_data.py")
                self.assertEqual(json.loads((home / "data" / "siblings.json").read_text(encoding="utf-8"))["latest_week"], new)
                self.run_in(home, "scripts/build_site.py")
                self.run_in(home, "scripts/check_site.py", "--release")
                self.run_in(home, *tests)


class Genrank(unittest.TestCase):
    def test_no_key(self):
        with mock.patch.dict(os.environ, {"GENRANK_API_KEY": ""}), redirect_stderr(io.StringIO()):
            self.assertEqual(fg.main([]), 1)

    def test_pause_is_longer_on_sunday(self):
        self.assertEqual(fg.pause_seconds(datetime(2026, 12, 27, 3, tzinfo=timezone.utc)), 6.5)
        self.assertEqual(fg.pause_seconds(datetime(2026, 12, 28, 3, tzinfo=timezone.utc)), 2.5)

    def test_weeks_cover_saved_ones(self):
        d = core.load()
        for f in MAKERS["fields"]:
            self.assertEqual(fg.week_span(f["since"], d["latest_week"]), d["fields"][f["id"]]["weeks"])

    def test_retry_after(self):
        self.assertEqual(fg.retry_after({}, '{"retry_after_seconds": 7}'), 7)
        self.assertEqual(fg.retry_after({"Retry-After": "9"}, "x"), 9)
        self.assertEqual(fg.retry_after({}, "x"), 60)

    def test_language_and_rejected_key(self):
        err = urllib.error.HTTPError("u", 401, "no", {}, io.BytesIO(b"bad KEY123"))
        with mock.patch.object(fg, "KEY", "KEY123"), mock.patch.object(fg.urllib.request, "urlopen", side_effect=err) as u:
            with self.assertRaises(fg.Stop) as c:
                fg.get("/runs")
        self.assertNotIn("KEY123", str(c.exception))
        self.assertIn("language=ko", u.call_args[0][0].full_url)

    def test_api_failure_keeps_last_week(self):
        """GenRank API가 500을 주거나 깨진 답을 주면 실패로 끝나고, 사이트의 자료는 한 글자도 바뀌지 않는다."""
        kept = ROOT / "data" / "siblings.json"
        before = kept.read_bytes()
        for answer in ({"side_effect": lambda *a, **k: (_ for _ in ()).throw(urllib.error.HTTPError("u", 500, "no", {}, io.BytesIO(b"")))}, {"side_effect": lambda *a, **k: io.BytesIO(b"{broken")}):
            with self.subTest(), tempfile.TemporaryDirectory() as tmp, mock.patch.object(fg, "OUT", Path(tmp)), mock.patch.object(fg.time, "sleep"), mock.patch.dict(os.environ, {"GENRANK_API_KEY": "KEY123"}), mock.patch.object(fg.urllib.request, "urlopen", **answer), redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()):
                self.assertNotEqual(fg.main([]), 0)
                self.assertNotIn("KEY123", err.getvalue())
                self.assertEqual(list(Path(tmp).rglob("*.json")), [])
        self.assertEqual(kept.read_bytes(), before)


class Foods(unittest.TestCase):
    def test_compare(self):
        reg = {"reg_name": "더 간편한 육수명장", "no": "20180596498"}
        self.assertEqual(ff.compare(reg, [{"PRDLST_NM": "더간편한 육수명장", "PRDLST_REPORT_NO": "201805964981"}]), "같음")
        self.assertEqual(ff.compare(reg, [{"PRDLST_NM": "더간편한 육수명장", "PRDLST_REPORT_NO": "202208573641"}]), "번호 다름")
        self.assertEqual(ff.compare(reg, []), "못 찾음")


if __name__ == "__main__":
    unittest.main()
