#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 measure_lined.py 的测量结果变成报告图与汇总表：4 联图 + 标注图 + CSV。

用法:
  python make_report.py result.json scan.png out_dir [--prefix demo] [--title "标题"] [--no-scale]
产出:
  <out_dir>/<prefix>_chart.png     4 联图：字轴 CDF / 高宽比 / 字脚分布 / 逐行字脚 SD
  <out_dir>/<prefix>_annot.png     标注图：字轴最倒的 8 个字 + 一行字脚示意
  <out_dir>/<prefix>_summary.csv   汇总表（一行一指标，UTF-8-SIG）

依赖: numpy, matplotlib, opencv-python（标注图用）+ measure_lined.py 同目录。
"""
import os, sys, json, csv, argparse
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'PingFang SC', 'Hiragino Sans GB',
                                   'Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


def load_scan(png, scale=True):
    import cv2
    img = cv2.imdecode(np.fromfile(png, dtype=np.uint8), cv2.IMREAD_COLOR)
    if scale:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import measure_lined as M
            img, _, _ = M.normalize_scale(img)   # 与 measure_lined 同一套归一，坐标才对得上
        except Exception as e:                   # pragma: no cover
            print('[warn] normalize skipped:', e)
    b, g, r = [img[:, :, i].astype(np.int16) for i in range(3)]
    gray = 0.114 * b + 0.587 * g + 0.299 * r
    red = (r - g > 55) & (r > 120)
    pink = (r - g > 10) & (r > 150) & (gray > 120)
    ink = ((gray < 140) & (~red) & (~pink)).astype(np.uint8)
    return img, ink


def write_csv(res, path):
    s = res.get('summary', {})
    rows = [
        ('字数', s.get('n')), ('行数', max(0, len(res.get('lines', [])) - 1)), ('行距(px)', res.get('step')),
        ('字轴均值(°)', s.get('axis_mean')), ('字轴≤-3°占比(%)', s.get('axis_le3')), ('字轴≤-5°占比(%)', s.get('axis_le5')),
        ('字高均值(px)', s.get('h_mean')), ('字高CV(%)', s.get('h_cv')), ('字宽均值(px)', s.get('w_mean')),
        ('高宽比 h/w', s.get('hw')), ('字高/行距', s.get('h_rel')),
        ('字脚均值(px)', s.get('foot_mean')), ('字脚SD(px)', s.get('foot_sd')),
        ('贴线|foot|≤2(%)', s.get('on_line')), ('破线foot<0(%)', s.get('break_line')),
        ('骑线0~3px(%)', s.get('ride')), ('浮空>3px(%)', s.get('float_air')),
        ('行内字脚SD(px)', s.get('row_foot_sd')), ('行内字脚SD/字高(%)', s.get('row_foot_sd_rel')),
        ('行倾(°)', s.get('row_tilt')), ('部件间隙均值(%)', s.get('gap_ratio_mean')),
    ]
    with open(path, 'w', newline='', encoding='utf-8-sig') as fp:
        w = csv.writer(fp)
        w.writerow(['指标', '数值'])
        for k, v in rows:
            w.writerow([k, '' if v is None else v])


def make_chart(res, out_png, title):
    chars = res['chars']; s = res['summary']
    ax_ = np.array([c['axis'] for c in chars]); h = np.array([c['h'] for c in chars])
    w_ = np.array([c['w'] for c in chars]); ft = np.array([c['foot'] for c in chars])
    asp = np.array([c['aspect'] for c in chars])

    fig, axs = plt.subplots(2, 2, figsize=(13.2, 9.2))
    # ① 字轴 CDF
    ax = axs[0, 0]
    xs = np.sort(ax_); ys = np.arange(1, len(xs) + 1) / len(xs) * 100
    ax.plot(xs, ys, lw=2.2, color='#2e7d32', label='本次样本（n=%d）' % len(ax_))
    ax.axvline(-3, color='#999', ls=':', lw=1.2, label='对照线 −3°')
    ax.axvline(ax_.mean(), color='#2e7d32', ls='--', lw=1.1, label='均值 %+.2f°' % ax_.mean())
    ax.set_xlim(-25, 20); ax.set_ylim(0, 100)
    ax.set_xlabel('字轴（°）：负＝上半偏左/向右下倒'); ax.set_ylabel('累积占比 %')
    ax.set_title('① 字轴分布（对照楷体 ≈ −0.6°）', fontsize=12); ax.grid(alpha=.25); ax.legend(fontsize=8.5, loc='upper left')

    # ② 高宽比 h/w 直方图
    ax = axs[0, 1]
    ax.hist(asp, bins=np.arange(0.6, 2.05, 0.08), color='#5c6bc0', edgecolor='w')
    ax.axvline(1.15, color='#e53935', ls='--', lw=1.6, label='及格线 1.15')
    ax.axvline(asp.mean(), color='#1a237e', ls='-', lw=1.4, label='均值 %.2f' % asp.mean())
    ax.legend(fontsize=9, loc='upper right', framealpha=.95)
    ax.set_xlabel('高宽比 h/w（外接框高 ÷ 宽）'); ax.set_ylabel('字数')
    ax.set_title('② 高宽比（对照楷体 1.01）', fontsize=12); ax.grid(alpha=.25)

    # ③ 字脚距线分布
    ax = axs[1, 0]
    from matplotlib.patches import Patch
    ax.hist(ft, bins=np.arange(-10, 15, 1), color='#90a4ae', edgecolor='w')
    ax.axvline(0, color='#e53935', lw=2)
    ax.axvspan(-10, 0, color='#ef5350', alpha=.10); ax.axvspan(0, 3, color='#66bb6a', alpha=.14); ax.axvspan(3, 15, color='#ffa726', alpha=.12)
    leg = [Patch(facecolor='#ef5350', alpha=.35, label='破线 <0：%.1f%%' % s.get('break_line', 0)),
           Patch(facecolor='#66bb6a', alpha=.45, label='骑线 0–3px：%.1f%%' % s.get('ride', 0)),
           Patch(facecolor='#ffa726', alpha=.45, label='浮空 >3px：%.1f%%' % s.get('float_air', 0))]
    ax.legend(handles=leg, fontsize=9, loc='upper right', framealpha=.95)
    ax.set_xlabel('字脚距横线（px，正＝在线上方，负＝压到线下）'); ax.set_ylabel('字数')
    ax.set_title('③ 字脚分布（行内字脚 SD 均值 %.2fpx ＝ %.1f%% 字高；E1 及格 ≤5%%）' % (s.get('row_foot_sd', 0), s.get('row_foot_sd_rel', 0)), fontsize=11)
    ax.grid(alpha=.25)

    # ④ 逐行字脚 SD
    ax = axs[1, 1]
    rows = {}
    for c in chars:
        rows.setdefault(c['row'], []).append(c)
    ids, sds = [], []
    for r, rc in sorted(rows.items()):
        if len(rc) < 4:
            continue
        ids.append(int(r)); sds.append(float(np.std([c['foot'] for c in rc])))
    ax.plot(ids, sds, 'o-', color='#2e7d32', ms=4, lw=1.3)
    thr = 0.05 * h.mean()
    ax.axhline(thr, color='#b71c1c', ls='--', lw=1.2)
    ax.text((ids[-1] if ids else 1), thr + 0.12, '5%% 字高 = %.1fpx' % thr, color='#b71c1c', fontsize=9, ha='right')
    ax.set_xlabel('行号（自上而下）'); ax.set_ylabel('该行字脚标准差 px')
    ax.set_title('④ 逐行字脚参差（越大＝这一行字脚越不齐）', fontsize=12); ax.grid(alpha=.25)

    fig.suptitle(title, fontsize=14, y=0.985)
    plt.tight_layout(rect=[0, 0.01, 1, 0.96])
    plt.savefig(out_png, dpi=130); plt.close(fig)


def make_annot(res, png, out_png, title, scale=True):
    import cv2
    img, ink = load_scan(png, scale=scale)
    chars = res['chars']; lines = res['lines']
    hm = float(np.median([c['h'] for c in chars]))
    cand = sorted([c for c in chars if c['h'] >= 0.85 * hm], key=lambda c: c['axis'])[:8]

    fig = plt.figure(figsize=(13.2, 9.4))
    gs = fig.add_gridspec(3, 4, height_ratios=[1.35, 1.35, 1.05], hspace=0.30, wspace=0.06)
    for i, c in enumerate(cand):
        pad = 8
        xa, xb, ya, yb = max(0, c['x0'] - pad), c['x1'] + pad, max(0, c['y0'] - pad), c['y1'] + pad
        crop = img[ya:yb, xa:xb][:, :, ::-1]
        m = ink[c['y0']:c['y1'] + 1, c['x0']:c['x1'] + 1].astype(np.float32)
        h, w = m.shape; mid = h / 2
        top, bot = m[:int(mid)], m[int(mid):]
        if top.sum() < 1 or bot.sum() < 1:
            continue
        cxt = (top.sum(axis=0) * np.arange(w)).sum() / top.sum()
        cxb = (bot.sum(axis=0) * np.arange(w)).sum() / bot.sum()
        ax = fig.add_subplot(gs[i // 4, i % 4])
        ax.imshow(crop)
        ox, oy = c['x0'] - xa, c['y0'] - ya
        ax.plot([ox + cxb, ox + cxb], [oy, oy + h], color='#1e88e5', ls='--', lw=1.5)
        ax.plot([ox + cxb, ox + cxt], [oy + h * .76, oy + h * .24], color='#e53935', lw=2.6)
        ax.scatter([ox + cxb, ox + cxt], [oy + h * .76, oy + h * .24], s=36, color='#e53935', zorder=5, edgecolor='w')
        ax.set_title('%+.1f°' % c['axis'], fontsize=11.5, color='#b71c1c', pad=3)
        ax.set_xticks([]); ax.set_yticks([])

    # 底部：一行字脚示意（选字数最多的一行）
    rows = {}
    for c in chars:
        rows.setdefault(c['row'], []).append(c)
    r = max(rows, key=lambda k: len(rows[k]))
    rc = sorted(rows[r], key=lambda c: c['x0'])
    ya, yb = lines[r] - 10, lines[r + 1] + 16
    xa, xb = max(0, rc[0]['x0'] - 30), min(img.shape[1], rc[-1]['x1'] + 30)
    ax = fig.add_subplot(gs[2, :])
    ax.imshow(img[ya:yb, xa:xb][:, :, ::-1])
    ax.axhline(lines[r + 1] - ya, color='#1e88e5', lw=1.2)
    for c in rc:
        col = '#e53935' if c['foot'] < 0 else ('#2e7d32' if c['foot'] <= 3 else '#fb8c00')
        ax.plot([c['cx'] - xa], [c['y1'] - ya], marker='v', ms=5, color=col)
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title('字脚示例（蓝线＝印刷横线；▼ 红＝压到线下 绿＝骑线(0~3px) 橙＝浮空(>3px)）', fontsize=11)
    leg = [Line2D([0], [0], marker='v', color='w', markerfacecolor=cc, ms=8, label=l)
           for cc, l in [('#e53935', '压线'), ('#2e7d32', '骑线'), ('#fb8c00', '浮空')]]
    ax.legend(handles=leg, loc='upper right', ncol=3, fontsize=9, framealpha=.9)

    fig.suptitle(title, fontsize=14)
    fig.text(0.5, 0.012, '红线＝字轴（上半墨重心 → 下半墨重心）  蓝虚线＝过下半重心的铅垂线；偏左越远＝越往右下倒',
             ha='center', fontsize=10.5, color='#37474f')
    plt.savefig(out_png, dpi=135, bbox_inches='tight'); plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('result_json'); ap.add_argument('png'); ap.add_argument('out_dir')
    ap.add_argument('--prefix', default='report')
    ap.add_argument('--title', default=None)
    ap.add_argument('--no-scale', action='store_true')
    a = ap.parse_args()
    res = json.load(open(a.result_json, encoding='utf-8'))
    if not res.get('chars'):
        sys.exit('结果 JSON 里没有 chars（样本没跑出来或不是 measure_lined.py 的输出）')
    os.makedirs(a.out_dir, exist_ok=True)
    s = res['summary']
    title = a.title or ('横线纸字迹测量 · %d 字 · 字轴均值 %+.2f° · 高宽比 %.2f' % (s['n'], s['axis_mean'], s['hw']))
    make_chart(res, os.path.join(a.out_dir, a.prefix + '_chart.png'), title)
    make_annot(res, a.png, os.path.join(a.out_dir, a.prefix + '_annot.png'), title, scale=not a.no_scale)
    write_csv(res, os.path.join(a.out_dir, a.prefix + '_summary.csv'))
    print('saved:', os.path.join(a.out_dir, a.prefix + '_chart.png'))
    print('saved:', os.path.join(a.out_dir, a.prefix + '_annot.png'))
    print('saved:', os.path.join(a.out_dir, a.prefix + '_summary.csv'))


if __name__ == '__main__':
    main()
