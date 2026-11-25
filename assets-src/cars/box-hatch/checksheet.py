# One sheet of the colour check: sun and roof shade, blue and orange, from the chase camera, close rear, side and wheel.
#   python -I checksheet.py <prefix> <out.png>      reads game/shots/vq3/car/<prefix>_<sun|shade>_<blue|orange>_<view>.png
import os, sys
from PIL import Image, ImageDraw

D = 'game/shots/vq3/car/'
prefix = sys.argv[1] if len(sys.argv) > 1 else 'colourcheck'
out = sys.argv[2] if len(sys.argv) > 2 else D + prefix + '_sheet.png'
VIEWS = (('ref04', (480, 330, 1120, 690)), ('ref15', (330, 150, 1330, 900)), ('ref14', (120, 130, 1480, 780)), ('air_side', (180, 180, 1420, 760)), ('wheel_r', (300, 100, 1500, 850)))
rows = []
for view, box in VIEWS:
    cells = []
    for light in ('sun', 'shade'):
        for colour in ('blue', 'orange'):
            p = D + f'{prefix}_{light}_{colour}_{view}.png'
            if os.path.exists(p):
                o = Image.open(p).convert('RGB').crop(box)
                cells.append((f'{view}: {light}, {colour}', o.resize((int(o.width * 420 / o.height), 420), Image.LANCZOS)))
    if cells: rows.append(cells)
W = max(sum(im.width for _, im in r) + 8 * (len(r) - 1) for r in rows)
sheet = Image.new('RGB', (W, 450 * len(rows)), (16, 17, 20)); d = ImageDraw.Draw(sheet)
for j, r in enumerate(rows):
    x = 0
    for label, im in r:
        sheet.paste(im, (x, j * 450 + 28)); d.text((x + 8, j * 450 + 8), label, fill=(235, 235, 235)); x += im.width + 8
sheet.save(out)
print('wrote', out)
