"""Generate the nameplate mark as a multi-resolution Windows application icon."""
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFilter

SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def draw_icon(size):
    # The drawing uses a 128-unit grid. Subpixel sampling keeps the diagonals clean.
    k = max(2, size * 5 // 128)
    n = 128 * k
    small = size <= 24

    def box(*p):
        return tuple(round(x * k) for x in p)

    def plate(bounds, radius, start, end):
        mask = Image.new('L', (n, n))
        ImageDraw.Draw(mask).rounded_rectangle(box(*bounds), radius * k, fill=255)
        layer = Image.new('RGBA', (n, n))
        pen = ImageDraw.Draw(layer)
        for y in range(n):
            t = min(1, max(0, (y / k - bounds[1]) / (bounds[3] - bounds[1])))
            pen.line((0,y,n,y), fill=tuple(round(a*(1-t)+b*t) for a,b in zip(start,end)))
        layer.putalpha(mask)
        return layer

    art = plate((2,2,126,126), 29, (180,255,231), (0,158,143))
    art.alpha_composite(plate((3,3.5,125,123),28,(116,255,212),(15,205,171)))
    dark = (11,33,44)
    if not small:
        # A second caption strip under the first suggests a batch.
        art.alpha_composite(plate((26,50,102,102), 12, (4,112,107), (8,121,114)))
    card = plate((13,28,115,94) if not small else (10,27,118,99), 14,
                 (32,57,71),dark)
    if not small:
        shadow = Image.new('RGBA',(n,n),(2,77,75))
        shadow.putalpha(card.getchannel('A').filter(ImageFilter.GaussianBlur(3*k)).point(lambda v:v//3))
        art.alpha_composite(shadow,(0,3*k))
    art.alpha_composite(card)
    pen = ImageDraw.Draw(art)
    mint = '#6BFFD8'
    pen.ellipse(box(29,39,50,60) if not small else box(25,38,49,62),fill=mint)
    shoulders=Image.new('RGBA',(n,n))
    ImageDraw.Draw(shoulders).rounded_rectangle(box(22,64,57,91) if not small else box(19,66,55,96),
                          radius=13*k, fill=mint)
    art.alpha_composite(shoulders.crop(box(0,0,60,84 if small else 80)))
    pen.rounded_rectangle(box(62,43,102,53) if not small else box(63,46,106,58),5*k,fill='#F1FFFC')
    pen.rounded_rectangle(box(62,61,86,70) if not small else box(63,65,84,76),5*k,fill='#48CDB9')
    if size >= 20:
        pen.ellipse(box(76,66,122,112),fill=dark)
        pen.ellipse(box(79,69,119,109),fill='#EFFFFA')
        pen.polygon(box(94,79,94,99,109,89),fill=dark)
    return art.resize((size,size),Image.Resampling.LANCZOS)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    base = Path(__file__).resolve().parent
    frames = [draw_icon(size) for size in SIZES]
    master = frames[-1]
    master.save(base/'icon.png')
    master.save(base/'icon.ico', sizes=[i.size for i in frames], append_images=frames[:-1])
    print('已生成工作台图标', SIZES)
