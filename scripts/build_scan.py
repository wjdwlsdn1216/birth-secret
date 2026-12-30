"""뒷면 번호와 바코드로 찾는 자료를 만든다: 등록 기록과 바코드 기록, GenRank 답을 이어 data/scan/에 둔다.

읽는 것
- data/foodsafety/raw/I1250.csv.gz(품목제조보고), I2570.csv.gz(유통바코드), C005.csv.gz(바코드연계제품정보. 없으면 C005/ 폴더의 쪽 자료)
- data/genrank/questions_food.json, data/genrank/results/{질문}/{주}.json

만드는 것 (names.txt.gz 말고는 모두 한 줄에 하나씩, 정렬 고정). 등록 업소 전부가 들어 있다
- barcodes/{바코드 끝자리}.json : 바코드 → [품목보고번호, 제품명, 업소번호, 끝난 날, [다른 등록 [번호, 업소번호]…]]. 뒤 두 칸은 있을 때만. 업소번호가 빈 글이면 지금 등록 기록에 없는 업소
- homes/{업소번호 끝자리}.json   : 업소번호 → {name, area, n(등록 제품 수), items([이름, 번호, 유형 차례, 바코드 있음, AI가 권함]), ai(추천 항목 slug), old와 new([가장 오래된 등록과 가장 최근 등록의 이름, 보고일])}. items는 화면에 보일 만큼만: AI가 권한 것이 있는 업소는 24개까지(이은 제품이 더 많으면 그것은 모두), 나머지는 12개까지
- items.json   : AI가 권한 제품 slug → {name, kind, regs([등록 제품명, 번호, 업소번호]), asks([질문, AI, 주, 답에서 자른 말, 그 말의 꼴, 잘린 쪽])}, 그리고 질문 글과 식품 유형 이름
- numbers.json : 업소번호 → 등록된 뒷번호 전부(쉼표로 이음). 품목보고번호는 앞 11자리가 업소번호라 뒷번호만 둔다. 앞 11자리가 업소번호와 다른 등록(11건)은 =를 붙여 번호를 통째로 둔다
- names.txt.gz : 등록 제품명 전부. numbers.json과 같은 차례로 업소마다 한 줄, 제품은 탭으로 나누고 '유형 차례:이름'으로 적는다. 앞 제품과 유형이 같으면 차례를 비운다
- quotes.json  : 인용이 답 원문에 그대로 있는지 맞대 본 자국. answers는 질문/주/AI → 답 본문의 sha256 앞 16자리, items는 추천 항목 slug → 이름과 인용의 sha256 앞 16자리(seal). 원문은 저장소에 없으므로, 원문이 없는 곳에서는 이것으로 인용이 바뀌지 않았는지 본다
- totals.json  : 여기서 센 숫자
docs/잇기_점검.md도 함께 쓴다.

이름 잇기 규칙
1. 이름은 글자와 숫자만 남겨 견준다. 꼭 같으면 same, 항목 이름이 등록 제품명의 맨 앞에 통째로 있으면 in.
2. 이름이 들어 있는 등록이 업소 3곳을 넘으면 상표나 넓은 말로 보고 뺀다. 이 셈은 아래 규칙으로 거르기 전에 한다.
3. 한글이 없는 이름, 4글자가 안 되는 이름은 잇지 않는다. in은 5글자와 두 낱말이 넘어야 하고, 이름이 끝나는 자리에서 낱말도 끝나야 한다(뒤가 '…맛'이나 숫자면 붙어 있어도 된다).
4. 두 낱말까지의 이름이 모두 여러 업소(20곳부터)가 쓰는 흔한 말이면(하루 견과 따위) 뺀다. 5글자까지의 짧은 이름이 서로 다른 회사에 있으면 뺀다.
5. 등록된 식품 유형이 그 항목이 나온 질문의 분야와 맞아야 한다(맥주 질문에서 나온 이름을 팝콘에 잇지 않는다). 첨가물은 잇지 않는다.
6. 생산이 끝났거나 폐업한 날이 적힌 등록, 7년 넘게 고친 적이 없는 등록, 이름에 수출용이라고 적힌 등록은 잇지 않는다.
7. in으로 이은 등록 제품명이 15가지를 넘으면 상표로 보고 뺀다.
8. 사람이 점검 표를 보고 뺀 이름은 DROP에, 이름은 두고 뺀 등록은 DROP_REGS에 까닭과 함께 적는다.
9. 이름에 함량(72% 따위)이 있으면, 다른 함량을 함께 말하는 문장은 인용으로 쓰지 않는다.

세는 법: 한 업소에서 같은 등록 제품에 이어진 이름들은 한 묶음으로 센다(bundles).
"""
import csv
import gzip
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "foodsafety" / "raw"
GENRANK = ROOT / "data" / "genrank"
OUT = ROOT / "data" / "scan"
CHECK = ROOT / "docs" / "잇기_점검.md"

