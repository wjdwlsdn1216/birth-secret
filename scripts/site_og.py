"""공유용 그림(og:image). 한 번 그린 것은 static/og/에 두고 다시 쓴다. 매주 바뀌는 숫자는 넣지 않는다. 사진은 직접 찍은 것만 쓴다."""
import shutil

from site_core import NAME, OUT, ROOT, load

STORE = ROOT / "static" / "og"
PHOTOS = ROOT / "static" / "photos"
DESK, PAPER, INK, A, B, SEAL = "#d9e5dc", "#ffffff", "#17211d", "#1d3f72", "#f0b51e", "#c3142d"


def wanted():
    """(파일, 첫 줄, 둘째 줄, 맞물리는 번호, 사진)"""
    d = load()
    m = d["members"]
    rows = [("home.png", "", "", "", ""), ("check.png", "내 손에 든 둘,", "형제인지 맞대기", "20180596498", ""), ("note.png", "내 형제 수첩", "맞대 본 쌍과 그때 값", "", ""), ("where.png", "번호는 뒷면", "이 줄에 있습니다", "", "yondu-sagol.webp"), ("market.png", "마트에서 직접", "뒤집어 봤습니다", "", "yondu-hanu.webp"), ("found.png", "AI 답과 뒷면 번호를", "맞대어 찾은 것", "", ""), ("about.png", "자료와 방법,", "그리고 모르는 것", "", ""), ("404.png", "이 주소로 등록된", "쪽이 없습니다", "", "")]
    rows += [(f"family/{k}.png", "가족관계", fam["maker"], k if fam["number"] else "", "") for k, fam in d["families"].items()]
    rows += [(f"f/{f['slug']}.png", f["name"], "형제 찾기" if f["pairs"] else "AI가 같은 수원지 이야기를 꺼냄", "", "matseon-hwangtae.webp" if f["id"] == "coin" else "") for f in d["fields"].values()]
    rows += [(f"q/{q['slug']}.png", f"“{q['text']}”", "AI가 꺼낸 제품과 만든 곳", "", "") for q in d["questions"].values()]
    rows += [(f"pair/{p['slug']}.png", m[p["a"]]["name"], m[p["b"]]["name"], p["key"], "") for p in d["pairs"].values()]
    return rows


def draw_home(path, Image, ImageDraw, font):
    """첫 쌍의 인용 두 줄과 값, 누가 언제 적은 값인지, 맞물린 번호와 봉지의 대사."""
    p = next(x for x in load()["pairs"].values() if (x["a"], x["b"]) == ("yondu", "haetong"))
    im = Image.new("RGB", (1200, 630), DESK)
    d = ImageDraw.Draw(im)
    d.rectangle([40, 40, 1160, 590], fill=PAPER, outline=INK, width=4)
    d.text((76, 62), "  ".join(NAME.replace(" ", "")), font=font(34), fill=SEAL)
    q = p["quote_a"]
    d.text((1124, 82), f"{q['ai']}가 한 답에 적은 값, 측정 주 {q['week']}", font=font(26, False), fill=INK, anchor="rm")
    for i, (words, cost, bg, fg) in enumerate((("맛 균형 최고", "279원", A, PAPER), ("프리미엄이지만 비싼 편", "534원", B, INK))):
        x = 76 + i * 532
        assert words in p["hook"] and cost in p["hook"]  # 화면의 한 문장과 같은 말만 쓴다
        d.rectangle([x, 122, x + 516, 312], fill=bg)
        d.text((x + 26, 166), f"“{words}”", font=font(38), fill=fg, anchor="lm")
        d.text((x + 26, 252), cost, font=font(82), fill=fg, anchor="lm")
    w = 95
    for i, c in enumerate(p["key"]):
        x = 80 + i * w
        d.rectangle([x, 338, x + w - 8, 438], outline=SEAL, width=5)
        d.text((x + (w - 8) / 2, 388), c, font=font(56), fill=INK, anchor="mm")
    d.text((76, 482), "번호 앞 11자리는 똑같네.", font=font(44), fill=INK, anchor="lm")
    d.text((640, 482), "…형?", font=font(60), fill=SEAL, anchor="lm")
    d.text((76, 552), "출처: GenRank.com · 식품안전나라. 같은 곳에서 만들었다고 같은 제품은 아닙니다.", font=font(26, False), fill=INK, anchor="lm")
    im.quantize(64).save(path, optimize=True)


def draw(path, one, two, key, shot, Image, ImageDraw, font):
    im = Image.new("RGB", (1200, 630), DESK)
    d = ImageDraw.Draw(im)
    d.rectangle([40, 40, 1160, 590], fill=PAPER, outline=INK, width=4)
    d.rectangle([52, 52, 1148, 578], outline=INK, width=1)
    room = 660 if shot else 1000
    if shot:
        p = Image.open(PHOTOS / shot).convert("RGBA")
        p.thumbnail((340, 460))
        im.paste(p, (1130 - p.width, 80), p)
    d.text((84, 76), "  ".join(NAME.replace(" ", "")), font=font(34), fill=SEAL)
    for i, (t, bg, fg) in enumerate(((one, A, PAPER), (two, B, INK))):
        size = 74
        while d.textlength(t, font=font(size)) > room - 48:
            size -= 2
        y = 150 + i * 128
        d.rectangle([84, y, 84 + d.textlength(t, font=font(size)) + 48, y + 112], fill=bg)
        d.text((108, y + 56), t, font=font(size), fill=fg, anchor="lm")
    if key:
        w = 60 if shot else 74
        for i, c in enumerate(key):
            x = 84 + i * w
            d.rectangle([x, 444, x + w - 8, 530], outline=SEAL, width=5)
            d.text((x + (w - 8) / 2, 487), c, font=font(44), fill=INK, anchor="mm")
    else:
        d.text((84, 470), "출처: GenRank.com · 식품안전나라", font=font(32, False), fill=INK)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.quantize(128 if shot else 48).save(path, optimize=True)


def og_images():
    """보관해 둔 그림을 복사하고 없는 것만 새로 그린다. 글꼴이 없는 곳(리눅스)에서는 home.png로 대신한다."""
    todo = [r for r in wanted() if not (STORE / r[0]).exists()]
    if todo:
        try:
            from functools import cache

            from PIL import Image, ImageDraw, ImageFont

            @cache
            def font(size, bold=True):
                return ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf" if bold else "C:/Windows/Fonts/malgun.ttf", size)
            font(10)
            for name, *rest in todo:
                (draw_home(STORE / name, Image, ImageDraw, font) if name == "home.png" else draw(STORE / name, *rest, Image, ImageDraw, font))
            print(f"공유 그림 {len(todo)}개를 새로 그림")
        except (ImportError, OSError) as err:
            print(f"새 공유 그림 {len(todo)}개를 그리지 못해 home.png로 대신함: {err}")
            for name, *_ in todo:
                (OUT / "og" / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(STORE / "home.png", OUT / "og" / name)
    shutil.copytree(STORE, OUT / "og", dirs_exist_ok=True)
