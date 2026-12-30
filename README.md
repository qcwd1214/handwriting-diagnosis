# handwriting-diagnosis · 手写字迹量化诊断 Skill

> 把「我的字丑不丑 / 斜不斜 / 脱格乱不乱」变成**可核验的数字**：先量、再对照楷体、再按优先级给动作——不靠主观夸或批。

一个写给 AI Agent 的开放格式技能（[Agent Skills](https://docs.claude.com/en/docs/agents-and-tools/agent-skills) 风格的 `SKILL.md` + `references/` + `scripts/`）。装上之后，AI 会用同一套 **7 维 29 项标准**、同一套测量脚本给你的手写字打分，并输出「报告 + 4 联图 + 标注图 + 数据表」四件套。

> English: see [README_EN.md](README_EN.md)

## 演示（合成样本，不是真人手写）

下面三张图是用**本仓库脚本现场跑出来的**：输入是 `examples/make_demo.py` 生成的一页合成样本（行楷字体逐字渲染 + 随机倾斜/缩放/字脚扰动，不涉及任何人的真实手写）。

![输入：合成演示样本](docs/images/demo_sample.png)

*输入：一页 1240×1755 的横线纸合成样本（脚本检出 409 字，其余为漏检/被边界过滤）*

![4 联图输出](docs/images/demo_chart.png)

*`scripts/make_report.py` 输出：① 字轴 CDF（对照 −3° 线与均值）② 高宽比直方图（对照 1.15 线）③ 字脚距线分布（破线/骑线/浮空三段）④ 逐行字脚 SD（对照 5% 字高线）*

![标注图输出](docs/images/demo_annot.png)

*标注图：字轴最倒的 8 个字（红线＝字轴）＋ 一行字脚示意（▼ 压线/骑线/浮空）*

复现命令（约 10 秒）：

```bash
python examples/make_demo.py demo.png --seed 7
python scripts/measure_lined.py demo.png demo.json --debug demo_dbg.jpg
python scripts/make_report.py demo.json demo.png out --prefix demo
```

## 它能做什么

| 维度 | 测什么 | 代表指标（及格线） |
|---|---|---|
| A 骨架 | 斜不斜 | 字轴倾角 \|轴\| ≤ 3°（对照**同字楷体**，不是绝对铅垂） |
| B 结构 | 单字丑多半在这 | 高宽比 ≤ 1.15、上下/左右配重、左旁宽占比 0.38–0.48（对同字楷体 ±5pp）、中宫密度 0.33–0.40 |
| C 笔画 | 成熟度 | 笔画粗细 CV ≤ 0.25、撇捺角度与面积 |
| D 格内定位 | 方格纸 | 字高占格 65–75%、字高 CV ≤ 10%、贴底率 ≤ 10% |
| E 脱格行气 | 横线纸 / 白纸 | 行内字脚 SD ≤ 5% 字高、行倾 ≤ 1°（白纸才作数） |
| F 快写稳定 | 提速后会不会崩 | 快写字高 CV − 常速 ≤ +3pp、快写字轴 ≤ 4° |
| G 正字与部件 | 一票否决 | 偏旁笔形（己/已/巳/弓）、部件间隙 ≤ 5%、左旁宽 ≤ 同字楷体 +5pp、顶底错位 |

外加：**同字楷体参照**（`scripts/kai_metrics.py` 现场渲染楷体同字，量同一套指标）、**61 字回测清单 + 12 字部件表**、**一次只加一条**的 P0–P3 改进动作。

## 自动化程度：哪些是脚本算的，哪些靠模型看

29 项**不是全自动**，安装前先看清楚：

| 来源 | 覆盖的指标 | 项数 |
|---|---|---|
| 脚本直接出数（`measure_lined.py`） | A1 字轴 · B1 高宽比 · D2 字高 CV · D3 贴线/破线/骑线/浮空（横线纸口径）· E1 行内字脚 SD · E2 行倾 · G2 部件间隙 · h_rel 近似 D1 | **8** |
| 楷体参照（`kai_metrics.py`） | A1 / B1 / G2 的参照值 · G3 左右宽比 · G4 顶底错位 | **5** |
| 按口径现写脚本，或模型看图判定 | A2–A4（分组字轴/中竖/横画）· B2–B7（配重/中宫密度等）· C1–C4（笔画质量）· D4 字心偏移 · E3–E4（字距/行距）· F1–F2 快写 · G1 偏旁笔形 | **16** |

## 仓库结构

```
handwriting-diagnosis/
├── SKILL.md                  # 技能入口：硬约束、5 步流程、阈值速查、踩坑
├── references/
│   ├── standards.md          # 7 维 29 项标准 + 复测字表 + 专家依据
│   ├── metrics.md            # 测量口径、公式、踩过的坑、报告规范
│   └── report_template.md    # 报告 md / 4 联图 / 标注图 / CSV 骨架
├── scripts/
│   ├── export_pdf.py         # PDF → PNG（--dpi 150）
│   ├── measure_lined.py      # 横线纸：行线检测 → 自动归一 → 切字 → 字轴/字高/字脚/行倾
│   ├── make_report.py        # 结果 JSON → 4 联图 + 标注图 + summary CSV
│   └── kai_metrics.py        # 楷体参照：同字渲染并量同口径指标
├── examples/
│   └── make_demo.py          # 合成演示样本生成器（行楷字体渲染，非真人手写）
├── docs/images/              # README 演示图（由上一步样本跑出）
├── requirements.txt
├── LICENSE                   # MIT
├── README.md
└── README_EN.md
```

## 安装（任选其一）

### 1) WorkBuddy（腾讯）

- 方式 A（推荐）：左侧「专家·技能·连接器」→ 技能 → **添加技能 → 上传技能** → 选本仓库的 **.zip**（Release 里的 `handwriting-diagnosis-v1.0.0.zip`）或解压后的文件夹 → 自动安装完成。若 Release 附件还没发布，可先用仓库首页绿色 **Code → Download ZIP** 下载源码包，解压后把 `handwriting-diagnosis-main/` 文件夹改名为 `handwriting-diagnosis` 再上传。
- 方式 B：放进用户级技能目录：`~/.workbuddy/skills/handwriting-diagnosis/`（Windows：`C:\Users\<你>\.workbuddy\skills\handwriting-diagnosis\`）。这是 WorkBuddy 实际读取的目录（作者本机实测；部分旧文档写 `~/.codebuddy/skills/`，以 `.workbuddy` 为准）。拷目录时**不用带 `.git`**。
- 上传要求只有两条：包含 `SKILL.md`，且 YAML 头有 `name` 与 `description` —— 本仓库均满足。

### 2) 豆包桌面端（用户技能）

把 `handwriting-diagnosis` 整个文件夹拷到用户技能目录（示例路径）：

```
C:\Users\<你>\AppData\Local\Doubao\User Data\<Profile>\.doubao\agent_mode\workspace\.user_skills\handwriting-diagnosis\
```

### 3) Claude Code / CodeBuddy IDE / Cursor 等支持 Agent Skills 的客户端

- Claude Code：`~/.claude/skills/handwriting-diagnosis/`（或项目内 `.claude/skills/`）
- CodeBuddy：`~/.codebuddy/skills/handwriting-diagnosis/`（或项目内 `.codebuddy/skills/`）

### 4) 不支持 Agent Skills 的平台

把 `SKILL.md` + `references/standards.md` 贴进系统提示 / 自定义指令 / 知识库。能保留「标准 + 流程」，但**脚本跑不了，测量数字会退化为模型肉眼判断**，量化部分不作数。

## 环境依赖

```bash
pip install -r requirements.txt
# numpy · opencv-python · scipy · pillow · pymupdf · matplotlib ；Python ≥ 3.9
```

- 楷体字体：自动查找（Windows `simkai.ttf` → macOS `Kaiti.ttc` → Linux 常见楷体 → `fc-match`），找不到再用 `--font` 指定（如霞鹜文楷）。
- 图表中文字体：`Microsoft YaHei`（其他系统换 PingFang SC / Noto Sans CJK）。
- 演示样本字体：`STXINGKA.TTF`（华文行楷，Windows 自带）优先，退回 `FZSTK.TTF` / `simkai.ttf`。

## 快速上手

```bash
# 1. 样本：PDF → PNG（约 1240×1755，dpi 150）
python scripts/export_pdf.py 样本.pdf out --dpi 150

# 2. 横线纸测量（任意 DPI 自动归一行距；输出逐字 JSON + summary）
python scripts/measure_lined.py out/page1.png result.json --debug dbg.jpg

# 3. 出图：4 联图 + 标注图 + summary CSV
python scripts/make_report.py result.json out/page1.png out --prefix 报告名

# 4. 楷体参照（同字渲染，同一套口径）
python scripts/kai_metrics.py 改 鞭 锻 翻 辩 --out kai.json
```

然后把 `SKILL.md` 交给 Agent，或在对话里直接说「按 handwriting-diagnosis 技能帮我测字迹」，它就会按 5 步流程（导出核对 → 量 → 判定 → 出交付物 → 复测）走。

## 样本要求（很重要）

- **扫描件 / 扫描 App 导出的 PDF**：推荐。手机用扫描全能王「文档扫描」拍完导出（自动切边、去阴影、矫正透视）。
- **相册原图不要直接量**：作者实测 3072×3072 相册原图直接跑召回只有 25–43%、字脚「浮空」虚高到 45% —— 必须经扫描处理。
- **分辨率不用管**：`measure_lined.py` 会自动把行距归一到 59px（1240 宽 @150dpi 的尺度）。同一页实测：100dpi 342 字 −4.77° / 150dpi 310 字 −4.52° / 250dpi 332 字 −4.77°，h/w 1.43–1.47 —— 三种 DPI 结论一致；`--no-scale` 可关闭。
- 会先核对落款日期：旧稿只能当基线，不能算「训练后效果」。

## 已知局限

- 阈值来自「楷体参照 + 硬笔书写文献 + 作者本人多轮样本回测」，用于个人自查和训练跟踪，**不是**考试评分、书法评级或医学结论。
- 面向日常硬笔楷书/行楷；不适用于毛笔书法鉴赏、字体设计、OCR 录入。
- 角度类结论必须与**同字楷体**对照（例如「更」的竖撇本来就是斜的），不能拿绝对铅垂当标准。
- **一键脚本只覆盖横线纸**：方格纸（如申论稿纸）、白纸的流程写在 `references/metrics.md`（检测格线→逐格取字），但还没有封装成脚本，需让 Agent 按口径现写。
- **29 项里脚本直接出数约 8 项**（见上方「自动化程度」）；G1 偏旁笔形（「己」像不像「弓」）目前靠看图人工判定，没有自动识别。
- **阈值是“楷体 + 文献 + 单作者样本”校准的**：对不同写字水平的人是否同样适用，还没有多书写者数据验证。

## 隐私

仓库只含标准、口径、脚本、合成演示样本，**不含任何真人手写样本原文、照片、逐字测量数据、报告或基线数值**。

- 演示图与 `docs/images/` 全部由 `examples/make_demo.py` 合成（行楷字体渲染 + 随机扰动），不是任何人的字迹。
- 脚本无状态：每次运行只读取当次传入的图片，不读取任何历史报告或他人数据；别人用 = 对自己的样本从头量一遍。
- `references/` 里少量数字（如"作者示例 8.2%"、"28.6→30.1px"）来自作者自己的样本，已明确标注为**示意**，不会、也不应被当作其他使用者的基线；真正要比的基线只有使用者自己的历史报告。
- 技能里的默认偏好（如"一次只加一条"）属于通用交互规则，使用者可在对话中直接覆盖。

## Roadmap

- [x] 行距自动归一（任意 DPI 扫描件）
- [x] 跨平台楷体自动查找
- [x] `make_report.py`：4 联图 + 标注图 + summary CSV 一键生成
- [x] 合成演示样本 + 演示图（`examples/make_demo.py`）
- [ ] `measure_grid.py`：方格纸一键测量（格线检测 + 逐格取字 + D1–D4）
- [ ] 白纸行气测量（E2/E4）
- [ ] G1 偏旁笔形自动判别（己/已/巳/弓、攵/夂、礻/衤…）
- [ ] 多书写者样本校准阈值

## 建议的 GitHub Topics

`agent-skills` · `claude-skills` · `handwriting` · `chinese-handwriting` · `handwriting-analysis` · `workbuddy` · `skill`

## License

[MIT](LICENSE)
