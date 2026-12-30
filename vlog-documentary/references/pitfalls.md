# 踩坑与修复清单

按类别整理，遇到问题时先查这里。

## 环境 / 依赖

| 现象 | 原因 | 解决 |
|---|---|---|
| `edge-tts` 返回 403 / 空 mp3 | 旧版协议被服务端拒绝 | `python3 -m pip install -U edge-tts`（本次使用 7.4.3）；合成后检查文件 >1KB 并重试 |
| 想用 whisper/whisperX/HF 模型做字幕对齐 | 模型下载被墙/不可用 | 不要依赖；自己写稿 + edge-tts 逐句合成 + `detect_leading_silence` 测时长 |
| ffmpeg 报 `No such filter: 'ass'` / `subtitles` | 本机 ffmpeg 5.1.2 构建无 libass/freetype | 字幕改用 PIL 渲染透明 PNG + overlay；如需 SRT 可单独导出 |
| 尝试 `-c:v h264_videotoolbox` | 硬件编码参数/可用性未验证 | 统一用 `libx264`：片段 `veryfast/crf15`，成片 `fast/crf20` |
| 日志大量 `swscaler No accelerated colorspace conversion` | 软色域转换警告 | 可忽略（`-loglevel warning` 下会刷屏，必要时静音） |
| 没有 moviepy | 不需要 | 全流程 ffmpeg + PIL + numpy + pydub + soundfile |
| incompetech 下载很慢/卡住 | 站点限速 | 放后台 `curl -L -A "Mozilla/5.0" ... &`；下完 ffmpeg 转 48k 立体声 wav |
| HF `transformers` 的 `dnn_classify` 等 pipeline 报模型支持 | 误以为能本地分类/标注 | 不代表可用；画面判断靠人看联系表 |

## 素材选镜

1. **粗看联系表不够**：10s 间隔看起来都行的镜头，放大 1–2s 步进逐帧看会暴露：
   逆光过曝（V654 26–31s、V657 6–17s）、虚焦、镜头甩开主体（V650 255s 门架、260.5–263s 拍树/路）、
   构图差（签字杆/臀部/垃圾）、路人或杂物（V650 278–282 SUV、V657 288–290 手/杂物）。
   → 每个入选镜头抽首/中/尾三帧复核；本次二次修片换了 19 镜。
2. **一个连续素材里有“甩镜”**：不要整段留，拆成两段或换入点；
   紫山镜头在 84.58–88.60 与 88.60–92.56 拆成 s18/s59。
3. **以实际地物支撑旁白**：V652 70–130 是滑雪坡/松林远山，不是“下谷”；“下谷”用 V652 132–139 黑妞碎石坡下行或 V654 的谷底镜头。
   旁白说什么，就找素材里真正对应的画面。
4. **素材时长校验**：`src_in + (t1-t0) <= 素材时长 - 0.02`，渲染前 `assert`；否则截到黑帧/尾帧卡住。

## 旁白 / 时间表 / 字幕

- **旁白文本改了一个字，字幕也要改**：本次第 44 句旁白“画个句号”、字幕曾写成“画一个句号”，
  逐句 diff 后修正；改后只需重渲该句 PNG 和重跑最终合成。
- **`schedule.json` 的 end 不是实际话音结束**：edge-tts 首尾有静音，`schedule_actual.json` 的 `actual_end` 才是依据；
  字幕 `t1 = actual_end + 0.20`，并 `min(下句 start - 0.05)` 防止与下一句重叠。
- **字幕时长与下一句间隔太小**：句间 gap 0.35s 时 subtitle 会几乎连在一起，淡入淡出 0.14s 可接受；
  若切分到字中间（“一个/句号”），手动给 `subs[i] = [行1, 行2]`。
- **加句/删句后**：重新跑 `02_tts.py`（新增句无文件会自动合成）→ `03_schedule.py` → `04_narration.py` → 改 `subs` 列表长度断言 → `assets.py` → 重渲 base 中受影响镜头 → `09_final.py`。
  改句子文本后记得删对应 mp3 再合成。
- **总长不够/超出**：`--total` 拟合只调句间空隙（最小 min_gap=0.22s）；仍不够就删句或缩短文本，不要强压成 0 间隔。

## 图形（PIL）

- **字体缺字形**：`◈`、`✕`、`↕` 等在后备字体里是空框/豆腐块；用 `● × → ← ↑ ｜ ·` 或中文
  （如“寺”）并实际看图确认。每新增一个符号都抽出成片对应帧或直接看 PNG。
- **章节卡别加半透明大阴影块**：案例 ch2.png 用大块半透明黑底压暗画面，已删；只留文字投影或极小的竖条。
- **字幕遮挡**：字幕 y=880 放在底部 200px 内；关键人物脸部/小狗通常靠上或居中。画中画放右侧（x≥1350 或右下），
  标签放左下 (64,950)，三者互不冲突；每张联系表检查“字幕不压脸、标签不挡主体、PiP 不盖字幕”。
