#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PDF 扫描件 → PNG（默认 150dpi，1240x1755 左右）。
用法: python export_pdf.py <input.pdf> <out_dir> [--dpi 150]
产出: <out_dir>/<pdf_stem>_<page>.png
"""
import sys, os, argparse
import fitz


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf'); ap.add_argument('out_dir'); ap.add_argument('--dpi', type=int, default=150)
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    doc = fitz.open(a.pdf)
    stem = os.path.splitext(os.path.basename(a.pdf))[0]
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=a.dpi)
        out = os.path.join(a.out_dir, '%s_%d.png' % (stem, i))
        pix.save(out)
        print('saved', out, pix.width, 'x', pix.height)


if __name__ == '__main__':
    main()
