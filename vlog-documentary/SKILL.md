---
name: vlog-documentary
description: >-
  把多段手机/相机实拍素材（MP4/MOV/照片）加上地图截图或导航录屏，用 ffmpeg + edge-tts 做成
  中文纪录片风格旅行 VLOG：完整旁白、逐句字幕、电影调色、标题/数据卡/章节卡/地点标签、画中画、
  配乐与混音、抽帧验收。Use when the user asks to 制作/剪辑 VLOG、旅行/摩旅/徒步纪录片、
  给素材配旁白和字幕、把地图融入视频、自动合成成片（≤N 分钟）、或用脚本批量出片时。
---

# vlog-documentary：实拍素材 → 纪录片风格 VLOG

把一堆零散的实拍片段（骑行、爬山、同行者/宠物、寺庙、导航录屏、地图截图）整理成一条
**有叙事线、有旁白、有字幕、有调色、有画中画与图形包装** 的成片。整条流水线只用
`ffmpeg / ffprobe / edge-tts / PIL / numpy / soundfile / pydub`，不依赖 moviepy 或联网大模型。

本技能沉淀自一次真实交付：6 段 4K/2.5K 实拍 + 高德地图截图 + 导航录屏 → 253s、1080p30、
48 句旁白、两处画中画、标题/数据卡/5 张章节卡/5 个地点标签/片尾卡的《冬日山脊线》。

## 何时使用

- 用户给出一批实拍视频（+ 地图/导航录屏/截图），要“剪成一条有旁白的 VLOG / 纪录片”
- 需要：中文旁白与字幕、画中画、地图融入、章节卡、片头片尾、配乐混音
- 需要控制成片时长（如 ≤300s）、规格（1920×1080 / 30fps / H.264+AAC）
- 从零自动化成片，而不是在剪映/PR 里手剪

## 环境自检（开工前一次）

```bash
ffmpeg -version | head -1        # 5.x 可用；确认有 overlay / sidechaincompress / loudnorm
python3 -c "import PIL, numpy, soundfile, pydub, edge_tts; print(edge_tts.__version__)"
# edge-tts 报 403 时：python3 -m pip install -U edge-tts  （7.4+ 才可用）
# 可选：scipy / librosa / cv2（频谱或画面分析用），HF/whisper 模型通常被墙，不要依赖
```

工作目录约定（所有脚本默认从项目根目录运行，可被 `project.json` 覆盖）：

```
<项目>/
  *.MP4 / map.mp4 / map.jpg        # 原始素材
  work/
    script.txt                     # 定稿旁白，一行一句
    timing_plan.json               # 停顿/起始时间计划
    schedule.json                  # 时间表（自动生成）
    tts/lines_final/01.mp3… + info.json
    build/
      assets/  assets_manifest.json
      shots/   base.mp4  narration.wav  music.wav  mix.wav
  project.json                     # 规格 / 字体 / 调色 / 叠层配置
  成片名.mp4
```

把本技能 `scripts/` 下的脚本复制到项目 `work/`（或直接以路径调用），
模板在 `templates/`。深度细节见 `references/pipeline.md` 与 `references/pitfalls.md`，
版式与配色见 `references/design-system.md`。

## 工作流（10 步）

### 1. 探测素材，先看再剪（不要凭文件名猜内容）

```bash
python3 scripts/01_probe.py info *.MP4 map.mp4
python3 scripts/01_probe.py sheet 20261226130900_202650.MP4 work/sheets/650_10s.jpg --every 10 --cols 5
python3 scripts/01_probe.py sheet 20261226130900_202650.MP4 work/sheets/650_zoom.jpg --times 198 200 202 204 206 208
```

- 先 10s 间隔粗看全片找“段落”，再对关键段做 1–2s 间隔精看找“入点/出点”。
- **逐帧确认** 每个候选镜头的首/中/尾三帧：逆光过曝、镜头甩动、手指入镜、路人乱入、
  塑料袋垃圾、重复画面都要在这时剔除（本次返工 19 个镜头全因这些）。