- **超长文字**：`tag()` 宽度自适应；标题/章节标题 >6 字要缩字号或拆两行，不要溢出 680 画布。
- **缺素材时**：`05_graphics_example.py` 依赖 `map.jpg` 做地图卡；无地图就跳过该卡和 PiP，不要留空白占位。
- **字幕 PNG 体积**：48 张各 ~50–200KB，overlay 输入多但可接受；不要在最终渲染时每帧重算文字。

## ffmpeg 合成

- **overlay 时间错位**：PNG 用 `-loop 1 -framerate 30 -t D+0.05 -i` 输入后，滤镜必须
  `trim=duration=D,setpts=PTS-STARTPTS,fps=30,format=rgba,fade alpha,setpts=PTS+t0/TB`，
  再 `overlay=...:eof_action=pass:enable='between(t,t0,t1)'`；否则 PNG 从 0 秒开始或提前结束。
- **画中画（qtrle mov）**：输入不带 `-loop`，`D = min(t1,TEND)-max(t0,T0)` 直接 trim；圆角靠 alphamerge 的 mask。
- **图层顺序**：按 z 排序叠加；字幕 z=100 最后。顺序错了卡片会压住字幕。
- **帧对齐/总帧数**：每镜 `f0=round(t0*30), f1=round(t1*30), N=f1-f0`；concat 前核算 ΣN = 期望总帧数（本次 7590）。
  改镜头时长后总帧数会变，`09_final.py` 的 `total` 与 `mix.wav` 长度要同步（成片时长 = 总帧 / 30）。
- **list.txt 顺序**：镜头编号不连续（s59 插在 s18 之后）时，list 必须按时间顺序手写/按 shots 数组顺序生成，
  不能 `glob` 排序（会变成 s01..s19..s59，s59 跑到片尾）。渲染 `--only 18,59` 不会改 list，需手动重建或 `--rebuild-base`。
- **`-ss` 输入定位**：片段渲染用 `-ss src_in -i src -t dur+0.12 -frames:v N`，多给 0.12s 余量再锁帧数，
  防止关键帧/浮点误差导致少 1 帧。
- **章节处黑帧/闪白**：上一镜 `fadeout 0.3`、下一镜 `fadein 0.35`，合成后总时长不减；片头 `fadein 1.2`、片尾 `fadeout 1.4`。
- **旧进程/旧文件**：重渲前确认没有旧 ffmpeg 进程占用；渲染前删旧 `test_intro.mp4`/目标片段，避免误用上一次结果。
- **`-filter_complex_script` 调试**：脚本 `09_final.py` 把 fc 写到 `work/build/filter_final.txt`；
  大滤镜图报错时先用 `--test 20` 小样验证。
- **AAC 帧数**：成片 253.0s 对应 AAC 11861 帧（48k）；`nb_frames` 用 ffprobe 确认。

## 配乐 / 混音

- **音乐压过人声**：`sidechaincompress` 阈值 0.018 / ratio 7 是把旁白当 sidechain，若配乐本身很响先把
  `volume` 降到 0.8–0.9 或降低配乐 gain_db；混完看人声段与间隙 RMS。
- **叠化处爆音/突然变大**：两首曲子的 `fade_in/fade_out` 区间要重叠 7–8s，且前一首淡出后再静音。
- **片头片尾纯音乐太轻**：用 `automation` 在 0–3.6s +5dB、242.9–253s +4dB；左边界 1.2s 线性过渡。
- **署名**：CC BY 音乐必须片尾卡署名（曲名、作者、站点、协议）；替换音乐时同步改 `end_card` 文字。
- **原声**：风噪/车噪大，直接丢弃相机原声，只用旁白+配乐；如保留环境音（寺庙钟声等）单独评估。

## 验收

- `ffprobe` 检查项：duration、size、bit_rate、video codec/profile/width/height/r_frame_rate/pix_fmt/nb_frames、
  audio codec/sample_rate/channels/bit_rate；完整解码 `-f null -` 无 error。
- 联系表至少覆盖：每 10s 一帧（5×5×5=125 格）+ 章节边界前后 + 每个 PiP 出现/消失点 + 最后 10s 片尾；
  逐张看图，而不是只看脚本输出。
- 按每句旁白中点抽帧拼表核对“图文对应”；重点看拆镜/换镜处（本次 s18/s59 边界 88.6s）。
- 片尾：渐黑后是否有残留亮帧、片尾卡文字是否完整可读、音乐署名是否在。
- 输出文件写在项目根目录，名字含片名与规格（`冬日山脊线_摩旅VLOG_1080p.mp4`）。
