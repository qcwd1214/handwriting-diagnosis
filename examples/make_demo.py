#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「合成演示样本」——不是真人手写！

1240×1755 白底 + 粉色横线（行距 58.6px，同 150dpi 扫描件）+ 行楷字体逐字渲染，
并给每个字加随机旋转（逐字 N(−5°, 3°)，裁剪到 [−12°, 5°]）、随机缩放、随机字脚位置（压线/骑线/浮空）。
注意：行楷字体自带右倾，实测（--seed 7）样张的「字轴」均值 ≈ +1.2°、不是旋转角的均值——字轴是
「上半墨重心→下半墨重心」的测量结果，与旋转角不是同一回事。
用来测试脚本、复现 README 里的演示图。

用法:
  python examples/make_demo.py demo.png [--seed 7] [--font C:\\Windows\\Fonts\\STXINGKA.TTF]
"""
import argparse
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1240, 1755
STEP, Y0, NLINES = 58.6, 170.0, 25      # 25 条线 → 24 行字带
FONT_CANDIDATES = [
    r'C:\Windows\Fonts\STXINGKA.TTF',    # 华文行楷
    r'C:\Windows\Fonts\FZSTK.TTF',       # 方正舒体
    r'C:\Windows\Fonts\simkai.ttf',      # 楷体
    '/System/Library/Fonts/Supplemental/Kaiti.ttc',
]

# 公版古诗文，不含个人信息
TEXT = (
    "君子曰学不可以已青取之于蓝而青于蓝冰水为之而寒于水木直中绳輮以为轮其曲中规虽有槁暴不复挺者輮使之然也"
    "故木受绳则直金就砺则利君子博学而日参省乎己则知明而行无过矣吾尝终日而思矣不如须臾之所学也吾尝跂而望矣"
    "不如登高之博见也登高而招臂非加长也而见者远顺风而呼声非加疾也而闻者彰假舆马者非利足也而致千里假舟楫者"
    "非能水也而绝江河君子生非异也善假于物也积土成山风雨兴焉积水成渊蛟龙生焉积善成德而神明自得圣心备焉"
    "故不积跬步无以至千里不积小流无以成江海骐骥一跃不能十步驽马十驾功在不舍锲而舍之朽木不折锲而不舍金石可镂"
    "学而时习之不亦说乎有朋自远方来不亦乐乎人不知而不愠不亦君子乎吾日三省吾身为人谋而不忠乎与朋友交而不信乎"
    "传不习乎温故而知新可以为师矣学而不思则罔思而不学则殆由诲女知之乎知之为知之不知为不知是知也"
)


def pick_font(user_font=None):
    import os
    cands = ([user_font] if user_font else []) + FONT_CANDIDATES
    for c in cands:
        if c and os.path.exists(c):
            return c
    raise SystemExit('找不到行楷/楷体字体，请用 --font 指定')


def render_glyph(ch, font, size):
    """把单字渲染成 alpha 掩膜（0=无墨，255=墨），裁到墨迹外接框。"""
    tmp = Image.new('L', (size * 3, size * 3), 0)
    d = ImageDraw.Draw(tmp)
    d.text((size, size), ch, font=font, fill=255)
    bb = tmp.getbbox()
    if bb is None:
        return None
    return tmp.crop(bb)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--font', default=None)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)

    font_path = pick_font(a.font)
    font = ImageFont.truetype(font_path, 42)

    # 1) 纸底 + 粉线
    paper = Image.new('RGB', (W, H), (250, 249, 246))
    d = ImageDraw.Draw(paper)
    lines = [Y0 + i * STEP for i in range(NLINES)]
    for y in lines:
        d.line([(70, round(y)), (W - 70, round(y))], fill=(233, 188, 200), width=2)

    # 2) 逐字渲染墨迹层
    ink = Image.new('L', (W, H), 0)
    hw = [0] * len(lines)
    x0, cell = 92, 46
    ncol = 22
    k = 0
    for r in range(1, NLINES - 1):          # 第 0 行留空当页眉
        line_y = lines[r + 1]               # 字脚贴的线
        for c in range(ncol):
            ch = TEXT[k % len(TEXT)]
            k += 1
            g = render_glyph(ch, font, 42)
            if g is None:
                continue
            # 随机缩放 / 旋转（旋转后裁回墨迹外接框，否则 padding 会破坏字脚定位）
            sc = float(np.clip(rng.normal(1.0, 0.07), 0.84, 1.2))
            g = g.resize((max(4, int(g.width * sc)), max(4, int(g.height * sc))), Image.BICUBIC)
            ang = float(np.clip(rng.normal(-5.0, 3.0), -12, 5))
            g = g.rotate(ang, resample=Image.BICUBIC, expand=True)
            # 旋转会产生极淡的 bicubic 边缘光晕，按阈值取外接框，否则字脚会整体上移 3~4px
            bb = g.point(lambda v: 255 if v > 48 else 0).getbbox()
            if bb is None:
                continue
            g = g.crop(bb)
            g = g.resize((g.width, int(g.height * 1.12)), Image.BICUBIC)
            # 字脚位置：压线 / 骑线 / 浮空（−3.2px 为实测标定偏移：把「设定的 foot」映射到「扫描后墨迹阈值测到的 foot」）
            u = rng.random()
            if u < 0.35:
                foot = rng.uniform(-3.5, -0.5)
            elif u < 0.80:
                foot = rng.uniform(0.0, 3.0)
            else:
                foot = rng.uniform(3.5, 8.0)
            foot -= 3.2
            cx = int(round(x0 + cell * c + cell / 2 + rng.uniform(-1.5, 1.5) - g.width / 2))
            top = int(round(line_y - foot - g.height))
            ink.paste(255, (cx, top), g)
    ink = ink.filter(ImageFilter.GaussianBlur(0.7))

    # 3) 合成墨色
    ink_rgb = Image.new('RGB', (W, H), (38, 42, 56))
    paper.paste(ink_rgb, (0, 0), ink)
    paper.save(a.out)
    print('saved', a.out, 'font', font_path)


if __name__ == '__main__':
    main()