- 同步记录：机位畸变/裁切需求、画面自带时间水印位置、可用作画中画的素材（寺庙、摸狗）。
- 地图素材：`map.jpg` 用 `python3 -c` + PIL 裁出路线局部（通常裁掉顶部状态栏和底部按钮）；
  `map.mp4` 用 `ffprobe` 看时长/分辨率，规划在片头画中画里完整播放一遍。

### 2. 写旁白稿 `work/script.txt`

- 一行一句，**按叙事段落排**（出发→上山→山顶→下谷→登顶→山脊→绕回→寺庙→回家），
  每句 12–35 字，单句语音 3–8 秒；句内可用逗号自然停顿，不要写舞台提示。
- 第一人称、克制、有画面感；只写素材里真实出现的东西（地名、数据、同行者/宠物）。
- 先用 `02_tts.py` 合成出每句真实语音时长，再定稿；不要凭字数估时长。

### 3. 合成旁白 `work/tts/lines_final/`

```bash
python3 scripts/02_tts.py --script work/script.txt --outdir work/tts/lines_final \
  --voice zh-CN-YunxiNeural --rate -4%
```

- 输出 `01.mp3…` 与 `info.json`（每句 total/lead/tail/speech 秒数）；已存在则跳过，改词后删对应 mp3 重跑。
- 记下 `sum(speech)`，成片总长 = 语音总和 + 句间停顿 + 片头片尾留白。

### 4. 排时间表 `work/schedule.json`

```bash
python3 scripts/03_schedule.py --plan work/timing_plan.json --total 253 \
  --out work/schedule.json --tts work/tts/lines_final/info.json
```

- `timing_plan.json`：`start`（首句起点）、`gap`（默认句间停顿 0.35s）、
  `pauses`（句后额外停顿，章节切换处给 0.6–1.2s）、`pinned`（把某句硬锚到时间点）。
- 用 `--total` 把多余时间均匀摊进句间停顿，使最后一句落到目标时长前 10–12s（留片尾）。
- **不要把 `schedule.json` 的 start/end 当作字幕结束**：`end` 是文本结束估算，
  字幕和音频以 `04_narration.py` 产出的 `schedule_actual.json` 的 `actual_end` 为准。

### 5. 旁白音轨 `work/build/narration.wav`

```bash
python3 scripts/04_narration.py --total 253 --schedule work/schedule.json \
  --tts work/tts/lines_final --out work/build
```

- 用 `pydub.detect_leading_silence` 裁掉每句首尾静音，8ms 微淡入淡出，按 `start` 精确落位；
- 生成 `narration_raw.wav` → ffmpeg 链（highpass 70、180Hz/3.6kHz 微提、air 1.5dB、
  acompressor、`loudnorm=I=-17:TP=-2:LRA=7`）→ `narration.wav`；同时写 `schedule_actual.json`。

### 6. 定镜头表 `work/build/shots.json`

按时间顺序为每个镜头指定 `{n, t0, t1, src, src_in, fadein?, fadeout?, eq?}`：

- `t0/t1` 是成片时间，必须首尾相接、对齐到帧（`t*30` 取整，总帧数 × 1/30 = 成片时长）；
- `src` 是 `project.json.sources` 的短名；`src_in` 是素材入点；核验 `src_in + (t1-t0) <= 素材时长`；
- 每句旁白对应 1–2 个镜头；**切换点落在句首/句中关键词**（例如“山顶到了”→“到顶”镜头，
  “一鼓作气，登上紫山”→登山者镜头，“只是太阳，已经换了一个角度”→太阳穿过松林）；
- 相邻镜头不要用同一素材同一时段；同一场景可用不同取景做硬切；
- 章节边界处给上一镜 `fadeout: 0.3`、下一镜 `fadein: 0.35`，开片 `fadein: 1.2`，片尾 `fadeout: 1.4`；
- 默认统一调色：`eq=contrast=1.035:saturation=1.015:brightness=0.003:gamma=0.985`，
  `colorbalance=rs=-0.012:bs=0.022:rm=0.022:bm=-0.016`，`vignette=PI/6.0`，`unsharp=5:5:0.22`；
  个别镜头（逆光/雪地/室内）用单镜 `eq` 覆盖，幅度要小（contrast ≤1.04，saturation ≤1.03）。

### 7. 图形 & 字幕（PIL 透明 PNG）

