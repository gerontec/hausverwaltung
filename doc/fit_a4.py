#!/usr/bin/env python3
"""Put every page of a PDF centred on an A4 portrait sheet (scaled to fit inside the margin, never enlarged
beyond 1.6x), top aligned. Usage: fit_a4.py in.pdf out.pdf"""
import sys
from pypdf import PdfReader, PdfWriter, Transformation, PageObject

A4_W, A4_H, MARGIN = 595.28, 841.89, 36   # points, 12.7 mm margin
src, dst = sys.argv[1], sys.argv[2]
w = PdfWriter()
for p in PdfReader(src).pages:
    pw, ph = float(p.mediabox.width), float(p.mediabox.height)
    s = min((A4_W - 2 * MARGIN) / pw, (A4_H - 2 * MARGIN) / ph, 1.6)
    sheet = PageObject.create_blank_page(width=A4_W, height=A4_H)
    tx = (A4_W - pw * s) / 2 - float(p.mediabox.left) * s
    ty = A4_H - MARGIN - ph * s - float(p.mediabox.bottom) * s
    sheet.merge_transformed_page(p, Transformation().scale(s).translate(tx, ty))
    w.add_page(sheet)
with open(dst, "wb") as f:
    w.write(f)