MAX_HOMES, MAX_NAMES, STALE_YEARS, COMMON, SHOW, SHOW_REST, SAY = 3, 15, 7, 20, 24, 12, 140
SEED, PICK = 20261227, 60

DRINK = r"음료|주스|탄산수|액상차|침출차|고형차|커피|두유"
MEAL = r"단백|음료|시리얼|과자|곡류가공품|두류가공품|기타가공품|당류가공품|체중조절|영양|즉석|과\.채가공품"
SWEET = r"빵류|과자|떡류|초콜릿|캔디|당류가공품|코코아|엿|잼|당절임|기타가공품"
TYPES = {  # 질문의 분야 → 맞는 식품 유형
    "products-food": r".", "products-baby-food": MEAL + r"|이유식|조제|떡류|빵류|주스",
    "products-food-coffee": r"커피", "products-food-sake": r"^청주$", "products-food-beer": r"맥주|음료|기타 주류", "products-food-wine": r"과실주",
    "products-food-water": r"음료|탄산수", "products-food-breakfast": MEAL, "products-food-chocolate": r"초콜릿|코코아|캔디|껌|당류가공품|과\.채가공품|기타가공품",
    "products-food-bread": r"빵류", "products-food-snacks": r"과자|견과|어포|어육|수산물가공품|곡류가공품|서류가공품|두류가공품|기타가공품|초콜릿|캔디|빵류|시리얼|식육",
    "products-food-dairy": r"두유|음료|두류가공품|곡류가공품", "products-food-energy-drinks": r"음료|고형차|액상차|기타가공품|당류가공품|수분 및 전해질",
    "products-food-frozen": r"빙과", "products-food-instant": r"면$|즉석|간편조리|만두|곡류가공품|식육함유|떡류|수산물가공품|어묵", "products-food-kimchi": r"^김치$",
    "products-food-makgeolli": r"탁주|약주|청주|과실주|리큐르|증류주|소주|기타 주류", "products-food-spirits": r"소주|증류주|위스키|브랜디|리큐르", "products-food-rtd": r"리큐르|기타 주류|증류주|과실주",
    "products-food-condiments": r"소스|장$|장류|복합조미|케첩|마요네즈|식초|액젓|향신료", "products-food-softdrinks": r"음료|주스|탄산수|액상차|과\.채가공품|추출가공식품",
    "products-food-tea": r"침출차|액상차|고형차|음료", "products-food-rice": r"^쌀$|^찐쌀$", "products-food-souvenirs": SWEET,
    "products-health-vitamins": MEAL + r"|인삼|홍삼|유산균|효소|캔디", "products-health-sports-nutrition": MEAL,
}
TYPES_Q = {  # 분야보다 좁게 볼 질문
    "food-best-general-6": DRINK, "food-instant-best-spicy-ramen": r"면$", "food-instant-best-diet-meal": r"면$|즉석", "food-instant-best-instant-rice": r"즉석|곡류가공품",
    "food-condiments-best-jang": r"간장|장$|장류", "food-condiments-best-pasta-sauce": r"소스", "food-condiments-transactional-seasoning-dashi": r"복합조미|소스|추출가공",
}
DROP = {  # 이름: 까닭
    "노브랜드 제로슈거": "여러 제품에 붙는 말. 에너지 음료를 물은 답의 이름이 아이스티 등록에 이어짐",
    "뉴케어 당플랜": "여러 제품에 붙는 줄 이름. 등록에는 양갱만 있음",
    "맥심 모카골드 마일드": "남은 등록이 상표 회사가 아닌 다른 업소의 것뿐이라 그 제품인지 알 수 없음",
    "문베어 브루잉": "양조장 상표 이름",
    "스타벅스 카페 베로나": "캡슐 커피를 물은 답인데 등록은 커피추출액",
    "웅진 자연은": "여러 제품에 붙는 상표 이름",
    "풀무원 지구식단": "여러 제품에 붙는 상표 이름",
    "카누 에스프레소": "등록에는 말차·밀크티·쇼콜라 라떼만 있어 그 제품인지 알 수 없음",
    "서울단팥빵": "빵집 이름으로 나온 것이라 같은 이름의 등록 제품과 같은지 알 수 없음",
    "공룡알빵": "답은 광주 궁전제과의 빵을 말했는데 등록은 다른 업소의 것",
    "메가커피": "커피 가게 상표 이름",
    "생활맥주": "맥주 가게 상표 이름",
    "리파인커피": "커피 상표 이름",
    "매뉴팩트 커피": "커피 가게 상표 이름",
    "루솔 바로밀": "답은 실온 이유식을 말했는데 등록은 덮밥소스",
    "콘크림스프팝콘": "답에서는 다른 과자의 맛 이름으로 나왔는데 등록은 팝콘",
    "드림 카카오 72%": "이름이 꼭 같은 등록이 상표 회사가 아닌 다른 업소의 것뿐이라 그 제품인지 알 수 없음",
    "학화호도과자": "답은 할머니학화호도과자를 말했는데 꼭 같은 이름의 등록은 이름이 비슷한 다른 업소의 것",
    "별산 스파클링": "답은 오디가 든 막걸리를 말했는데 등록 이름에는 오디가 없음",
    "덴마크 유산균 이야기": "답은 유산균 영양제를 말했는데 등록은 다른 유형의 제품",
    "남양 초코에몽": "답은 가공우유를 말했는데 등록은 이름이 비슷한 초콜릿드링크",
}
DROP_REGS = {  # (이름, 등록 제품명): 까닭. 이름은 두고 이 등록에만 잇지 않는다
    ("카스 프레시", "카스 프레시 아이스"): "답은 카스 프레시를 말했는데 등록은 이름이 이어지는 다른 맥주",
}
NOT_BRAND = {"제로", "제주", "무설탕", "저당", "유기농", "고단백"}  # 첫 낱말이어도 상표로 세지 않는 말