- 复制 `scripts/vlog_graphics.py` 与 `scripts/05_graphics_example.py` 到项目，改文案/坐标；
- 统一视觉：宋体大字标题 + 无衬线正文 + DIN/Avenir 数字，奶油白/暖金/深墨色半透明卡片；
  详见 `references/design-system.md`；
- 每张图用 `reg(name,x,y,t0,t1,fi,fo,z)` 登记到 `assets_manifest.json`；
- 片头：左侧渐变压暗层（`open_dim.png`）+ 标题块 + 地图画中画卡片 + 数据卡（20.9km 等）；
- 走错路/岔路：地图局部圆角画中画 + 红色标签；
- 寺/远景等“说到但主画面没有”：右下圆角画中画卡片（视频见第 9 步）；
- 章节卡 5 张、地点标签 3–5 个、片尾压暗层 + 片尾卡（标题、3 组数据、一句话、音乐署名）；
- **字幕**：`vlog_graphics.build_subtitles()` 按句号/问号/分号断成 ≤2 行，
  48–52px 加粗无衬线、白字 + 3px 深色描边 + 柔和投影，底部基线 y≈1044，
  字幕 PNG 画布 1920×200 放 y=880；显示区间 = `start-0.06` → `min(actual_end+0.20, 下句start-0.05)`，淡入淡出 0.14s。

### 8. 电影感底片 `work/build/base.mp4`

```bash
python3 scripts/06_shots.py --project project.json --shots work/build/shots.json --work work/build
# 只重渲染个别镜头（改镜头后）：
python3 scripts/06_shots.py --only 18,59 --project project.json --shots work/build/shots.json --work work/build
```

- 每镜：`crop → scale 1920x1080 lanczos → fps 30 → 调色 → 淡化 → yuv420p`，`libx264 -preset veryfast -crf 15`，
  GOP 30、`-video_track_timescale 15360`，4 线程并行；全量渲染后 concat（`-c copy`）成 `base.mp4`。
- 中途抽帧验收底片（按每句旁白中点抽帧拼 5×5 联系表），有问题就只重渲问题镜头再 concat。
- 4K 素材的裁切参数写进 `project.json.crop`（本次手机素材带边缘畸变，`crop=2454:1380:53:0` 后再缩放）。

### 9. 配乐 & 混音 `work/build/mix.wav`

```bash
# 1) 下载 CC-BY 配乐并转 48k 立体声 wav（例：incompetech / Free Music Archive）
curl -L -A "Mozilla/5.0" "https://incompetech.com/music/royalty-free/mp3-royaltyfree/<Name>.mp3" -o work/music/<Name>.mp3
ffmpeg -i work/music/<Name>.mp3 -ac 2 -ar 48000 work/music/<Name>.wav
# 2) 按 music_plan.json 剪辑、叠轨、做淡入淡出与首尾留白增益
python3 scripts/07_music.py --plan work/music_plan.json --out work/build/music.wav
# 3) 旁白 + 配乐，侧链压缩自动压低配乐
python3 scripts/08_mix.py --narration work/build/narration.wav --music work/build/music.wav \
  --out work/build/mix.wav --total 253
```

- 配乐宁缺毋滥：2 首氛围不同的曲子分段叠化（如 72BPM 微电子 + 钢琴即兴），
  旁白段压低 2–3dB，片头/片尾纯音乐处抬高 4–5dB，收尾前 5s 渐弱到静音；
- 混音链：`sidechaincompress=threshold=0.018:ratio=7:attack=25:release=550` + `amix` + `alimiter=limit=0.94`；
- 验收：`ebur128` 看 `I ≈ -17 ~ -16 LUFS`、真峰值 ≤ -0.5 dBFS；分别量“纯音乐/旁白/句间”RMS。
- 音乐必须可商用且署名：CC BY 曲目写入片尾卡“Music: … — Artist (site) · Licensed under CC BY 3.0”。

### 10. 最终合成 & 验收

画中画视频先做成带圆角的 alpha MOV（`qtrle` + `argb`）：

