from PIL import Image, ImageDraw, ImageFont

S = 512
img = Image.new("RGB", (S, S), "#006667")
d = ImageDraw.Draw(img)

# Deep green vertical gradient background (full bleed for maskable)
top = (0x00, 0x91, 0x8f)
bot = (0x00, 0x55, 0x56)
for y in range(S):
    t = y / (S - 1)
    c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
    d.line([(0, y), (S, y)], fill=c)

def rr(box, r, fill):
    d.rounded_rectangle(box, radius=r, fill=fill)

# Calculator body
rr((126, 104, 386, 408), 46, "#ffffff")
# display
rr((150, 128, 362, 216), 20, "#04302f")

font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 66)
txt = "DSR"
bb = d.textbbox((0, 0), txt, font=font)
tw, th = bb[2] - bb[0], bb[3] - bb[1]
d.text((256 - tw / 2 - bb[0], 172 - th / 2 - bb[1]), txt, font=font, fill="#eafffb")

# keys 3 x 2
key = "#dbe7e7"
xs = [150, 226, 302]
for row_y in (232, 296):
    for x in xs:
        rr((x, row_y, x + 60, row_y + 52), 12, key)

# accent bar (equals key)
rr((150, 360, 362, 392), 12, "#12b3a9")

img.save("icon-512.png", optimize=True)
img.resize((192, 192), Image.LANCZOS).save("icon-192.png", optimize=True)
print("done")
