"""photos_raw/(직접 찍은 원본, 저장소에 올리지 않음)에서 쓸 곳만 잘라 static/photos/에 작은 WebP로 둔다.

앞면은 포장 윤곽만 따서 매대, 손, 가격표를 지운다. 뒷면은 번호 줄, 제조업소 줄, 소비기한 줄만 자른다. 사람 이름이 적힌 줄은 넣지 않는다.
사진을 새로 넣을 때만 쓴다(Pillow 필요). 사이트를 만들 때는 static/photos/에 있는 것을 그대로 쓴다.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "photos_raw", ROOT / "static" / "photos"
# 앞면 윤곽: 회전하기 전 사진을 가로 1000으로 줄였을 때의 점
FRONT = {
    "yondu-hanu": ("sempio_yeonduring_hanu_front.jpg", [(190, 92), (400, 74), (600, 57), (800, 37), (866, 30), (884, 44), (913, 120), (938, 200), (957, 290), (968, 380), (968, 440), (956, 530), (942, 600), (940, 620), (900, 625), (790, 628), (700, 628), (600, 637), (480, 658), (350, 686), (240, 708), (168, 722), (120, 719), (106, 705), (92, 560), (83, 430), (76, 340), (55, 318), (32, 240), (22, 160), (27, 90), (47, 52), (80, 39), (120, 47), (155, 77), (178, 99)]),
    "yondu-sagol": ("sempio_yeonduring_sagol_front.jpg", [(200, 87), (500, 93), (700, 98), (853, 94), (876, 107), (901, 200), (935, 320), (953, 410), (936, 500), (887, 600), (880, 622), (850, 634), (700, 648), (560, 671), (400, 691), (250, 714), (152, 723), (114, 718), (89, 698), (64, 560), (49, 440), (41, 380), (22, 366), (11, 300), (8, 200), (11, 100), (18, 52), (40, 32), (80, 38), (130, 58), (170, 90)]),
    "matseon-hwangtae": ("chungjungone_hanal_hwangtae_front.jpg", [(41, 78), (52, 73), (100, 71), (290, 51), (500, 28), (700, 11), (838, 4), (871, 13), (886, 41), (911, 53), (936, 112), (960, 240), (980, 400), (980, 478), (960, 520), (950, 598), (928, 611), (800, 636), (670, 650), (600, 648), (540, 664), (345, 698), (200, 718), (112, 731), (93, 726), (86, 700), (74, 560), (59, 350), (49, 200)]),
    "matseon-teabag": ("chungjungone_teabag_myeolchi_front.jpg", [(11, 63), (100, 48), (280, 41), (500, 40), (700, 33), (852, 30), (862, 52), (863, 82), (912, 84), (926, 107), (941, 200), (961, 350), (981, 500), (985, 588), (961, 622), (941, 686), (850, 696), (690, 718), (590, 716), (500, 742), (360, 748), (79, 748), (74, 700), (64, 500), (39, 300), (19, 150)]),
    "baekseol-bajirak": ("beksul_1bunring_bajirak_front.jpg", [(72, 60), (90, 46), (200, 36), (330, 32), (400, 40), (470, 44), (560, 30), (700, 8), (830, 2), (890, 4), (912, 60), (930, 180), (924, 280), (934, 420), (955, 560), (968, 660), (962, 706), (940, 716), (800, 714), (600, 700), (560, 684), (500, 668), (440, 662), (408, 672), (404, 718), (300, 728), (160, 737), (130, 726), (116, 680), (100, 480), (80, 260)]),
    "baekseol-sagol": ("beksul_1bunring_sagol_front.jpg", [(40, 100), (52, 84), (100, 70), (300, 45), (500, 25), (700, 5), (838, 0), (856, 20), (872, 90), (887, 150), (872, 220), (868, 300), (888, 440), (898, 560), (896, 660), (880, 690), (740, 692), (738, 660), (700, 612), (680, 610), (668, 640), (648, 690), (500, 694), (300, 704), (150, 714), (118, 706), (102, 670), (86, 520), (62, 300)]),
    "baekseol-yachae": ("beksul_1bunring_yachae_front.jpg", [(45, 83), (53, 71), (80, 65), (200, 48), (400, 33), (600, 25), (760, 18), (817, 25), (831, 52), (880, 132), (890, 250), (900, 400), (913, 500), (900, 550), (881, 600), (876, 636), (858, 644), (700, 664), (600, 676), (470, 684), (300, 694), (200, 702), (152, 696), (129, 678), (116, 600), (89, 440), (64, 250)]),
}
# 뒷면: 똑바로 세운 사진에서 잘라 낼 네모(왼쪽, 위, 오른쪽, 아래)와 기울기 보정 각도
BACK = {
    "no-yondu-hanu": ("sempio_yeonduring_hanu_back.jpg", (530, 95, 1800, 215), 1.8),
    "maker-yondu-hanu": ("sempio_yeonduring_hanu_back.jpg", (190, 465, 1460, 745), 2.6),
    "date-yondu-hanu": ("sempio_yeonduring_hanu_back.jpg", (760, 1715, 1420, 1930), -1.6),
    "no-yondu-sagol": ("sempio_yeonduring_sagol_back.jpg", (170, 778, 1200, 856), 0.4),
    "no-matseon-hwangtae": ("chungjungone_hanal_hwangtae_back.jpg", (330, 1000, 1000, 1090), 0),
    "maker-matseon-hwangtae": ("chungjungone_hanal_hwangtae_back.jpg", (330, 1390, 1512, 1590), 0),
    "no-matseon-teabag": ("chungjungone_teabag_myeolchi_back.jpg", (250, 1090, 1040, 1190), 0),
    "no-baekseol-yachae": ("beksul_1bunring_yachae_back.jpg", (120, 1050, 960, 1140), 0),
    "no-baekseol-bajirak": ("beksul_1bunring_bajirak_back.jpg", (130, 1110, 1140, 1220), 0),
    "no-baekseol-sagol": ("beksul_1bunring_sagol_back.jpg", (160, 1040, 1160, 1150), 0),
}


def front(src, pts):
    im = Image.open(RAW / src)
    turn = {6: Image.Transpose.ROTATE_270, 8: Image.Transpose.ROTATE_90, 3: Image.Transpose.ROTATE_180}.get(im.getexif().get(274))
    im = im.convert("RGB")
    k = im.width / 1000
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).polygon([(x * k, y * k) for x, y in pts], fill=255)
    im.putalpha(mask.filter(ImageFilter.GaussianBlur(2)))
    im = im.crop(mask.getbbox())
    im = im.transpose(turn) if turn else im
    im.thumbnail((640, 800))
    return im


def back(src, box, angle):
    im = ImageOps.exif_transpose(Image.open(RAW / src)).convert("RGB")
    if angle:
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        im = im.rotate(-angle, center=(cx, cy), resample=Image.Resampling.BICUBIC)
    im = im.crop(box)
    im.thumbnail((900, 900))
    return im


def main():
    if not RAW.is_dir():
        print("photos_raw/가 없습니다. 이미 잘라 둔 static/photos/를 그대로 쓰면 됩니다.", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (src, pts) in FRONT.items():
        front(src, pts).save(OUT / f"{name}.webp", quality=82, method=6)
    for name, (src, box, angle) in BACK.items():
        back(src, box, angle).save(OUT / f"{name}.webp", quality=80, method=6)
    for f in sorted(OUT.glob("*.webp")):
        print(f.name, Image.open(f).size, f"{f.stat().st_size // 1024}KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