```bash
ffmpeg -y -i map.mp4 -loop 1 -framerate 30 -i work/build/assets/map_mask.png -filter_complex \
 "[0:v]scale=444:762:flags=lanczos,fps=30,format=rgba[m];[1:v]format=gray[msk];[m][msk]alphamerge,format=argb[out]" \
 -map "[out]" -t 15.134 -c:v qtrle -pix_fmt argb work/build/pip_map.mov
```

在 `project.json.pip_videos` 登记 `{name,path,x,y,t0,t1,fi,fo,z}`，然后：

```bash
python3 scripts/09_final.py --test 20.6       # 先出 20s 小样检查片头所有叠层
python3 scripts/09_final.py                   # 全量：overlay 图层树 + 字幕 + mix.wav → 成片
```

- 图层按 `z` 排序叠加（z：地图卡 15 → 标题/卡 10–32 → 标签 25 → 画中画 35 → 片尾 40–45 → 字幕 100）；
- 每层独立 `fade alpha` + `enable='between(t,t0,t1)'`；字幕放最后叠，保证不被任何卡片盖住；
- 成片：`libx264 -preset fast -crf 20 -g 60`，`aac 192k 48k stereo`，`+faststart`。

验收（必须做）：

```bash
python3 scripts/10_verify.py --input 成片.mp4 --probe
python3 scripts/10_verify.py --input 成片.mp4 --every 10 --out work/verify   # 拼联系表逐张看图
```

- `ffprobe`：时长、分辨率、帧率、编码、音轨、`nb_frames`、大小；
- 完整解码无报错：`ffmpeg -v error -i 成片 -f null -`；`ebur128` 响度/峰值；
- 联系表逐格检查：字幕压脸/压关键主体、画中画挡镜头、错字缺字、黑帧/坏帧、片尾是否正常渐黑；
- 按每句旁白中点抽帧复查“图文对应”，重点检查章节切换、画中画出现/消失、片尾卡文字完整性。

## 关键红线

1. **先逐帧看图再定镜头**；粗看“看起来没问题”的段落放大后常有甩镜、垃圾、近景人头。
2. **单镜头只做一件事**：如果素材里有镜头甩开主体（如紫山被树枝/门柱挡住 2s 再回来），
   宁可拆成两个镜头，也不要把废画面留在成片里。
3. **字幕与旁白稿逐字一致**（包括“一个句号” vs “个句号”这类小差异）。
4. **帧对齐**：镜头边界用 `round(t*fps)` 取整，总帧数守恒；拆/并镜头后重算总帧数再 concat。
5. **别在成片里直接用相机原声**（风噪大）；旁白 + 自制配乐已足够。
6. **涉及真实人物**：保留不超过 2–3s 的自拍/同行者正脸，作为情感点而不是主体。
7. **测试渲染先行**：全量渲染 4–6 分钟，先 `--test 20` 验证叠层与滤镜脚本；旧进程/旧文件先清掉。

## 目录

| 路径 | 用途 |
|---|---|
| `scripts/01_probe.py` | 素材探测 + 带时间戳联系表 |
| `scripts/02_tts.py` | edge-tts 逐句合成 + 时长统计 |
| `scripts/03_schedule.py` | 旁白时间表（停顿/锚点/总长拟合） |
| `scripts/04_narration.py` | 旁白落位、降噪美化、响度归一 |
| `scripts/vlog_graphics.py` | PIL 图形库（字体/文字/卡片/字幕/清单） |
| `scripts/05_graphics_example.py` | 本项目完整图形脚本范例（复制后改文案） |
| `scripts/06_shots.py` | 镜头表 → 规范化调色片段 → 底片 |
| `scripts/07_music.py` | 配乐剪辑/叠轨/自动化/淡入淡出 |
| `scripts/08_mix.py` | 旁白 + 配乐侧链混音 |
| `scripts/09_final.py` | 叠层 + 画中画 + 字幕 + 音频 → 最终成片 |
| `scripts/10_verify.py` | 技术探测 + 联系表抽帧验收 |
| `templates/*.json` | project / shots / timing_plan / music_plan 模板 |
| `references/pipeline.md` | 实战全过程时间线、素材选镜、画中画/调色/字体细节 |
| `references/design-system.md` | 字体、配色、版式坐标与文案风格 |
| `references/pitfalls.md` | 踩坑与修复清单（TTS 403、过曝镜头、错位、字库缺字…） |
