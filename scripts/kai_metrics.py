#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""楷体参照字：渲染 simkai 字形并量出同口径指标（字轴 / 高宽比 / 部件间隙比 / 左右宽比 / 顶底错位）。

用法: python kai_metrics.py 改 鞭 锻 --font C:\\Windows\\Fonts\\simkai.ttf [--out ref.json]
输出（每字）:
  axis°        字轴（上半墨重心→下半墨重心）
  hw           高宽比
  gap%         字内最长空白列 ÷ 字宽（左右部件间隙；楷体≈0）
  split@%      列投影谷位置（左右分界），左宽% / 右宽%
  top_diff% / bot_diff%   左右部件顶、底相对字高的差
"""
import sys, os, json, argparse, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def default_font():
    """跨平台找楷体：Windows simkai → macOS Kaiti → Linux 常见楷体 → fc-match。找不到则让用户用 --font 指定。"""
    cands = [r'C:\Windows\Fonts\simkai.ttf', r'C:\Windows\Fonts\simkai.ttc', r'C:\Windows\Fonts\STKAITI.TTF',
             '/System/Library/Fonts/Supplemental/Kaiti.ttc', '/System/Library/Fonts/STKaiti.ttc',
             '/usr/share/fonts/truetype/arphic/ukai.ttc',
             '/usr/share/fonts/opentype/lxgw-wenkai/LXGWWenKai-Regular.ttf']
    for c in cands:
        if os.path.exists(c):
            return c
    try:
        out = subprocess.check_output(['fc-match', '-f', '%{file}', 'KaiTi'], stderr=subprocess.DEVNULL).decode().strip()
        if out and os.path.exists(out):
            return out
    except Exception:
        pass
    return cands[0]


def render(ch, font_path, size=220):
    im = Image.new('L', (300, 300), 255)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(font_path, size)
    bb = d.textbbox((0, 0), ch, font=f)
    d.text(((300 - (bb[2] - bb[0])) / 2 - bb[0], (300 - (bb[3] - bb[1])) / 2 - bb[1]), ch, font=f, fill=0)
    a = np.array(im)
    m = (a < 128).astype(np.uint8)
    ys, xs = np.nonzero(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def metrics(m):
    h, w = m.shape
    mid = h // 2
    top, bot = m[:mid], m[mid:]
    cxt = (top.sum(axis=0) * np.arange(w)).sum() / max(top.sum(), 1)
    cxb = (bot.sum(axis=0) * np.arange(w)).sum() / max(bot.sum(), 1)
    axis = float(np.degrees(np.arctan2(cxt - cxb, mid)))
    col = m.sum(axis=0)
    z = (col == 0).astype(int)
    runs, s = [], None
    for i, v in enumerate(z):
        if v and s is None: s = i
        if (not v) and s is not None:
            runs.append((s, i - 1, i - s)); s = None
    inner = [r for r in runs if r[0] > 0 and r[1] < w - 1]
    gap = (max([r[2] for r in inner]) if inner else 0) / w * 100
    seg = slice(int(w * 0.25), int(w * 0.65))
    bnd = seg.start + int(np.argmin(col[seg]))
    L, R = m[:, :bnd], m[:, bnd:]
    yl = np.nonzero(L.sum(axis=1))[0]; yr = np.nonzero(R.sum(axis=1))[0]
    return dict(axis=round(axis, 1), hw=round(h / w, 2), gap=round(float(gap), 1),
                split=round(bnd / w * 100), left_w=round(bnd / w * 100), right_w=round((w - bnd) / w * 100),
                top_diff=round(float(yr.min() - yl.min()) / h * 100, 1),
                bot_diff=round(float(yr.max() - yl.max()) / h * 100, 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('chars', nargs='+')
    ap.add_argument('--font', default=default_font(), help='楷体字体路径（默认自动查找：Windows simkai / macOS Kaiti / Linux 楷体）')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    if not os.path.exists(a.font):
        sys.exit(r'找不到楷体字体：%s；请用 --font 指定本机楷体（如 C:\Windows\Fonts\simkai.ttf、/System/Library/Fonts/Supplemental/Kaiti.ttc）' % a.font)
    res = {}
    for ch in a.chars:
        if len(ch) != 1:
            continue
        r = metrics(render(ch, a.font))
        res[ch] = r
        print('%s  axis %+.1f°  h/w %.2f  间隙 %.1f%%  左宽 %d%% / 右宽 %d%%  顶差 %.1f%%  底差 %.1f%%' % (
            ch, r['axis'], r['hw'], r['gap'], r['left_w'], r['right_w'], r['top_diff'], r['bot_diff']))
    if a.out:
        json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)


if __name__ == '__main__':
    main()