squash = lambda s: re.sub(r"[^0-9a-z가-힣]", "", (s or "").lower())
words = lambda s: [w for w in re.split(r"[^0-9a-z가-힣]+", (s or "").lower()) if w]
firm = lambda s: re.sub(r"㈜|\(주\)|주식회사|농업회사법인|유한회사|\(유\)|\s|\(?제?\s?\d*\s?\S*공장\)?.*$", "", s)


def rows(name):
    with gzip.open(RAW / f"{name}.csv.gz", "rt", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            yield {k: (v or "").strip() for k, v in r.items() if k}


def c005():
    """바코드연계제품정보. 전체 파일이 있으면 그것을, 없으면 쪽 자료를 읽는다."""
    if (RAW / "C005.csv.gz").exists():
        yield from rows("C005")
        return
    for f in sorted((RAW / "C005").glob("*.json.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as g:
            for r in json.load(g):
                yield {k: (v or "").strip() for k, v in r.items()}


def area(addr):
    """주소에서 시도와 시군구만. 꼴이 다르면 빈 글."""
    w = addr.split()
    if not w or not re.search(r"(?:도|시)$", w[0]):
        return ""
    if w[0].startswith("세종"):
        return w[0]
    if len(w) < 2 or not re.search(r"[시군구]$", w[1]):
        return ""
    return " ".join(w[:3] if len(w) > 2 and w[1].endswith("시") and re.search(r"[가-힣]구$", w[2]) else w[:2])


def where(seen):
    """주소에서 센 시군구들(시군구 → 줄 수)을 한 줄로. 여러 곳으로 적힌 업소는 하나로 단정하지 않고 많은 것부터 둘을 적고, 셋부터는 몇 곳인지 붙인다."""
    names = sorted(seen, key=lambda a: (-seen[a], a))
    return ", ".join(names[:2]) + (f" 등 {len(names)}곳" if len(names) > 2 else "")


def allowed(slug, category, kind):
    """이 질문에서 나온 이름을 이 식품 유형의 등록에 이어도 되는지."""
    return bool(re.search(TYPES_Q.get(slug) or TYPES.get(category, r"(?!)"), kind))


def front(name, reg):
    """항목 이름이 등록 제품명의 맨 앞에 통째로 있고, 끝나는 자리에서 낱말도 끝나는지."""
    key, i = squash(name), 0
    text = reg.lower()
    for at, ch in enumerate(text):
        if not squash(ch):
            continue
        if ch != key[i]:
            return False
        i += 1
        if i == len(key):
            rest = text[at + 1:]
            return not rest or not squash(rest[0]) or bool(re.match(r"\d|[^\s]*맛(?![0-9a-z가-힣])", rest))
    return False


def why_not(name, homes, common, firms_same):
    """등록 기록을 보기 전에, 또는 넓이만 보고 뺄 까닭. 없으면 빈 글. homes: 이름이 들어 있는 등록의 업소들, firms_same: 이름이 꼭 같은 등록의 회사들."""
    key = squash(name)
    if name in DROP:
        return "사람이 뺌"
    if len(key) < 4 or not re.search(r"[가-힣]", re.sub(r"\([^)]*\)", "", name)):
        return "짧거나 한글이 없는 이름"
    if not homes:
        return "등록에 없음"
    if len(homes) > MAX_HOMES:
        return "업소 3곳 넘음"
    if len(words(name)) <= 2 and all(common.get(w, 0) >= COMMON for w in words(name)):
        return "흔한 말뿐인 이름"
    if len(key) <= 5 and len(firms_same) > 1:
        return "짧은 이름이 여러 회사에 있음"
    return ""


def kind_of(name, reg_name):
    """same, in, 또는 빈 글(잇지 않음)."""
    if squash(name) == squash(reg_name):
        return "same"
    return "in" if len(squash(name)) >= 5 and len(words(name)) >= 2 and front(name, reg_name) else ""


def body(r):
    """답 본문. 끝에 붙은 출처 목록은 뺀다(build_data.py와 같다)."""
    return re.split(r"\n\[1\] ?\[", r.get("response_text") or "")[0]


def plain(text):
    """인용을 맞대기 위한 글: 굵은 글씨 표시, 출처 번호, 링크 주소를 뺀다(build_data.py와 같다)."""
    return re.sub(r"\s+", " ", re.sub(r"\(https?[^)]*\)|\*\*|\[\d+(?:, ?\d+)*\]", "", text))


def spot(name, text, loose=False):
    """글에서 이름이 있는 자리(시작, 끝). 띄어쓰기와 기호는 보지 않는다. loose면 낱말이 흩어져 있어도 찾는다. 없으면 None."""
    at = [i for i, ch in enumerate(text) if squash(ch)]
    flat = "".join(squash(text[i]) for i in at)
    if len(flat) != len(at):
        return None
    i = flat.find(squash(name))
    if i >= 0:
        return at[i], at[i + len(squash(name)) - 1] + 1
    each = [(flat.find(w), len(w)) for w in words(name)] if loose else []  # 낱말이 모두 이 글에 있는지
    if len(each) < 2 or any(i < 0 for i, _ in each):
        return None
    return at[min(i for i, _ in each)], at[max(i + n for i, n in each) - 1] + 1


def quote(name, text):
    """답에서 그 이름이 나온 말 한 줄과 그 꼴: 문장, 제목(이름뿐인 줄과 바로 뒤 말), 표, 링크(쇼핑 링크 제목), 없음. 그리고 길어서 잘린 쪽(앞은 <, 뒤는 >). 잘라 온 글은 plain(답 본문)에 그대로 들어 있다."""
    dose = set(re.findall(r"\d+(?=%)", name))
    other = lambda s: bool(dose) and not set(re.findall(r"\d+(?=%)", s)) <= dose  # 이 제품이 아닌 다른 함량까지 말하는 문장
    lines = [x for x in (plain(s).strip() for s in re.sub(r"\(https?[^)]*\)|\*\*|\[\d+(?:, ?\d+)*\]", "", text).split("\n")) if x]
    names = list(dict.fromkeys([name, re.sub(r"\s*\([^)]*\)", "", name)]))
    best = None
    for n, loose in [(n, False) for n in names] + [(name, True)]:
        for k, line in enumerate(lines):
            if len(squash(n)) < 2 or not spot(n, line, loose):
                continue
            if line.startswith("|"):
                if other(line):
                    continue
                got = (3, "표", line.strip("| "))
            else:
                line = re.sub(r"^(?:[#>\-*•·\s]+|\d+[.)]\s+)+", "", line)
                if line.startswith("["):  # 쇼핑 링크의 제목
                    got = (4, "링크", line)
                    if best is None or got[0] < best[0]:
                        best = (*got, n, loose)
                    continue
                part = next((s for s in re.split(r"(?<=[.!?])\s+", line) if spot(n, s, loose)), line)
                if other(part):
                    continue
                if len(squash(part)) >= len(squash(n)) + 10:
                    got = (1, "문장", part)
                else:
                    after = lines[k + 1] if k + 1 < len(lines) and not re.match(r"[|#]|[-*•\s]*\[", lines[k + 1]) else ""
                    got = (2, "제목", (line + " " + re.split(r"(?<=[.!?])\s+", after)[0]).strip())
            if best is None or got[0] < best[0]:
                best = (*got, n, loose)
        if best:
            break
    if not best:
        return "", "없음", ""
    (say, n, loose), cut = best[2:], ""
    if len(say) > SAY:
        a, b = spot(n, say, loose) or (0, 0)
        start = 0 if b <= SAY - 40 else say.rfind(" ", 0, max(a - 30, 1)) + 1
        stop = len(say) if len(say) - start <= SAY else max(say.rfind(" ", start, start + SAY), b)
        cut = ("<" if start else "") + (">" if stop < len(say) else "")
        say = say[start:stop].strip()
    return say, best[1], cut


def read_registry():
    """품목보고번호 → (업소번호, 업소 이름, 제품명, 유형, 보고일, 고친 날, 첨가물인지)."""
    return {r["PRDLST_REPORT_NO"]: (r["LCNS_NO"], r["BSSH_NM"], r["PRDLST_NM"], r["PRDLST_DCNM"], r["PRMS_DT"], r["LAST_UPDT_DTM"], r["INDUTY_CD_NM"] == "식품첨가물제조업") for r in rows("I1250")}


def read_barcodes(reg):
    """바코드 → [(품목보고번호, 제품명, 끝난 날)], 번호마다 끝난 날, 업소마다 주소."""
    bars, ended, places, n = defaultdict(dict), {}, defaultdict(Counter), {"I2570": 0, "C005": 0}
    homes = {v[0] for v in reg.values()}
    good = lambda b: re.fullmatch(r"\d{8}|\d{12,14}", b) and len(set(b)) > 2
    for r in c005():
        n["C005"] += 1
        no, end = r["PRDLST_REPORT_NO"], min((d for d in (r["END_DT"], r["CLSBIZ_DT"]) if d), default="")
        if end:
            ended[no] = min(ended.get(no, end), end)
        if no[:11] in homes and area(r["SITE_ADDR"]):
            places[no[:11]][area(r["SITE_ADDR"])] += 1
        if good(r["BAR_CD"]):
            bars[r["BAR_CD"]][no] = r["PRDLST_NM"]
    for r in rows("I2570"):
        n["I2570"] += 1
        if good(r["BRCD_NO"]):
            bars[r["BRCD_NO"]].setdefault(r["PRDLST_REPORT_NO"], r["PRDT_NM"])
    return bars, ended, {k: where(v) for k, v in places.items()}, n


def read_answers():
    """GenRank 답: 질문 글, 추천 항목 slug → {이름, 나온 답들}, 답 수, 언급 수, 측정 주. 질문마다 가장 최근 주만 쓴다."""
    ask, items, n, said, weeks = {}, {}, 0, 0, set()
    for q in sorted(json.loads((GENRANK / "questions_food.json").read_text(encoding="utf-8"))["questions"], key=lambda q: q["slug"]):
        files = sorted((GENRANK / "results" / q["slug"]).glob("*.json"))
        if not files:
            continue
        d = json.loads(files[-1].read_text(encoding="utf-8"))
        ask[q["slug"]] = {"text": d["question"]["text"], "category": d["question"]["categories"][0]}
        model = {m["model_id"]: m["name"] for m in d["models"]}
        weeks.add(d["week_start"])
        for r in d["responses"]:
            if not body(r).strip():
                continue
            n += 1
            said += len(r["entities"])
            for e in r["entities"]:
                it = items.setdefault(e["slug"], {"name": e["name"], "asks": []})
                it["asks"].append((q["slug"], model[r["model_id"]], d["week_start"], body(r)))
    return ask, items, n, said, sorted(weeks)


def link(reg, ended, ask, items, today):
    """추천 항목을 등록 제품에 잇는다. 이은 것과, 뺀 까닭마다의 수를 돌려준다."""
    names, common = defaultdict(list), defaultdict(set)
    for no, v in reg.items():
        names[squash(v[2])].append(no)
        for w in set(words(v[2])):
            if len(common[w]) < COMMON:
                common[w].add(v[0])
    common = {w: len(s) for w, s in common.items()}
    big, out, why = "\n" + "\n".join(names) + "\n", {}, Counter()
    stale = f"{int(today[:4]) - STALE_YEARS}{today[4:]}"
    for slug in sorted(items):
        name, found = items[slug]["name"], []
        key, i = squash(name), -1
        if len(key) >= 4:
            i = big.find(key)
        while i != -1:
            end = big.find("\n", i)
            found += names[big[big.rfind("\n", 0, i) + 1:end]]
            i = big.find(key, end)
        if len(key) == 4:  # 네 글자 이름은 꼭 같은 것만 잇고, 넓이도 꼭 같은 것으로 센다
            found = list(names.get(key, []))
        same = [no for no in found if squash(reg[no][2]) == key]
        bad = why_not(name, {reg[no][0] for no in found}, common, {firm(reg[no][1]) for no in same})
        if bad:
            why[bad] += 1
            continue
        near = [no for no in found if kind_of(name, reg[no][2]) and (name, reg[no][2]) not in DROP_REGS]
        if not near:
            why["이름 앞자리나 낱말이 안 맞음"] += 1
            continue
        fits = [no for no in near if not reg[no][6] and any(allowed(a[0], ask[a[0]]["category"], reg[no][3]) for a in items[slug]["asks"])]
        if not fits:
            why["식품 유형이 질문과 다름"] += 1
            continue
        live = [no for no in fits if no not in ended and reg[no][5] >= stale and "수출" not in reg[no][2]]
        if not live:
            why["끝났거나 오래됐거나 수출용인 등록뿐"] += 1
            continue
        exact = [no for no in live if kind_of(name, reg[no][2]) == "same"]
        use = exact or live  # 꼭 같은 등록이 있으면 그것만 쓴다
        if not exact and len({squash(reg[no][2]) for no in use}) > MAX_NAMES:
            why["이은 제품명 15가지 넘음"] += 1
            continue
        out[slug] = {"name": name, "kind": "same" if exact else "in", "nos": sorted(use, key=lambda no: (reg[no][2], no))}
    return out, dict(sorted(why.items()))


def brands(names):
    """이름들의 상표 수. 첫 낱말이 다르면 다른 상표로 보되, 한쪽 첫 낱말로 다른 쪽 이름이 시작하거나 다른 쪽 이름의 뒤 낱말로 나오면(하이뮨 / 일동후디스 하이뮨) 하나로 묶는다. NOT_BRAND는 세지 않는다."""
    first = sorted({(words(n) or [""])[0] for n in names if (words(n) or [""])[0] not in NOT_BRAND | {""}}, key=lambda w: (len(w), w))
    kept = []
    for w in first:
        whole = [squash(n) for n in names if words(n) and words(n)[0] == w]
        if not any(all(x.startswith(k) for x in whole) for k in kept) and not any(k.startswith(w) for k in kept):
            kept.append(w)
    for w in kept[:]:
        if any(words(n)[0] != w and words(n)[0] in kept and w in words(n)[1:] for n in names if words(n)):
            kept.remove(w)
    return kept


def brand_names(names):
    """brands가 센 상표를 화면에 적을 꼴로: 이름에 적힌 첫 낱말 그대로, 이름이 나온 차례로."""
    kept, out = brands(names), {}
    for n in names:
        w = (words(n) or [""])[0]
        if w in kept:
            out.setdefault(w, re.match(r"\W*(\S+)", n)[1])
    return list(out.values())


LEGAL = r"㈜|\(주\)|주식회사|농업회사법인|영농조합법인|유한회사|\(유\)"
CORE = {"대경사과원예농협음료가공공장": "대경사과원예농협", "(주)삼양패키징광혜원공장": "삼양패키징"}  # 꼬리가 이름에 붙어 있어 규칙으로 떼지 못하는 것


def core(name):
    """업소의 핵심 이름: 등록 이름에서 (주), 주식회사 같은 말과 공장·지점·사업장 꼬리를 뗀 것. 답 본문에 이 글자가 그대로 있는지 찾는 데 쓴다."""
    if name in CORE:
        return CORE[name]
    bare = " ".join(re.sub(LEGAL, " ", name).split())
    return re.sub(r"(?:\s*\(?(?:제\s?)?\d*\s?(?:[가-힣]{2}\s?|(?<=\s)[가-힣]*)?공장\)?|\s+\S*(?:지점|사업장|지사)|\s*F\d+)$", "", bare).strip()


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def seal(item):
    """추천 항목 하나의 이름과 인용 전부에서 만든 자국. 한 글자라도 바뀌면 달라진다."""
    return sha(json.dumps([item["name"], item["asks"]], ensure_ascii=False))


def bundles(book, slugs, h):
    """업소 h에 이은 추천 이름들을, 같은 등록 제품에 이어진 것끼리 한 묶음으로. 묶음마다 slug들. 답이 많은 이름이 앞에 온다. book은 items.json의 items."""
    out = []
    for s in sorted(slugs, key=lambda s: (-len(book[s]["asks"]), len(book[s]["name"]), s)):
        nos, names = {r[1] for r in book[s]["regs"] if r[2] == h}, [s]
        for g in [g for g in out if g[1] & nos]:
            out.remove(g)
            names, nos = g[0] + names, nos | g[1]
        out.append((names, nos))
    return [g[0] for g in out]


def dump(path, table):
    """한 줄에 하나씩 적은 JSON 객체."""
    path.parent.mkdir(parents=True, exist_ok=True)
    one = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    path.write_text("{\n" + ",\n".join(f"{one(k)}:{one(v)}" for k, v in table.items()) + "\n}\n", encoding="utf-8", newline="\n")


def name_lines(reg, by_home, keep, kinds):
    """등록 제품명 전부를 업소마다 한 줄로."""
    out = []
    for h in keep:
        last, row = None, []
        for no in by_home[h]:
            k = kinds[reg[no][3]]
            row.append(("" if k == last else str(k)) + ":" + " ".join(reg[no][2].split()))
            last = k
        out.append("\t".join(row))
    return "\n".join(out) + "\n"


def write(folder, name, table):
    """묶음 하나를 저장한다."""
    if name.endswith(".gz"):
        (folder / name).write_bytes(gzip.compress(table.encode("utf-8"), 9, mtime=0))
    elif name == "totals.json":
        (folder / name).write_text(json.dumps(table, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    else:
        dump(folder / name, table)


def pack(reg, bars, ended, places, n_rows, ask, items, answers, said, weeks, links, why, fetched):
    """묶음들을 만든다: {파일 이름: 표}."""
    size, by_home, home_name = Counter(v[0] for v in reg.values()), defaultdict(list), {}
    for no in sorted(reg):
        by_home[reg[no][0]].append(no)
        home_name[reg[no][0]] = max(home_name.get(reg[no][0], ("", "")), (reg[no][5], reg[no][1]))
    code, coded = {}, set()
    for b in sorted(bars):
        live = sorted((no for no in bars[b] if no in reg and no not in ended), key=lambda no: (reg[no][4], no), reverse=True)
        rest = sorted((no for no in bars[b] if no not in live), key=lambda no: (no in reg, ended.get(no, ""), no), reverse=True)
        no = (live + rest)[0]
        home = lambda x: x[:11] if x[:11] in size else ""
        row = [no, reg[no][2] if no in reg else bars[b][no], home(no)]
        if ended.get(no) or len(live) > 1:
            row.append(ended.get(no, ""))
        if len(live) > 1:
            row.append([[x, home(x)] for x in live[1:]])
        code[b] = row
        coded.update(live)
    of_home = defaultdict(list)
    for slug, x in links.items():
        for h in sorted({reg[no][0] for no in x["nos"]}):
            of_home[h].append(slug)
    linked = {no for x in links.values() for no in x["nos"]}
    keep = sorted(by_home)
    kinds = {k: i for i, k in enumerate(sorted({reg[no][3] for h in keep for no in by_home[h]}))}
    homes, numbers = {}, {}
    for h in keep:
        mine = sorted(by_home[h], key=lambda no: (no not in linked, no not in coded, no in ended, -int(re.sub(r"\D", "", reg[no][4]) or 0), no))
        mine = mine[:max(SHOW, sum(no in linked for no in mine)) if h in of_home else SHOW_REST]
        days = sorted((reg[no][4], no) for no in by_home[h] if re.fullmatch(r"(?:19|20)\d{6}", reg[no][4]))
        homes[h] = {"name": home_name[h][1], "area": places.get(h, ""), "n": size[h], "items": [[reg[no][2], no, kinds[reg[no][3]], int(no in coded), int(no in linked)] for no in mine], "ai": sorted(of_home[h]) if h in of_home else [], **({"old": [reg[days[0][1]][2], days[0][0]], "new": [reg[days[-1][1]][2], days[-1][0]]} if days else {})}
        if h in of_home:  # 발견: AI가 권한 제품의 상표, 그 제품을 권한 답, 그 답 가운데 본문에 업소 이름이 글자 그대로 나온 것
            told = {(q, ai, week): plain(text) for slug in of_home[h] for q, ai, week, text in items[slug]["asks"]}
            homes[h]["found"] = {"brands": brand_names([links[s]["name"] for s in sorted(of_home[h])]), "told": len(told), "named": sorted(list(k) for k, text in told.items() if core(home_name[h][1]) in text)}
        numbers[h] = ",".join(no[11:] if no.startswith(h) else "=" + no for no in by_home[h])
    book, used, whole = {}, set(), {}
    for slug, x in links.items():
        asks = []
        for q, ai, week, text in sorted(items[slug]["asks"]):
            say, how, cut = quote(x["name"], text)
            if say not in plain(text):
                raise SystemExit(f"답 원문에 없는 인용: {x['name']} {q} {week} {ai}")
            whole[f"{q}/{week}/{ai}"] = sha(plain(text))
            asks.append([q, ai, week, say, how] + ([cut] if cut else []))
            used.add(q)
        book[slug] = {"name": x["name"], "kind": x["kind"], "regs": [[reg[no][2], no, reg[no][0]] for no in x["nos"]], "asks": asks}
    files = {"items.json": {"kinds": list(kinds), "questions": {q: ask[q]["text"] for q in sorted(used)}, **{"items": book}}, "numbers.json": numbers, "names.txt.gz": name_lines(reg, by_home, keep, kinds)}
    for d in "0123456789":
        files[f"barcodes/{d}.json"] = {b: r for b, r in code.items() if b[-1] == d}
        files[f"homes/{d}.json"] = {h: v for h, v in homes.items() if h[-1] == d}
    files["quotes.json"] = {"answers": dict(sorted(whole.items())), "items": {k: seal(v) for k, v in book.items()}}
    many = {h: s for h, s in of_home.items() if len(bundles(book, s, h)) > 1}
    wide = {h: s for h, s in many.items() if len(homes[h]["found"]["brands"]) > 1}
    told = {(a[0], a[1], a[2]) for s in wide.values() for slug in s for a in items[slug]["asks"]}
    files["totals.json"] = {
        "questions": len(ask), "answers": answers, "items": len(items), "mentions": said, "linked": len(links), "linked_same": sum(x["kind"] == "same" for x in links.values()), "linked_in": sum(x["kind"] == "in" for x in links.values()),
        "not_linked": why, "homes_ai": len(of_home), "homes_ai_2": len(many), "homes_ai_brands_2": len(wide), "brands_2_told": len(told), "brands_2_named": len({tuple(a) for h in wide for a in homes[h]["found"]["named"]}), "brands_2_homes_unnamed": sum(not homes[h]["found"]["named"] for h in wide),
        "brand_rule": "추천 항목 이름의 첫 낱말이 다르면 다른 상표로 셈. 한쪽 첫 낱말로 다른 쪽 이름이 시작하거나 다른 쪽 이름의 뒤 낱말로 나오면 하나로 묶고, 제로·제주·무설탕·저당·유기농·고단백은 상표로 세지 않음. 한 회사의 다른 제품 이름도 다른 상표로 셀 수 있음",
        "barcodes": len(code), "barcodes_live": sum(r[0] in reg and r[0] not in ended for r in code.values()), "barcodes_ended": sum(r[0] in ended for r in code.values()), "barcodes_to_home": sum(bool(r[2]) for r in code.values()), "homes_by_barcode": len({r[2] for r in code.values() if r[2]}), "homes_by_live_barcode": len({r[2] for r in code.values() if r[2] and r[0] in reg and r[0] not in ended}), "homes_ai_by_live_barcode": len({r[2] for r in code.values() if r[2] in of_home and r[0] in reg and r[0] not in ended}),
        "linked_with_barcode": sum(any(no in coded for no in x["nos"]) for x in links.values()), "homes": len(homes), "homes_with_area": sum(bool(v["area"]) for v in homes.values()), "quotes": sum(len(x["asks"]) for x in book.values()), "quotes_by_shape": dict(sorted(Counter(a[4] for x in book.values() for a in x["asks"]).items())),
        "registry": len(reg), "registry_homes": len(size), "rows": n_rows, "c005_whole": (RAW / "C005.csv.gz").exists(), "week": weeks[-1], "weeks": weeks, "fetched": fetched}
    return files


def write_check(files):
    """이은 쌍에서 씨앗을 고정해 60쌍을 뽑아 표로 쓴다."""
    book, name = files["items.json"]["items"], {h: v["name"] for d in "0123456789" for h, v in files[f"homes/{d}.json"].items()}
    pairs = [(slug, x["name"], r[0], name[r[2]], x["kind"], r[1]) for slug, x in sorted(book.items()) for r in x["regs"]]
    picked = sorted(random.Random(SEED).sample(range(len(pairs)), min(PICK, len(pairs))))
    kind = {"same": "꼭 같음", "in": "들어 있음"}
    rows_ = [f"| {i} | {p[1]} | {p[2]} | {p[3]} | {kind[p[4]]} | {MARK.get((p[0], p[5]), '')} |" for i, p in enumerate((pairs[k] for k in picked), 1)]
    bad = sum(bool(MARK.get((pairs[k][0], pairs[k][5]))) for k in picked)
    CHECK.write_text("\n".join([
        "# 이름 잇기 점검", "",
        "AI 답의 추천 항목과 식약처 등록 제품명을 이름으로 이은 쌍에서 무작위로 뽑아 눈으로 훑은 표입니다. `python scripts/build_scan.py`가 다시 만듭니다.", "",
        f"- 측정 주: {files['totals.json']['week']} (출처: GenRank.com), 등록 기록을 받은 날: {files['totals.json']['fetched']}",
        f"- 이은 항목 {len(book)}개, 쌍 {len(pairs)}개 가운데 {len(picked)}쌍 (씨앗 {SEED})",
        f"- 틀려 보이는 쌍: {bad}개",
        f"- 뽑기 전에 이은 항목 전체를 답의 말과 함께 훑어 의심스러운 이름 {len(DROP)}개를 먼저 뺐습니다(아래). 그래서 위 숫자는 규칙만 썼을 때의 틀린 비율이 아닙니다.",
        "- 이름만 보고 이은 것입니다. 포장의 품목보고번호와 맞대 본 것은 아닙니다.", "",
        "| | AI가 권한 이름 | 등록 제품명 | 등록 업소 | 이은 방법 | 틀려 보임 |", "|---:|---|---|---|---|---|", *rows_, "",
        "## 사람이 보고 뺀 이름", "", *[f"- {k}: {v}" for k, v in DROP.items()], "",
        "## 이름은 두고 뺀 등록", "", *[f"- {a} → {b}: {v}" for (a, b), v in DROP_REGS.items()], "",
        "## 인용을 뺀 규칙", "", "- 이름에 함량(72% 따위)이 있으면, 다른 함량을 함께 말하는 문장은 그 제품의 인용으로 쓰지 않습니다. 예: ‘넛츠그린 무설탕 다크 초콜릿 90%’에 붙었던, 72%를 좋게 말한 문장.", ""]), encoding="utf-8", newline="\n")
    return pairs


MARK = {}  # 점검 표에서 틀려 보인 쌍: (slug, 품목보고번호): 까닭


def build():
    meta = json.loads((RAW / "I1250.meta.json").read_text(encoding="utf-8"))["fetched"][:10]
    reg = read_registry()
    bars, ended, places, n_rows = read_barcodes(reg)
    ask, items, answers, said, weeks = read_answers()
    links, why = link(reg, ended, ask, items, weeks[-1].replace("-", ""))
    return pack(reg, bars, ended, places, {"I1250": len(reg), **n_rows}, ask, items, answers, said, weeks, links, why, meta)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not (RAW / "I1250.csv.gz").exists() or not (GENRANK / "results").is_dir():
        print("원본이 없습니다. fetch_foodsafety.py와 fetch_genrank_food.py를 먼저 실행하세요. 사이트만 만들려면 저장소의 data/scan/을 쓰면 됩니다.", file=sys.stderr)
        return 1
    files = build()
    for name, table in files.items():
        write(OUT, name, table)
    write_check(files)
    print(json.dumps(files["totals.json"], ensure_ascii=False, indent=1))
    print(f"합친 크기 {sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()):,}바이트")
    return 0


if __name__ == "__main__":
    sys.exit(main())
