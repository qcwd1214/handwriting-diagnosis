#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""横线纸（或白纸近似）字迹测量：印刷行线检测 → 行带切字 → 逐字指标。

用法:
  python measure_lined.py <scan.png> <out.json> [--margin 9] [--min-area 95] [--debug debug.jpg] [--no-scale]
  默认会把行距自动归一到 59px（1240 宽 @150dpi 扫描件的标准尺度），任意分辨率/DPI 的整页扫描件都能直接测；
  --no-scale 关闭自动归一（自己已经缩放到标准尺度时用）。

产出 JSON: {"lines": [...], "step": 59.0, "chars":[{row,x0,x1,y0,y1,h,w,cx,foot,axis,aspect,gap_ratio}], "summary":{...}}

指标口径（多次测量必须保持同一口径）:
  axis = atan2(cx_top - cx_bottom, h/2)，负=上半重心偏左/字向右下倒
  foot = 印刷线 y - 字底 y（正=字脚在线上方，负=压到线下）
  gap_ratio = 字内最长空白列 ÷ 字宽（左右部件分离度，楷体≈0）
依赖: numpy, opencv-python, scipy
"""
import sys, json, argparse
import numpy as np, cv2
from scipy import ndimage as ndi
from scipy.signal import find_peaks


def imread(path):
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)


def detect_lines(img, x0=None, x1=None):
    """检测横线：先试彩色线（粉/红线纸：r-g、r-b 有差值），再退回灰黑线（形态学开运算）。
    默认取页面横向 6.5%~90%（对 1240 宽即 80~1120），随图宽自适应。"""
    if x0 is None:
        x0 = int(round(img.shape[1] * 80 / 1240))
    if x1 is None:
        x1 = int(round(img.shape[1] * 1120 / 1240))
    b, g, r = [img[:, :, i].astype(np.int16) for i in range(3)]
    gray = 0.114 * b + 0.587 * g + 0.299 * r
    red = (r - g > 55) & (r > 120)          # 红笔批注
    chroma = (r - g > 6) & (r - b > 6) & (r > 150) & (g > 120)
    proj = chroma[:, x0:x1].sum(axis=1).astype(float)
    h0 = img.shape[0]
    if proj.max() > 250:                      # 有彩色印刷线
        hp, _ = find_peaks(proj, distance=20, height=max(proj.max() * 0.15, 60))
    else:                                     # 灰黑线：水平细线形态学开
        lines = ((gray < 215) & (~red)).astype(np.uint8)
        hor = cv2.morphologyEx(lines, cv2.MORPH_OPEN, np.ones((1, 81), np.uint8))
        proj = hor[:, x0:x1].sum(axis=1).astype(float)
        hp, _ = find_peaks(proj, distance=20, height=max(proj.max() * 0.2, 30))
    hp = [int(x) for x in hp if 60 < x < h0 - 60]
    if len(hp) < 3:
        return []
    diffs = np.diff(hp).astype(float)
    diffs = diffs[diffs > 0]
    step = float(np.median(diffs)) if len(diffs) else 60.0   # 不写死行距范围：100~300dpi 扫描件都适用
    if step < 15 or step > 220:
        return []
    best = []
    for i in range(len(hp)):
        chain = [hp[i]]
        for j in range(i + 1, len(hp)):
            d = hp[j] - chain[-1]
            k = round(d / step)
            if k in (1, 2, 3) and abs(d - k * step) <= 0.22 * k * step:
                for t in range(1, k):
                    chain.append(chain[-1] + d / k)
                chain.append(hp[j])
        if len(chain) > len(best):
            best = chain
    return [int(round(x)) for x in best]


def ink_mask(img):
    b, g, r = [img[:, :, i].astype(np.int16) for i in range(3)]
    gray = 0.114 * b + 0.587 * g + 0.299 * r
    red = (r - g > 55) & (r > 120)
    pink = (r - g > 10) & (r > 150) & (gray > 120)
    return ((gray < 140) & (~red) & (~pink)).astype(np.uint8)


def _blobs(band):
    lab, n = ndi.label(band, structure=np.ones((3, 3)))
    objs = ndi.find_objects(lab)
    out = []
    for i, sl in enumerate(objs):
        ys, xs = sl
        if (lab[sl] == i + 1).sum() < 10:
            continue
        out.append([xs.start, xs.stop - 1, ys.start, ys.stop - 1])
    out.sort(key=lambda b: b[0])
    return out


def _merge(boxes):
    merged = []
    for bx in boxes:
        if merged:
            p = merged[-1]
            gap = bx[0] - p[1] - 1
            ov = min(p[1], bx[1]) - max(p[0], bx[0])
            wmin = min(p[1] - p[0] + 1, bx[1] - bx[0] + 1)
            if gap <= 2 or (ov > 0.45 * wmin):
                p[0] = min(p[0], bx[0]); p[1] = max(p[1], bx[1])
                p[2] = min(p[2], bx[2]); p[3] = max(p[3], bx[3])
                continue
        merged.append(bx[:])
    return merged


def _tight(b, band):
    s = band[b[2]:b[3] + 1, b[0]:b[1] + 1]
    ys, xs = np.nonzero(s)
    if len(ys) == 0:
        return None
    return [b[0] + int(xs.min()), b[0] + int(xs.max()), b[2] + int(ys.min()), b[2] + int(ys.max())]


def _resplit(box, band, maxw, it=0):
    x0, x1, y0, y1 = box
    w = x1 - x0 + 1
    if w <= maxw or it > 3:
        return [box]
    sub = band[y0:y1 + 1, x0:x1 + 1]
    cs = np.convolve(sub.sum(axis=0).astype(float), np.ones(3) / 3, 'same')
    lo, hi = int(w * 0.30), int(w * 0.70)
    if hi - lo < 3:
        return [box]
    cut = lo + int(np.argmin(cs[lo:hi]))
    left = _tight([x0, x0 + cut - 1, y0, y1], band)
    right = _tight([x0 + cut, x1, y0, y1], band)
    out = []
    for h in (left, right):
        if h is not None:
            out += _resplit(h, band, maxw, it + 1)
    return out if out else [box]


def axis_of(m):
    ys, xs = np.nonzero(m)
    if len(ys) < 30:
        return None
    y0, y1 = ys.min(), ys.max()
    h = y1 - y0 + 1
    mid = y0 + h / 2
    top = xs[ys < mid]; bot = xs[ys >= mid]
    if len(top) < 10 or len(bot) < 10:
        return None
    return float(np.degrees(np.arctan2(top.mean() - bot.mean(), h / 2)))


def gap_ratio(m):
    col = m.sum(axis=0); w = len(col)
    if w == 0:
        return 0.0
    z = (col == 0).astype(int)
    runs = []; s = None
    for i, v in enumerate(z):
        if v and s is None: s = i
        if (not v) and s is not None:
            runs.append((s, i - 1, i - s)); s = None
    inner = [r for r in runs if r[0] > 0 and r[1] < w - 1]
    return (max([r[2] for r in inner]) if inner else 0) / w


def normalize_scale(img, target_step=59.0):
    """把行距归一到 target_step px（1240 宽 @150dpi 的尺度），返回 (img, 原行距, 缩放系数)。
    行距已在 56~62px 时不动；找不到行线或异常时不缩放。"""
    Y = detect_lines(img)
    if len(Y) < 3:
        return img, None, 1.0
    step0 = float(np.median(np.diff(Y)))
    if step0 < 25 or step0 > 160:
        return img, step0, 1.0
    if 56.0 <= step0 <= 62.0:
        return img, step0, 1.0
    f = target_step / step0
    h, w = img.shape[:2]
    interp = cv2.INTER_CUBIC if f > 1 else cv2.INTER_AREA
    out = cv2.resize(img, (max(1, int(round(w * f))), max(1, int(round(h * f)))), interpolation=interp)
    return out, step0, f


def measure(path, margin=9, min_area=95, scale=True):
    img = imread(path)
    if scale:
        img, step0, f = normalize_scale(img)
        if f != 1.0:
            print('[scale] step %.1f -> 59.0 (x%.3f), size %dx%d' % (step0, f, img.shape[1], img.shape[0]))
    Y = detect_lines(img)
    ink = ink_mask(img)
    chars = []
    if len(Y) < 2:
        return dict(lines=Y, step=None, chars=[], summary={})
    step = float(np.median(np.diff(Y)))
    for i in range(len(Y) - 1):
        ya, yb = Y[i] + 1, Y[i + 1] + margin
        band = ink[ya:yb, :]
        if band.sum() < 300:
            continue
        mb = _merge(_blobs(band))
        wds = [b[1] - b[0] + 1 for b in mb if 18 <= b[1] - b[0] + 1 <= 60]
        maxw = 1.45 * (np.median(wds) if wds else 38)
        row_boxes = []
        for b in mb:
            for s in _resplit(b, band, maxw):
                x0, x1, y0, y1 = s
                if x1 - x0 < 6 or y1 - y0 < 6:
                    continue
                row_boxes.append((x0, x1, ya + y0, ya + y1))
        if not row_boxes:
            continue
        hs = [b[3] - b[2] + 1 for b in row_boxes]; ws = [b[1] - b[0] + 1 for b in row_boxes]
        hm, wm = np.median(hs), np.median(ws)
        for (x0, x1, y0, y1) in row_boxes:
            h = y1 - y0 + 1; w = x1 - x0 + 1
            if not (0.58 * hm <= h <= 1.35 * hm and 0.40 * wm <= w <= 1.55 * wm):
                continue
            if y0 <= Y[i] + 2 or y1 >= Y[i + 1] + margin - 1:   # 压行带边界 → 被截断
                continue
            m = ink[y0:y1 + 1, x0:x1 + 1]
            if m.sum() < min_area:
                continue
            ax = axis_of(m)
            if ax is None:
                continue
            chars.append(dict(row=int(i), x0=int(x0), x1=int(x1), y0=int(y0), y1=int(y1), h=int(h), w=int(w),
                              cx=float((x0 + x1) / 2), foot=int(Y[i + 1] - y1), axis=round(ax, 2),
                              aspect=round(h / w, 3), gap_ratio=round(float(gap_ratio(m)), 3)))
    chars.sort(key=lambda c: (c['row'], c['x0']))
    return dict(lines=Y, step=round(step, 2), chars=chars, summary=summarize(chars, step))


def summarize(chars, step):
    if not chars:
        return {}
    from collections import defaultdict
    ax = np.array([c['axis'] for c in chars]); h = np.array([c['h'] for c in chars])
    w = np.array([c['w'] for c in chars]); ft = np.array([c['foot'] for c in chars])
    asp = np.array([c['aspect'] for c in chars])
    rows = defaultdict(list)
    for c in chars:
        rows[c['row']].append(c)
    sd, tilt = [], []
    for r, rc in rows.items():
        if len(rc) < 4:
            continue
        rc = sorted(rc, key=lambda c: c['x0'])
        xs = np.array([c['cx'] for c in rc]); ys = np.array([c['y1'] for c in rc])
        sd.append(np.std([c['foot'] for c in rc]))
        tilt.append(np.degrees(np.arctan(np.polyfit(xs, ys, 1)[0])))
    return dict(
        n=len(chars),
        axis_mean=round(float(ax.mean()), 2), axis_le3=round(float((ax <= -3).mean() * 100), 1),
        axis_le5=round(float((ax <= -5).mean() * 100), 1),
        h_mean=round(float(h.mean()), 1), h_cv=round(float(h.std() / h.mean() * 100), 1),
        w_mean=round(float(w.mean()), 1), hw=round(float(asp.mean()), 2),
        h_rel=round(float(h.mean() / step), 2) if step else None,
        foot_mean=round(float(ft.mean()), 1), foot_sd=round(float(ft.std()), 1),
        on_line=round(float((np.abs(ft) <= 2).mean() * 100), 1),
        break_line=round(float((ft < 0).mean() * 100), 1),
        ride=round(float(((ft >= 0) & (ft <= 3)).mean() * 100), 1),
        float_air=round(float((ft > 3).mean() * 100), 1),
        row_foot_sd=round(float(np.mean(sd)), 2) if sd else None,
        row_foot_sd_rel=round(float(np.mean(sd) / h.mean() * 100), 1) if sd else None,
        row_tilt=round(float(np.mean(tilt)), 2) if tilt else None,
        gap_ratio_mean=round(float(np.mean([c['gap_ratio'] for c in chars]) * 100), 1),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('png'); ap.add_argument('out_json')
    ap.add_argument('--margin', type=int, default=9, help='行带下限延伸到线下多少 px')
    ap.add_argument('--min-area', type=int, default=95)
    ap.add_argument('--debug', default='')
    ap.add_argument('--no-scale', action='store_true', help='关闭行距自动归一')
    a = ap.parse_args()
    res = measure(a.png, a.margin, a.min_area, scale=not a.no_scale)
    json.dump(res, open(a.out_json, 'w', encoding='utf-8'), ensure_ascii=False)
    s = res['summary']
    print('lines=%d step=%s chars=%d' % (len(res['lines']), res['step'], len(res['chars'])))
    for k, v in s.items():
        print('  %-16s %s' % (k, v))
    if a.debug:
        img = imread(a.png)
        if not a.no_scale:
            img, _, _ = normalize_scale(img)   # 与 measure() 同一套归一：字框坐标是缩放后的，叠加图也要画在缩放后的图上
        vis = img.copy()
        for c in res['chars']:
            cv2.rectangle(vis, (c['x0'], c['y0']), (c['x1'], c['y1']), (0, 160, 0), 1)
        for y in res['lines']:
            cv2.line(vis, (0, y), (vis.shape[1] - 1, y), (255, 0, 0), 1)
        cv2.imencode('.jpg', vis)[1].tofile(a.debug)


if __name__ == '__main__':
    main()
