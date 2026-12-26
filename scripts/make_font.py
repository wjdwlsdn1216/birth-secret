"""제목 글꼴(static/fonts/title.woff2)을 다시 만든다. Noto Serif KR(OFL)을 굵기 800으로 고정하고, 제목에 쓰는 글자만 담는다.

python scripts/make_font.py [원본.ttf]    사이트를 만든 뒤에 돌린다. fontTools와 brotli 필요(개발할 때만)
제목 문구를 고쳤을 때 돌리면 된다. 돌리지 않아도 화면은 깨지지 않는다. 없는 글자만 기기의 명조나 고딕으로 나온다.
담은 글자 목록은 static/fonts/title.txt에 남고, check_site.py가 빠진 제목 글자를 알려 준다.
"""
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "static" / "fonts"
SOURCE = Path("C:/Windows/Fonts/NotoSerifKR-VF.ttf")
MORE = "0123456789., …?!‘’“”()·:~-+×ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def title_text(site):
    """만든 쪽의 h1, h2에 나오는 글자."""
    out = ""
    for p in site.rglob("*.html"):
        out += re.sub(r"<[^>]+>", "", "".join(m[1] for m in re.findall(r"<(h1|h2)\b[^>]*>(.*?)</\1>", p.read_text(encoding="utf-8"), re.S)))
    return html.unescape(out)


def wanted():
    """쪽의 제목에 더해, 제목이 될 수 있는 상표와 분야 이름, 질문, 스크립트가 적는 결과 제목까지 넉넉히 담는다."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from site_core import load
    d = load()
    text = title_text(ROOT / "site") + MORE + (ROOT / "src" / "app.js").read_text(encoding="utf-8")
    text += "".join(m["name"] for m in d["members"].values()) + "".join(q["text"] for q in d["questions"].values()) + "".join(f["name"] for f in d["fields"].values()) + "".join(c["label"] for c in d["play"]["cards"])
    return "".join(sorted({c for c in text if c.isprintable()}))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    if not src.is_file():
        print(f"원본 글꼴이 없습니다: {src}. 있는 title.woff2를 그대로 쓰면 됩니다.", file=sys.stderr)
        return 1
    chars = wanted()
    font = TTFont(src)
    chars = "".join(c for c in chars if ord(c) in font.getBestCmap())
    options = subset.Options(flavor="woff2", layout_features=["kern"], name_IDs=[0, 13, 14])
    tool = subset.Subsetter(options)
    tool.populate(text=chars)
    tool.subset(font)
    instantiateVariableFont(font, {"wght": 800}, inplace=True)
    font.flavor = "woff2"
    font.save(FONTS / "title.woff2")
    (FONTS / "title.txt").write_text(chars + "\n", encoding="utf-8", newline="\n")
    print(f"{len(chars)}자, {(FONTS / 'title.woff2').stat().st_size // 1024}KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
