#!/usr/bin/env python3
"""Make the card logo: centre-crop to a square, round it, 256x256 PNG with transparent corners.
Usage: python3 make_avatar.py <in.png> <out.png>"""
import sys
from PIL import Image, ImageDraw
im = Image.open(sys.argv[1]).convert("RGBA")
w, h = im.size; m = min(w, h)
im = im.crop(((w-m)//2, (h-m)//2, (w-m)//2+m, (h-m)//2+m)).resize((256, 256), Image.LANCZOS)
mask = Image.new("L", (1024, 1024), 0); ImageDraw.Draw(mask).ellipse((0, 0, 1023, 1023), fill=255)
im.putalpha(mask.resize((256, 256), Image.LANCZOS))
im.save(sys.argv[2]); print("saved", sys.argv[2])
