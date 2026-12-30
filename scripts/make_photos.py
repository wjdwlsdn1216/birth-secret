"""photos_raw/(직접 찍은 원본, 저장소에 올리지 않음)에서 쓸 곳만 잘라 static/photos/에 작은 WebP로 둔다.

앞면은 포장 윤곽만 따서 매대, 손, 가격표를 지운다. 손에 가렸거나 비닐이 우그러진 네 장은 윤곽 대신 앞면의 가운데를 반듯한 네모로 편다.
뒷면은 번호가 있는 표, 제조업소 줄만 자르고 그늘을 걷어 바탕 밝기를 고르게 맞춘다. 사람 이름이 적힌 줄은 넣지 않는다.
yondu-hanu, yondu-sagol의 앞면은 가장자리를 한 번 더 맞춘 파일이라 여기서 다시 만들지 않는다.
date-yondu는 소비기한 바로 아래 줄에 찍힌 사람 이름을 빈 바탕으로 덮은 파일이다. 그 밖에는 글자나 그림을 덧그린 곳이 없다.
사진을 새로 넣을 때만 쓴다(Pillow, OpenCV 필요). 사이트를 만들 때는 static/photos/에 있는 것을 그대로 쓴다.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "photos_raw", ROOT / "static" / "photos"
# 앞면: 원본, 바로 세우는 각도, 똑바로 세운 사진을 가로 1000으로 줄였을 때의 윤곽 점(점 사이는 매끈한 곡선으로 잇는다)
FRONT = {
    "baekseol-yachae": ("beksul_1bunring_yachae_front.jpg", -6, [(66, 250), (80, 200), (94, 174), (124, 162), (300, 140), (500, 110), (700, 88), (884, 66), (904, 88), (921, 115), (941, 200), (954, 350), (962, 500), (968, 700), (970, 850), (970, 1000), (968, 1088), (956, 1104), (912, 1112), (876, 1127), (832, 1161), (800, 1176), (640, 1181), (450, 1201), (312, 1215), (285, 1208), (230, 1186), (152, 1163), (136, 1138), (124, 1060), (112, 960), (104, 870), (92, 700), (82, 560), (70, 400)])
}
# 앞면의 가운데: 원본과, 가로 1000으로 줄였을 때의 네 꼭짓점(왼쪽 위부터 시계 방향)
FLAT = {
    "baekseol-bajirak": ("beksul_1bunring_bajirak_front.jpg", [(100, 195), (899, 141), (907, 1017), (124, 1071)]),
    "baekseol-sagol": ("beksul_1bunring_sagol_front.jpg", [(88, 176), (866, 111), (914, 823), (116, 885)]),
    "matseon-hwangtae": ("chungjungone_hanal_hwangtae_front.jpg", [(78, 171), (877, 109), (932, 932), (174, 994)]),
    "matseon-teabag": ("chungjungone_teabag_myeolchi_front.jpg", [(39, 155), (908, 85), (929, 1033), (109, 1087)]),
}
# 뒷면 표: 똑바로 세운 사진에서 잘라 낼 네모(왼쪽, 위, 오른쪽, 아래)와 기울기 보정 각도. 끝의 수는 그늘이 가파른 사진에서 바탕을 재는 칸의 크기
BACK = {
    "label-yondu-hanu": ("sempio_yeonduring_hanu_back.jpg", (180, 60, 1830, 760), 2.4),
    "label-yondu-sagol": ("sempio_yeonduring_sagol_back.jpg", (160, 720, 1220, 1100), 0),
    "label-matseon-hwangtae": ("chungjungone_hanal_hwangtae_back.jpg", (330, 960, 1000, 1230), 0),
    "label-matseon-teabag": ("chungjungone_teabag_myeolchi_back.jpg", (250, 990, 1150, 1330), 0),
    "label-baekseol-bajirak": ("beksul_1bunring_bajirak_back.jpg", (110, 1020, 1120, 1400), 0, 41),
    "label-baekseol-sagol": ("beksul_1bunring_sagol_back.jpg", (150, 950, 1160, 1236), 0, 41),
    "label-baekseol-yachae": ("beksul_1bunring_yachae_back.jpg", (110, 960, 1010, 1300), 0, 37),
    "table-matseon-hwangtae": ("chungjungone_hanal_hwangtae_back.jpg", (330, 960, 1500, 1600), 0),
    "zoom-f1": ("sempio_yeonduring_hanu_back.jpg", (556, 86, 1300, 226), 2.4),
    "zoom-f2": ("sempio_yeonduring_hanu_back.jpg", (1300, 70, 1812, 190), 1.2),
    "maker-yondu": ("sempio_yeonduring_hanu_back.jpg", (190, 465, 1460, 745), 2.6),
}

# /scan/의 [포장이 없으면 티백 사진으로 해 보기]가 실제로 읽는 뒷면 조각. 손, 매장 배경, 가격표가 없는 자리만 자른다. 밝기와 글자는 손대지 않는다
SCAN = {"teabag": ("chungjungone_teabag_myeolchi_back.jpg", (260, 300, 1500, 1380)), "yeonduring": ("sempio_yeonduring_sagol_back.jpg", (10, 640, 1480, 1290))}


def smooth(points, steps=8):
    """점을 지나는 매끈한 곡선(캣멀롬)."""
    n, out = len(points), []
    for i in range(n):
        a, b, c, d = (points[(i + j - 1) % n] for j in range(4))
        for t in (s / steps for s in range(steps)):
            out.append(tuple(.5 * (2 * b[z] + (c[z] - a[z]) * t + (2 * a[z] - 5 * b[z] + 4 * c[z] - d[z]) * t * t + (3 * b[z] - a[z] - 3 * c[z] + d[z]) * t ** 3) for z in (0, 1)))
    return out


def front(src, angle, points):
    im = ImageOps.exif_transpose(Image.open(RAW / src)).convert("RGB")
    k = im.width / 1000
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).polygon([(x * k, y * k) for x, y in smooth(points)], fill=255)
    im = ImageEnhance.Brightness(im).enhance(1.12)  # 형광등 아래 회색 기운을 걷는다. 색은 그대로
    im.putalpha(mask.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(2)))
    im = im.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    im = im.crop(im.getchannel("A").getbbox())
    im.thumbnail((760, 960))
    return im


def flat(src, corners):
    im = ImageOps.exif_transpose(Image.open(RAW / src)).convert("RGB")
    c = np.float32(corners) * im.width / 1000
    w, h = np.linalg.norm(c[1] - c[0]), np.linalg.norm(c[3] - c[0])
    w, h = 760, round(760 * h / w)
    out = cv2.warpPerspective(np.array(im), cv2.getPerspectiveTransform(c, np.float32([(0, 0), (w, 0), (w, h), (0, h)])), (w, h), flags=cv2.INTER_AREA)
    return ImageEnhance.Brightness(Image.fromarray(out)).enhance(1.12)


def even(im, k=0):
    """그늘을 걷는다. 자리마다 가장 밝은 바탕을 재어 그만큼 나눈다. 글자는 바탕과의 비율 그대로 남는다."""
    a = np.array(im).astype(np.float32)
    k = k or max(31, im.width // 9 | 1)
    paper = np.dstack([cv2.GaussianBlur(cv2.dilate(cv2.medianBlur(a[..., i].astype(np.uint8), 5), np.ones((k, k), np.uint8)), (0, 0), k / 2.2).astype(np.float32) for i in range(3)])
    return Image.fromarray(np.clip(a * np.minimum(238 / np.maximum(paper, 1), 2.6), 0, 255).astype(np.uint8))


def back(src, box, angle, k=0):
    im = ImageOps.exif_transpose(Image.open(RAW / src)).convert("RGB")
    if angle:
        im = im.rotate(-angle, center=((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), resample=Image.Resampling.BICUBIC)
    im = im.crop(box)
    im.thumbnail((1200, 1200))
    return even(im, k)


def main():
    if not RAW.is_dir():
        print("photos_raw/가 없습니다. 이미 잘라 둔 static/photos/를 그대로 쓰면 됩니다.", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    for name, how in FRONT.items():
        front(*how).save(OUT / f"{name}.webp", quality=84, method=6)
    for name, how in FLAT.items():
        flat(*how).save(OUT / f"{name}.webp", quality=84, method=6)
    for name, how in BACK.items():
        back(*how).save(OUT / f"{name}.webp", quality=82, method=6)
    (ROOT / "static" / "scan").mkdir(exist_ok=True)
    for name, (src, box) in SCAN.items():
        im = ImageOps.exif_transpose(Image.open(RAW / src)).convert("RGB").crop(box)
        im.thumbnail((1200, 1200))
        im.save(ROOT / "static" / "scan" / f"{name}.webp", quality=80, method=6, exif=b"")
    for f in sorted(OUT.glob("*.webp")):
        print(f.name, Image.open(f).size, f"{f.stat().st_size // 1024}KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
