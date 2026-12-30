"""data/genrank/results/(GenRank 답 원문)와 data/makers.json(손으로 확인한 제조원)을 맞대어 data/siblings.json을 만든다.

세는 법
- 답 하나 = 한 질문을 한 주에 AI 하나에게 물어 받은 답. 빈 답은 뺀다.
- "함께 권했다" = GenRank가 답마다 뽑아 둔 추천 항목(entities)에 두 제품이 다 있다. 쇼핑 링크 제목에만 있는 이름은 세지 않는다.
- 형제 = 상표가 다르고, 등록된 번호 앞 11자리가 같다(식품·건강기능식품). 화장품은 번호가 없어 제조업자 회사 이름이 같은지만 본다.
- 주마다 달라진 것 = 그 주에 함께 불린 쌍을 바로 앞 주와 견준다(weekly).
- 컵커피와 단백질 음료(judged)는 추천 항목의 이름만으로 맛을 알 수 없어, 사람이 답 본문을 읽고 가린 data/judged.json으로 센다. 적힌 글이 본문에 없으면 멈춘다.
- 상표 편수도 쌍 편수와 같은 판정으로 센다(called). 그래서 쌍 편수가 그 두 상표의 편수보다 클 수 없다.
- 놀이의 판(play) = 분야와 측정 주마다 많게는 열 장. 그 주에 AI가 이름을 부른 제품이 먼저이고, 모자란 자리는 앞 주들에 부른 제품이 채운다. 번호를 직접 조회했거나 실물 포장에서 읽은 등록만 쓴다.
- "그 말을 했다" = 제조원, 위탁 생산, OEM, 같은 공장·수원지 같은 말이 답에 있다(SAID).
화면의 숫자는 모두 여기서 나온 값이다. data/siblings.json은 손으로 고치지 않는다.
"""
import json
import re
import sys
from collections import Counter
from datetime import date, timedelta
from itertools import combinations
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import htfs  # noqa: E402
import scan_join  # noqa: E402
from build_scan import core  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "data" / "genrank" / "results"
OUT = ROOT / "data" / "siblings.json"
SAME = re.compile(r"(?:같은|동일(?:한)?) ?(?:공장|수원지|제조|물[을이])")
SAID = re.compile(r"제조원|제조업소|OEM|ODM|위탁 ?(?:생산|제조)|(?:같은|동일(?:한)?) ?(?:공장|수원지|제조|회사|물[을이])|한국콜마|코스맥스|노바렉스|빅마마씨푸드|놀이터컴퍼니|에프엔비|함소아|같은 ?(?:업체|업소)")
SOURCE_TALK = re.compile(r"수원지|취수원|제조원|OEM|제조사|공장")


def body(r):
    """답 본문. 끝에 붙은 출처 목록은 뺀다."""
    return re.split(r"\n\[1\] ?\[", r.get("response_text") or "")[0]


def plain(text):
    """인용을 맞대기 위한 글: 굵은 글씨 표시, [1, 2] 출처 번호, 링크 주소를 뺀다."""
    text = re.sub(r"\(https?[^)]*\)|\*\*|\[\d+(?:, ?\d+)*\]", "", text)
    return re.sub(r"\s+", " ", text)


