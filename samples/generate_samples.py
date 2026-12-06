"""Generate the 3 sample images used to verify the remover end-to-end.

1. product-solid.png — red mug-ish circle on a plain white background
   (the case the solid fallback handles perfectly).
2. photo-landscape.png — synthetic 'photo': gradient sky, sun, green
   hill, house (the case real AI segmentation is for).
3. product-blue.png — yellow box on a solid blue background
   (second solid-background case, different colour).
Outputs are written to samples/ as PNGs.
"""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent


def product_solid():
    img = Image.new("RGB", (400, 400), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.ellipse([140, 120, 260, 300], fill=(220, 30, 30))  # mug body
    d.rectangle([250, 160, 300, 250], fill=(220, 30, 30))  # handle
    d.ellipse([250, 160, 300, 250], outline=(255, 255, 255), width=12)
    d.rectangle([140, 100, 260, 130], fill=(180, 20, 20))  # rim
    img.save(OUT / "product-solid.png")


def photo_landscape():
    img = Image.new("RGB", (480, 360))
    px = img.load()
    for y in range(360):
        for x in range(480):
            if y < 240:
                px[x, y] = (90 + y // 4, 160 + y // 6, 235)  # gradient sky
            else:
                px[x, y] = (70, 150, 70)  # hill
    d = ImageDraw.Draw(img)
    d.ellipse([380, 30, 440, 90], fill=(255, 220, 60))  # sun
    d.rectangle([80, 200, 200, 300], fill=(150, 90, 50))  # house
    d.polygon([(60, 200), (140, 140), (220, 200)], fill=(120, 40, 40))  # roof
    img.save(OUT / "photo-landscape.png")


def product_blue():
    img = Image.new("RGB", (400, 400), (30, 80, 200))
    d = ImageDraw.Draw(img)
    d.rectangle([110, 130, 290, 290], fill=(255, 200, 40))  # yellow box
    d.rectangle([110, 130, 290, 170], fill=(230, 160, 20))  # lid
    d.text((150, 210), "FREE", fill=(60, 40, 0))
    img.save(OUT / "product-blue.png")


if __name__ == "__main__":
    product_solid()
    photo_landscape()
    product_blue()
    print("Generated:", sorted(p.name for p in OUT.glob("*.png")))