def load_answers(slug):
    out = []
    for f in sorted((RESULTS / slug).glob("*.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        names = {m["model_id"]: m["name"] for m in j["models"]}
        for r in j["responses"]:
            if body(r).strip():
                out.append({"q": slug, "text_q": j["question"]["text"], "category": j["question"]["categories"][0], "week": j["week_start"], "ai": names[r["model_id"]], "body": body(r), "ents": r["entities"]})
    return out


def blanks(slug):
    """받았지만 글이 비어 있어 세지 않은 답의 수."""
    return sum(not body(r).strip() for f in (RESULTS / slug).glob("*.json") for r in json.loads(f.read_text(encoding="utf-8"))["responses"])


def hits(member, answer):
    """이 답이 추천 항목으로 꺼낸 그 제품의 항목들. exclude에 걸리는 이름(다른 곳에서 만드는 갈래)은 뺀다."""
    return [x for x in answer["ents"] if re.search(member["entity"], x["name"]) and not (member["exclude"] and re.search(member["exclude"], x["name"]))]


def key_of(reg):
    """형제를 가르는 열쇠. 번호가 있으면 앞 11자리, 없으면 제조업자 회사 이름."""
    return reg["no"] or re.sub(r"㈜|\(주\)|주식회사|\s", "", reg["maker"])


def shared(a, b):
    """두 제품이 함께 가진 열쇠. 없으면 None. count가 false인 기록(나중에 더 찾은 곳)은 보여 주기만 하고 세는 데 쓰지 않는다."""
    mine = {key_of(r) for r in b["regs"] if r.get("count", True)}
    return next((key_of(r) for r in a["regs"] if r.get("count", True) and key_of(r) in mine), None)


def flavor(member, reg_name):
    """제품 줄 이름(연두링, 연두 비법육수링)과 띄어쓰기를 뗀 맛 이름. 줄 이름만 다른 같은 맛의 등록을 찾는 데 쓴다."""
    return re.sub(r"[^0-9A-Za-z가-힣+]", "", re.sub(member.get("lines") or r"(?!)", "", reg_name))


def read_judged(answers):
    """사람이 가린 기록을 답 본문과 맞대어 읽는다. said: {(질문, 주, AI): {번호 앞 11자리: {상표: 뒤 번호들}}}, alone: 그 제품만 말한 답, unsure: 가리지 못한 답과 그 글, talk: 제조사를 말한 답. 본문에 없는 글이나 등록 근거(tails)가 없는 줄이 하나라도 있으면 멈춘다."""
    book = json.loads((ROOT / "data" / "judged.json").read_text(encoding="utf-8"))
    text = {(a["q"], a["week"], a["ai"]): a["body"].replace("\\", "") for v in answers.values() for a in v}
    where, said, alone, unsure, talk = lambda r: (r["q"], r["week"], r["ai"]), {}, set(), {}, set()
    for r in book["rows"] + book["alone"] + book["maker_talk"]:
        bits = [t for s in r.get("say", {}).values() for t in s["text"]] + r.get("unsure", []) + ([r["text"]] if "text" in r else [])
        lost = [t for t in bits if t not in text.get(where(r), "")]
        if lost:
            raise SystemExit(f"사람이 가린 글이 답 원문에 없습니다: {where(r)} {lost}")
        bare = [m for m, s in r.get("say", {}).items() if not s["tails"]]
        if bare:
            raise SystemExit(f"등록 근거(뒤 번호)가 없는 판정입니다: {where(r)} {bare}")
        if "say" in r:
            said.setdefault(where(r), {})[r["key"]] = {m: s["tails"] for m, s in r["say"].items()}
        elif "member" in r:
            alone.add((*where(r), r["member"]))
        else:
            unsure.setdefault(where(r), []).extend(r["unsure"]) if "unsure" in r else talk.add(where(r))
    return {"through": book["through"], "said": said, "alone": alone, "unsure": unsure, "talk": talk}


def loosely(member, answer):
    """제품 이름의 추천 항목. 없으면 상표만 적힌 항목(빙그레 - 더단백)."""
    return hits(member, answer) or hits({"entity": member.get("named", member["entity"]), "exclude": member["exclude"]}, answer)


def called(book, member, answer):
    """이 답이 그 상표를 꺼낸 추천 항목. 상표만 적힌 항목은 사람이 본문을 읽고 그 제품이라고 가린 답에서만 센다."""
    at = (answer["q"], answer["week"], answer["ai"])
    read = (*at, member["id"]) in book["alone"] or any(member["id"] in s for s in book["said"].get(at, {}).values())
    return loosely(member, answer) if read else hits(member, answer)


def judged_item(book, member, key, answer):
    """이 답이 그 번호의 제품으로 꺼낸 추천 항목. 사람이 읽은 주까지는 judged.json을, 그 뒤 주는 항목 이름이 제품까지 또렷할 때(exact)만 따른다."""
    clear = [x for x in hits(member, answer) if re.search(member["exact"].get(key, r"(?!)"), x["name"])]
    if answer["week"] > book["through"]:
        return clear
    if member["id"] not in book["said"].get((answer["q"], answer["week"], answer["ai"]), {}).get(key, {}):
        return []
    found = clear or loosely(member, answer)
    if not found:
        raise SystemExit(f"사람이 가린 제품의 추천 항목이 없습니다: {member['name']} {answer['week']} {answer['ai']}")
    return found


def one_place(book, member, key, answer):
    """그 답이 말한 제품이 이 번호 한 곳에만 올라 있는지."""
    tails = book["said"].get((answer["q"], answer["week"], answer["ai"]), {}).get(key, {}).get(member["id"], [])
    taste = {r["taste"] for r in member["regs"] if r["no"] == key and r["tail"] in tails}
    return bool(taste) and all(r["no"] == key for r in member["regs"] if r["taste"] in taste)


PLAY = {"cards": 10, "numbers": 4, "each": {1: 4, 2: 3, 3: 2, 4: 2}, "levels": ("direct", "label")}  # 놀이의 판: 많게는 열 장. 형제가 되는 번호가 셋이나 넷이면 둘씩, 둘이면 셋씩, 하나면 넷
TASTE = {  # 분야마다 맛을 가르는 말. 인용이 말한 맛과 번호를 본 등록 이름의 맛이 다르면 카드에 적는다. '멸치를 쓴'처럼 재료로 말한 것은 맛으로 보지 않는다
    "coin": r"멸치디포리|멸치다시마|다시마표고|표고|(?<!모두의)야채|한우|사골|황태|바지락|해물|꽃게|멸치(?![를와을])",
    "protein": r"바닐라|모카|초코|초콜릿|바나나|고소한맛(?!입)|커피|카라멜|밀크쉐이크",
    "coffee": r"바닐라라떼|돌체라떼|카페라떼|에스프레소라떼|라떼|모카|너티|볼드|마일드|아인슈페너",
}


def tastes(field, text):
    """글이 말한 맛들. 띄어쓰기와 가운뎃점은 보지 않는다."""
    return list(dict.fromkeys(x.replace("초콜릿", "초코").removesuffix("맛") for x in re.findall(TASTE[field], re.sub(r"[\s·]", "", text))))


def taste_note(field, text, reg):
    """인용이 말한 맛이 번호를 본 등록 이름의 맛과 하나도 겹치지 않으면 그 말. 겹치거나 맛을 말하지 않았으면 빈 글."""
    said = tastes(field, text)
    return f"AI가 말한 것은 {'·'.join(said)} 맛이고, 번호를 본 등록 이름은 {reg}입니다." if said and not set(said) & set(tastes(field, reg)) else ""


def called_cups(book, members, answer):
    """이 답이 이름을 부른 컵커피나 단백질 음료: {(제품 id, 맛 이름)}. 사람이 가린 답은 judged.json의 뒤 번호로, 나머지는 추천 항목의 이름이 등록 제품 하나로 또렷이 이어질 때만. 가리지 못했다고 적은 상표는 그 답에서 뺀다."""
    squash = lambda x: re.sub(r"[^0-9A-Za-z가-힣+]", "", x)
    at, out = (answer["q"], answer["week"], answer["ai"]), set()
    for key, say in book["said"].get(at, {}).items():
        out |= {(m["id"], r["taste"]) for m in members for r in m["regs"] if r["no"] == key and r["tail"] in say.get(m["id"], [])}
    doubt = [line for line in answer["body"].replace("\\", "").split("\n") if any(t in line for t in book["unsure"].get(at, []))]
    for m in members:
        if any(m["brand"] in line or re.search(m["entity"], line) for line in doubt):
            continue
        for x in hits(m, answer):
            words = [w for w in map(squash, x["name"].replace("컵커피", " ").split()) if w]
            tastes = {r["taste"] for r in m["regs"] if words and all(w in squash(r["label"]) for w in words)}
            if len(tastes) == 1:
                out.add((m["id"], tastes.pop()))
    return out


def siblings(a, b):
    """놀이에서 뒤집은 두 컵이 형제인지. 쌍을 세는 규칙과 같다: 상표가 다르고 번호 앞 11자리가 같다."""
    return a["brand"] != b["brand"] and key_of(a) == key_of(b)


def meets(cards):
    """카드들을 섞어 하나씩 뒤집을 때 언제, 어느 번호에서 처음 형제가 만나는지 모든 경우를 센 몫: ({몇 번째: 확률}, {번호: 확률}). 만나지 않는 경우가 있으면 앞의 0에 든다."""
    when, where, n = {}, {}, len(cards)
    for k in range(n + 1):
        for group in combinations(range(n), k):  # 먼저 뒤집은 k장. 이 안에서는 아직 만나지 않았다
            if any(siblings(cards[a], cards[b]) for a, b in combinations(group, 2)):
                continue
            if k == n:
                when[0] = when.get(0, 0) + 1.0
            for i in set(range(n)) - set(group):
                if any(siblings(cards[i], cards[g]) for g in group):
                    p = 1 / comb(n, k) / (n - k)
                    when[k + 1] = when.get(k + 1, 0) + p
                    where[cards[i]["no"]] = where.get(cards[i]["no"], 0) + p
    return dict(sorted(when.items())), where


def play(makers, book, answers, fields):
    """놀이의 판을 분야와 측정 주마다 짠다. 무엇을 놓을지와 AI의 한 줄은 data/play.json, 번호의 근거는 makers.json에서 온다.

    카드 하나 = 제품 하나와 번호 하나. 직접 조회했거나(direct) 실물 포장에서 읽은(label) 등록만 쓰고, 나중에 더 찾아 세지 않는 등록(count가 false)은 뺀다.
    형제 규칙은 사이트와 같다: 상표가 다르고 번호 앞 11자리가 같다. 판마다 형제가 되는 번호를 많게는 넷 섞고, 고른 번호마다 상표가 둘 이상 들어 어떤 차례로 뒤집어도 끝난다.
    """
    members, cards, decks = {m["id"]: m for m in makers["members"]}, [], []
    for deck in json.loads((ROOT / "data" / "play.json").read_text(encoding="utf-8"))["decks"]:
        f, ans, mine = fields[deck["field"]], answers[deck["q"]], []
        when = {}  # 가린 답이 있는 분야: 맛마다 AI가 이름을 부른 주
        if f.get("judged"):
            for a in ans:
                for who in called_cups(book, [m for m in members.values() if m["field"] == f["id"]], a):
                    when.setdefault(who, set()).add(a["week"])
        for it in deck["items"]:
            m = members[it["member"]]
            for s in it["says"]:
                if not re.search(it["word"], s["text"]) or not any(s["text"] in plain(a["body"]) for a in ans if (a["week"], a["ai"]) == (s["week"], s["ai"])):
                    raise SystemExit(f"놀이의 인용이 원문에 없거나 그 제품을 말하지 않습니다: {it['label']} {s}")
            for no, tail in it["on"].items():
                r = next((r for r in m["regs"] if (r["no"], r["tail"]) == (no, tail)), None)
                if r is None or r["level"] not in PLAY["levels"] or not r.get("count", True):
                    raise SystemExit(f"놀이에 쓸 수 없는 등록입니다: {it['label']} {no}-{tail}")
                weeks = when.get((m["id"], r["taste"]), set()) if f.get("judged") else {a["week"] for a in ans if any(re.search(it["said"], x["name"]) for x in hits(m, a))}
                care, other = [], bool(r.get("elsewhere"))
                other = other or len({x["no"] for x in m["regs"] if x["taste"] == r["taste"]} | set(it["on"])) > 1
                if other:
                    care.append(f"같은 이름이 다른 번호로도 올라 있습니다. 내 {f['pack']}의 번호는 뒷면에서 확인하세요.")
                if r.get("note", "").startswith("등록 이름에는"):
                    care.append(r["note"].split(".")[0].replace("없음", "없습니다") + ". 제품 이름이 같아 이었습니다.")
                mine.append({"id": len(cards), "weeks": weeks, "first": min(s["week"] for s in it["says"])})
                cards.append({"field": f["id"], "member": m["id"], "brand": m["brand"], "name": m["name"], "label": it["label"], "reg": r["reg_name"], "no": no, "tail": tail, "maker": r["maker"], "level": r["level"], "checked": r["checked"], "other": other, "care": " ".join(care), "says": [{**{k: s[k] for k in ("week", "ai", "text")}, "q": deck["q"], "note": taste_note(f["id"], s["text"], r["reg_name"])} for s in it["says"]]})
        boards, used = [], set()
        for w in f["weeks"]:
            here = [c for c in mine if c["first"] <= w and any(x <= w for x in c["weeks"])]
            last = {c["id"]: max(x for x in c["weeks"] if x <= w) for c in here}
            rank = lambda i: (last[i] != w, i in used, -date.fromisoformat(last[i]).toordinal(), i)  # 이 주에 권한 것부터, 그다음은 앞 판에 없던 것부터
            homes = {}
            for i in last:
                homes.setdefault(cards[i]["no"], []).append(i)
            shared = sorted((no for no, x in homes.items() if len({cards[i]["brand"] for i in x}) > 1), key=lambda no: (-len({cards[i]["brand"] for i in homes[no] if last[i] == w}), no in {cards[i]["no"] for i in used}, min(map(rank, homes[no]))))[:PLAY["numbers"]]
            if not shared:
                continue  # 형제가 만날 수 없는 주에는 판을 짜지 않는다
            kin = []
            for no in shared:
                pool, got = sorted(homes[no], key=rank), []
                while pool and len(got) < PLAY["each"][len(shared)]:  # 상표가 덜 나온 것부터. 번호가 하나뿐이면 같은 상표 둘도 섞어 헷갈리게 두되, 마지막 자리까지 상표가 하나면 다른 상표를 넣는다
                    have = Counter(cards[i]["brand"] for i in got)
                    stuck = lambda i: len(got) == PLAY["each"][len(shared)] - 1 and set(have) == {cards[i]["brand"]}
                    pick = min(pool, key=lambda i: (stuck(i), have[cards[i]["brand"]] if len(shared) > 1 else 0, rank(i)))
                    got.append(pick)
                    pool.remove(pick)
                kin += got
            wide = [no for no in shared if len({cards[i]["brand"] for i in homes[no]}) > PLAY["each"][len(shared)]]
            if len(shared) == PLAY["numbers"] and wide:  # 한 번호에 상표가 셋이면 셋째도 넣어 만나는 둘을 늘린다
                have = {cards[i]["brand"] for i in kin if cards[i]["no"] == wide[0]}
                kin.append(min((i for i in homes[wide[0]] if cards[i]["brand"] not in have), key=rank))
            rest = sorted((i for i in last if cards[i]["no"] not in shared), key=rank)[:PLAY["cards"] - len(kin)]
            used = set(kin + rest)
            say = lambda i: max(k for k, s in enumerate(cards[i]["says"]) if s["week"] <= w)
            kinds, named = ({cards[i]["label"] for i in used if last[i] == w or old} for old in (True, False))  # 같은 이름을 번호마다 놓으므로 제품 수는 장 수보다 적을 수 있다
            boards.append({"week": w, "cards": [{"card": i, "last": last[i], "say": say(i)} for i in kin + rest], "n": len(used), "kinds": len(kinds), "named": len(named), "before": len(kinds - named), "numbers": len(shared)})
        decks.append({"field": f["id"], "name": f["name"], "shape": f["shape"], "pack": f["pack"], "q": deck["q"], "boards": boards[::-1]})
    return {"cards": cards, "decks": decks}


def places(member, name):
    """AI가 말한 이름의 낱말이 모두 들어 있는 등록 제품과, 맛 이름이 그와 같은 다른 등록까지 본 번호 전부. 하나도 못 이으면 빈 집합."""
    squash = lambda x: re.sub(r"[^0-9A-Za-z가-힣+]", "", x)
    words = [squash(w) for w in name.split() if squash(w)]
    tastes = {flavor(member, r["reg_name"]) for r in member["regs"] if words and all(w in squash(r["label"]) for w in words)}
    return {key_of(r) for r in member["regs"] if flavor(member, r["reg_name"]) in tastes}


def firm(name):
    """회사 이름만 남긴다: (주)·주식회사와 뒤에 붙은 공장·업소 이름(기흥공장, F1)을 뗀다."""
    name = re.sub(r"㈜|\(주\)|주식회사|\(유\)|유한회사", " ", name).strip()
    name = re.sub(r"(?:\s+\S*공장|\s*F\d+)$", "", name)
    return re.sub(r"\s", "", name)


def made_by(maker, seller):
    """만든 곳과 파는 곳의 사이."""
    if firm(maker) != firm(seller):
        return "만든 곳과 파는 곳이 다름"
    return "파는 회사의 공장에서 만듦" if "공장" in maker else "파는 회사가 직접 만듦"


def health_judge(members, products, queries):
    """건강기능식품은 같은 상표도 제품마다 만든 곳이 다르다. AI가 말한 이름마다 어느 제품인지 가려 {이름: (상태, 번호 앞 11자리)}를 만드는 함수를 돌려준다."""
    def judge(m, name):
        brand = next(b for b in queries["brands"] if re.search(b["names"], m["name"]) or b["brand"] in m["name"])
        regs = [{"name": r["reg_name"], "no": r["no"]} for r in m["regs"]] + [p for p in products if p["brand"] == brand["brand"]]
        return htfs.resolve(name, regs, brand, queries["drop"])
    return judge


def slugify(name):
    return re.sub(r"[^0-9A-Za-z가-힣]+", "-", name).strip("-")


def problems(old, new):
    """전보다 자료가 줄었거나 비었으면 까닭을 적는다. 하나라도 있으면 전에 만든 파일을 그대로 둔다."""
    out = []
    for fid, f in new["fields"].items():
        if not f["n"]:
            out.append(f"{f['name']}: 답이 없음")
        before = (old or {}).get("fields", {}).get(fid)
        if before and f["n"] < before["n"]:
            out.append(f"{f['name']}: 답이 {before['n']}편에서 {f['n']}편으로 줄었음")
        gaps = [w for w in f["weeks"] if w not in f["by_week"]]
        if gaps:
            out.append(f"{f['name']}: 답이 빈 주 {gaps}")
    return out


def weekly(fields, pairs):
    """주마다 함께 불린 쌍과, 앞 주와 달라진 것. 첫 화면의 달라진 것, /week/, feed.xml이 모두 이 표에서 나온다.

    first: 처음 함께 불린 쌍, again: 앞 주에는 없다가 다시 불린 쌍, left: 앞 주에는 있었는데 빠진 쌍, moves: 두 주 모두 있고 편수가 달라진 쌍.
    그 주에 처음 세기 시작한 분야의 쌍은 견줄 앞 주가 없어 opened에 따로 둔다.
    star(이번 주의 형제): 그 주에 가장 많은 답이 함께 권한 쌍. 앞 주에 건 쌍은 다른 쌍이 있으면 쉰다. 편수가 같으면 그때까지 덜 나온 쌍.
    """
    out, weeks = [], sorted({w for f in fields.values() for w in f["weeks"]})
    count = {w: Counter(s for s, p in pairs.items() for r in p["rows"] if r["week"] == w) for w in weeks}
    for i, w in enumerate(weeks):
        now, was = count[w], count[weeks[i - 1]] if i else Counter()
        past = {s for x in weeks[:i] for s in count[x]}
        fresh = [s for s in now if s not in was]
        opened = [s for s in fresh if fields[pairs[s]["field"]]["weeks"][0] == w]
        rest = [s for s in now if not pairs[s].get("behind") and (not out or s != out[-1]["star"])] or list(now)
        total = lambda s: sum(count[x][s] for x in weeks[:i + 1])
        out.append({
            "week": w, "before": weeks[i - 1] if i else "", "n": sum(f["by_week"][w]["n"] for f in fields.values() if w in f["by_week"]), "sib": sum(f["by_week"][w]["sib"] for f in fields.values() if w in f["by_week"]),
            "pairs": [{"slug": s, "n": now[s]} for s in sorted(now, key=lambda s: (-now[s], s))], "count": len(now), "opened": sorted(opened),
            "first": sorted(s for s in fresh if s not in past and s not in opened), "again": sorted(s for s in fresh if s in past), "left": sorted(s for s in was if s not in now),
            "moves": [{"slug": s, "was": was[s], "now": now[s]} for s in sorted(now) if s in was and was[s] != now[s]],
            "star": min(rest, key=lambda s: (-now[s], total(s), s)) if now else ""})
        out[-1].update({"n_" + k: len(out[-1][k]) for k in ("opened", "first", "again", "left", "moves")})
        out[-1]["changed"] = sum(len(out[-1][k]) for k in ("first", "again", "left", "moves"))
    return out[::-1]


def priced(pairs):
    """한 답 안에서 한 알 값을 둘 다 적은 쌍 가운데 값 차이가 가장 큰 것. 값은 인용한 문장에서 읽는다."""
    out = []
    for p in pairs.values():
        cost = [re.search(r"(\d[\d,]*)원/알", p["quote_" + s]["text"]) for s in "ab"]
        if p["one_answer"] and all(cost):
            low, high = sorted(int(c[1].replace(",", "")) for c in cost)
            out.append({"slug": p["slug"], "low": low, "high": high, "gap": high - low, "times": round(high / low, 1)})
    return max(out, key=lambda x: x["gap"], default=None)


def health_numbers(members, products):
    """건강기능식품 번호는 손으로 이었더라도 식약처 API 응답에 같은 번호와 업소가 있어야 한다. 없는 것의 목록."""
    have = {(p["no"], p["tail"].lstrip("0")): key_of({"no": "", "maker": p["maker"]}) for p in products}
    return [f"{m['name']} {r['no']}{r['tail']}" for m in members for r in m["regs"] if have.get((r["no"], r["tail"].lstrip("0"))) != key_of({"no": "", "maker": r["maker"]})]


def build(makers):
    members = {m["id"]: m for m in makers["members"]}
    for m in members.values():
        for r in m["regs"]:
            r["taste"] = flavor(m, r["reg_name"])
    answers = {q: load_answers(q) for f in makers["fields"] for q in f["questions"]}
    faces = {frozenset((x["a"], x["b"])): x for x in makers["faces"]}
    book = read_judged(answers)
    latest = max(a["week"] for v in answers.values() for a in v)
    store = htfs.read("products.json", {"products": [], "fetched": ""})
    lost = health_numbers([m for f in makers["fields"] if f["by_product"] for m in makers["members"] if m["field"] == f["id"]], store["products"])
    if lost:
        raise SystemExit("식약처 API 응답에 없는 건강기능식품 번호입니다: " + ", ".join(lost))
    judge = health_judge(members, store["products"], htfs.read("queries.json", {}))
    data = {"htfs": {"n": len(store["products"]), "fetched": store["fetched"], "same": sum(r["state"] == "같음" for r in htfs.read("compare.json", {"rows": []})["rows"]), "rows": len(htfs.read("compare.json", {"rows": []})["rows"])}, "latest_week": latest, "fields": {}, "questions": {}, "pairs": {}, "members": {}, "families": {}, "cousins": [], "real": [], "pending": makers["pending"], "companies": makers["companies"], "extra_numbers": makers["extra_numbers"]}

    for f in makers["fields"]:
        ans = [a for q in f["questions"] for a in answers[q]]
        mine = [m for m in makers["members"] if m["field"] == f["id"]]
        for m in mine:
            found = [(a, called(book, m, a)) for a in ans]
            found = [(a, h) for a, h in found if h]
            names = Counter((x["slug"], x["name"]) for _, h in found for x in h)
            data["members"][m["id"]] = {**{k: m[k] for k in ("id", "field", "name", "brand", "seller", "seller_note", "regs")}, "n": len(found), "ais": len({a["ai"] for a, _ in found}), "gr": names.most_common(1)[0][0][0] if names else "", "photo": m.get("photo"), "listing": m.get("listing"), "aka": m.get("aka", []), "ml": m.get("ml", {})}
        together, slugs, sole = set(), [], set()
        judged = f.get("judged")
        if judged:  # 번호를 둘 넘게 함께 가진 상표가 있어, 견줄 번호를 인용과 함께 적어 둔다
            todo = [(members[x["a"]], members[x["b"]], x["key"]) for x in makers["faces"] if members[x["a"]]["field"] == f["id"]]
        else:
            todo = [(a, b, shared(a, b)) for a, b in combinations(mine, 2) if a["brand"] != b["brand"]]
        for a, b, k in todo:
            if not k:
                continue
            face = faces.get(frozenset((a["id"], b["id"])))
            if face is None:
                raise SystemExit(f"makers.json의 faces에 {a['name']} × {b['name']}의 인용이 없습니다.")
            left, right = members[face["a"]], members[face["b"]]
            if f["by_product"]:  # 상표가 아니라 제품으로: 말한 이름이 둘 다 이 번호의 제품으로 가려질 때만
                named = lambda m, x: [h for h in hits(m, x) if judge(m, h["name"]) == ("product", k)]
            elif judged:
                named = lambda m, x: judged_item(book, m, k, x)
            else:
                named = hits
            both = [i for i, x in enumerate(ans) if named(left, x) and named(right, x)]
            together |= set(both)
            sole |= {i for i in both if one_place(book, left, k, ans[i]) and one_place(book, right, k, ans[i])} if judged else {i for i in both if all(places(m, h["name"]) == {k} for m, h in ((left, named(left, ans[i])[0]), (right, named(right, ans[i])[0])))}
            rows = [{"q": ans[i]["q"], "week": ans[i]["week"], "ai": ans[i]["ai"], "a": named(left, ans[i])[0], "b": named(right, ans[i])[0]} for i in both]
            for r in rows:
                for s in "ab":
                    r[s] = {n: r[s][n] for n in ("name", "slug", "rank")}
            quotes = {}
            for s in "ab":
                q = face["quote_" + s]
                src = next((x for x in answers[q["q"]] if x["week"] == q["week"] and x["ai"] == q["ai"] and q["text"] in plain(x["body"])), None)
                if src is None:
                    raise SystemExit(f"인용이 원문에 없습니다: {q}")
                quotes[s] = {**q, "same": False}
            spoken = re.sub(r"\s+", " ", quotes["a"]["text"] + " / " + quotes["b"]["text"])
            for bit in re.findall(r"“([^”]+)”|(\d[\d,]*원)", face["hook"]):  # 한 줄 소개의 따옴표와 값은 인용 원문에 그대로 있어야 한다
                if (bit[0] or bit[1]) not in spoken:
                    raise SystemExit(f"한 줄 소개가 인용과 다릅니다: {bit}")
            one = all(quotes["a"][x] == quotes["b"][x] for x in ("q", "week", "ai"))
            slug = f"{slugify(left['name'])}-{slugify(right['name'])}"
            slugs.append(slug)
            def pick(m, tail):  # 인용이 가리키는 바로 그 제품의 등록 기록
                got = [r for r in m["regs"] if key_of(r) == k and r["tail"] == tail]
                if len(got) != 1:
                    raise SystemExit(f"{m['name']}: 뒤 번호 {tail!r}인 등록 기록이 하나가 아닙니다.")
                return got[0]
            for s, m in (("a", left), ("b", right)):  # 견준 제품 이름도 그 답 원문에 있어야 한다
                q = quotes[s]
                if not any(face["said_" + s] in plain(x["body"]) for x in answers[q["q"]] if x["week"] == q["week"] and x["ai"] == q["ai"]):
                    raise SystemExit(f"AI가 말한 이름이 원문에 없습니다: {face['said_' + s]}")
            data["pairs"][slug] = {"slug": slug, "field": f["id"], "a": left["id"], "b": right["id"], "key": k, "maker": pick(left, face["tail_a"])["maker"], "reg_a": pick(left, face["tail_a"]), "reg_b": pick(right, face["tail_b"]), **{x + s: face[x + s] for x in ("said_", "gap_") for s in "ab"}, "quote_a": quotes["a"], "quote_b": quotes["b"], "one_answer": one, "hook": face["hook"], "price_note": face.get("price_note", ""), "line_a": face["line_a"], "line_b": face["line_b"], "line_note": face.get("line_note", ""), "behind": face.get("behind", False), "both": len(both), "said": sum(bool(SAID.search(ans[i]["body"])) for i in both), "now": sum(r["week"] == latest for r in rows), "rows": rows, "weeks": sorted({r["week"] for r in rows}), "ais": len({r["ai"] for r in rows})}
        loose = {"brand_only": 0, "unlinked": 0}
        if f["by_product"]:
            for x in ans:
                states = [s for s in ({judge(m, h["name"])[0] for h in hits({"entity": m.get("named", m["entity"]), "exclude": ""}, x)} for m in mine) if s]
                loose["brand_only"] += any(s == {"brand"} for s in states)
                loose["unlinked"] += any("product" not in s and "unknown" in s for s in states)
        if judged:
            at_ = lambda a: (a["q"], a["week"], a["ai"])
            every, sure = {at_(a) for a in ans}, {at_(ans[i]) for i in together}
            lost = {x for x, keys in book["said"].items() if x in every and any(len(s) > 1 for s in keys.values())} - sure
            if lost:
                raise SystemExit(f"사람이 가린 답인데 쌍의 인용(faces)이 없어 세지 못했습니다: {sorted(lost)}")
            loose.update(through=book["through"], unsure=len(set(book["unsure"]) & every - sure), maker_talk=len(book["talk"] & every), front=len({at_(r) for s in slugs if not data["pairs"][s]["behind"] for r in data["pairs"][s]["rows"]}))
        weeks = sorted({a["week"] for a in ans})
        per = Counter(a["week"] for a in ans)
        sib = Counter(ans[i]["week"] for i in together)
        per_ai = {w: len({a["ai"] for a in ans if a["week"] == w}) for w in weeks}
        data["fields"][f["id"]] = {**f, **loose, "n": len(ans), "blank": sum(blanks(q) for q in f["questions"]), "weeks": weeks, "week_count": len(weeks), "ais": len({a["ai"] for a in ans}), "ai_min": min(per_ai.values()), "ai_max": max(per_ai.values()), "sib": len(together), "sole": len(sole), "sib_ais": len({ans[i]["ai"] for i in together}), "sib_weeks": len(sib), "said": sum(bool(SAID.search(ans[i]["body"])) for i in together), "said_all": sum(bool(SAID.search(a["body"])) for a in ans), "same_all": sum(bool(SAME.search(a["body"])) for a in ans), "source_all": sum(bool(SOURCE_TALK.search(a["body"])) for a in ans), "by_week": {w: {"n": per[w], "sib": sib[w]} for w in weeks}, "pairs": sorted(slugs, key=lambda s: (data["pairs"][s]["behind"], -data["pairs"][s]["both"])), "pair_count": len(slugs), "pair_together": sum(data["pairs"][s]["both"] > 0 for s in slugs)}

        known_keys = {key_of(r) for m in mine for r in m["regs"]}

        def place(x):  # 상표 이름으로는 못 잇지만 제품 이름으로 만든 곳을 아는 것(드시모네 캡슐 플러스 따위)
            got = {judge(m, x["name"]) for m in mine if hits({"entity": m.get("named", m["entity"]), "exclude": ""}, {"ents": [x]})} if f["by_product"] else set()
            return next((k for state, k in sorted(got, key=str) if state == "product" and k in known_keys), "")

        for q in f["questions"]:
            qa = answers[q]
            names, rank = Counter(), {}
            for a in qa:
                seen = set()
                for x in a["ents"]:
                    m = next((m for m in mine if x in called(book, m, a)), None)
                    seen.add((m["id"] if m else "", m["name"] if m else x["name"], "" if m else x["slug"], "" if m else place(x)))
                names.update(seen)
            top = [{"member": k[0], "name": k[1], "slug": k[2] or data["members"][k[0]]["gr"], "n": n, "place": k[3]} for k, n in sorted(names.items(), key=lambda t: (-t[1], t[0][1]))]
            data["questions"][q] = {"slug": q, "field": f["id"], "text": qa[0]["text_q"], "category": qa[0]["category"], "n": len(qa), "weeks": sorted({a["week"] for a in qa}), "week_count": len({a["week"] for a in qa}), "ais": len({a["ai"] for a in qa}), "names": len(top), "known": sum(bool(t["member"] or t["place"]) for t in top), "sib": len({(r["week"], r["ai"]) for s in slugs for r in data["pairs"][s]["rows"] if r["q"] == q}), "top": top[:15]}

    coin = [a for q in data["fields"]["coin"]["questions"] for a in answers[q]]
    for r in makers["real"]:  # 실물로 읽은 포장이 AI 답에서 추천된 적이 있는지
        n = data["members"][r["member"]]["n"] if r["member"] else sum(any(re.search(r["match"], x["name"]) for x in a["ents"]) for a in coin)
        # 실물에서 읽은 앞 11자리가 식품안전나라에서 직접 조회한 기록에도 있는지, 업소 이름도 같은지
        seen = lambda x: next((g for m in makers["members"] for g in m["regs"] if g["level"] == "direct" and g["no"] == x["no"] and g["maker"] == x["maker"]), None)
        match = [seen(x) for x in (r, r["also"]) if x]
        data["real"].append({**r, "n": n, "match": [g["label"] if g else "" for g in match], "kind": made_by(r["maker"], r["seller"])})

    for c in makers["cousins"]:
        a, b = members[c["a"]], members[c["b"]]
        ans = [x for q in data["fields"][a["field"]]["questions"] for x in answers[q]]
        data["cousins"].append({**c, "company": "놀이터컴퍼니", "both": sum(bool(hits(a, x) and hits(b, x)) for x in ans)})

    for m in makers["members"]:  # 번호(또는 회사) 하나에 딸린 AI 추천 제품
        for r in m["regs"]:
            k = key_of(r)
            fam = data["families"].setdefault(k, {"key": k, "number": bool(r["no"]), "maker": r["maker"], "company": makers["companies"].get(k, ""), "source": r["source"], "members": []})
            if m["id"] not in [x["id"] for x in fam["members"]]:
                fam["members"].append({"id": m["id"], "labels": []})
            next(x for x in fam["members"] if x["id"] == m["id"])["labels"].append(r["label"])
    says = []
    for s in makers["says"]:  # 번호를 넣으면 맨 위에 보여 줄 AI의 추천 문장
        if not any(s["text"] in plain(x["body"]) for x in answers[s["q"]] if (x["week"], x["ai"]) == (s["week"], s["ai"])):
            raise SystemExit(f"추천 문장이 원문에 없습니다: {s}")
        mine = {(r["no"], r["tail"]) for r in members[s["member"]]["regs"]}
        if not {(no, t) for no, tails in s["on"].items() for t in tails} <= mine:  # 다른 상표의 번호에 붙지 않게
            raise SystemExit(f"추천 문장의 번호가 그 상표의 등록 기록에 없습니다: {s}")
        says.append({**s, "name": members[s["member"]]["name"]})
    data["says"] = says
    data["play"] = play(makers, book, answers, data["fields"])
    for k, fam in data["families"].items():
        told = {}  # 이 번호의 제품을 권한 답: (질문, AI, 주) → 본문. 제품마다의 편수(n)를 겹치지 않게 모은 것
        for x in fam["members"]:  # 편수는 그 번호에 올라 있는 제품을 말한 답만 센다
            m, labels = members[x["id"]], list(dict.fromkeys(x["labels"]))
            f = data["fields"][m["field"]]
            if f["by_product"]:
                wide = {"entity": m.get("named", m["entity"]), "exclude": ""}
                got = [(a, [h for h in hits(wide, a) if judge(m, h["name"]) == ("product", k)]) for q in f["questions"] for a in answers[q]]
                mine, got = [a for a, h in got if h], [h for _, h in got if h]
                slugs = Counter(y["slug"] for h in got for y in h)
                x.update(n=len(got), name=labels[0] if len(labels) == 1 else m["name"], gr=slugs.most_common(1)[0][0] if slugs else data["members"][m["id"]]["gr"])
            else:
                x.update(n=data["members"][m["id"]]["n"], name=m["name"], gr=data["members"][m["id"]]["gr"])
                mine = [a for q in f["questions"] for a in answers[q] if called(book, m, a)]
            if len(mine) != x["n"]:
                raise SystemExit(f"{k} {x['name']}: 권한 답 {len(mine)}편, 적은 편수 {x['n']}편")
            told |= {(a["q"], a["ai"], a["week"]): plain(a["body"]) for a in mine}
            x["labels"] = labels
        if fam["number"]:  # 그 답 가운데 본문에 업소 이름이 글자 그대로 나온 것. 발견(scan_join.finding)이 이름으로 맞춘 자료의 답과 합쳐 센다
            place = core(scan_join.homes().get(k, {"name": fam["maker"]})["name"])
            fam["told"], fam["named"] = sorted(map(list, told)), sorted(list(a) for a, text in told.items() if place in text)
        fam["together"] = len({(r["q"], r["week"], r["ai"]) for p in data["pairs"].values() if p["key"] == k for r in p["rows"]})  # 이 번호의 형제를 한 답에서 함께 권한 답
        fam["size"] = len({data["members"][x["id"]]["brand"] for x in fam["members"]})

    now = [s for s, p in data["pairs"].items() if latest in p["weeks"]]
    before = max((a["week"] for v in answers.values() for a in v if a["week"] < latest), default="")
    left = [s for s, p in data["pairs"].items() if before in p["weeks"] and s not in now]
    fresh = [s for s in now if data["pairs"][s]["weeks"][0] == latest]
    num = [f for f in data["fields"].values() if f["rule"] == "number"]
    data["now"] = {"pairs": sorted(now, key=lambda s: -data["pairs"][s]["now"]), "left": left, "before": before, "count": len(now), "new": len(fresh), "fresh": fresh}
    data["weekly"] = weekly(data["fields"], data["pairs"])
    ahead = lambda n: (date.fromisoformat(latest) + timedelta(days=n)).isoformat()
    data["next"] = {"week": ahead(7), "update": ahead(8)}  # 새 측정 주는 7일마다. update는 달력 알림의 첫날(월요일)로만 쓴다
    top = lambda ps: max(ps, key=lambda p: p["both"])["slug"]
    data["facts"] = {"price": priced(data["pairs"]), "top": top(data["pairs"].values()), "top_number": top([p for p in data["pairs"].values() if data["fields"][p["field"]]["rule"] == "number"])}
    data["totals"] = {"number_pairs": sum(f["pair_count"] for f in num), "pairs": len(data["pairs"]), "families": len(data["families"]), "members": len(data["members"]), "answers": sum(f["n"] for f in data["fields"].values()), "questions": len(data["questions"]), "real": len(data["real"]), "real_matched": sum(all(r["match"]) for r in data["real"]), "ais": len({a["ai"] for v in answers.values() for a in v})}
    return data


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not RESULTS.is_dir():
        print("data/genrank/results/가 없습니다. 먼저 GENRANK_API_KEY를 넣고 fetch_genrank.py를 실행하세요. 사이트만 만들려면 저장소의 data/siblings.json으로 build_site.py를 돌리면 됩니다.", file=sys.stderr)
        return 1
    data = build(json.loads((ROOT / "data" / "makers.json").read_text(encoding="utf-8")))
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None
    bad = problems(old, data)
    if bad:
        print("전에 만든 자료를 그대로 둡니다. 까닭:\n- " + "\n- ".join(bad), file=sys.stderr)
        return 2
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    for f in data["fields"].values():
        print(f"{f['name']}: 답 {f['n']}편({f['week_count']}주, AI {f['ais']}종), 형제가 함께 나온 답 {f['sib']}편(AI {f['sib_ais']}종), 그 말을 한 답 {f['said']}편, 쌍 {f['pair_together']}/{f['pair_count']}")
    for p in data["pairs"].values():
        print(f"  {p['slug']}: {p['both']}편")
    print(data["totals"], data["now"], data["cousins"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
