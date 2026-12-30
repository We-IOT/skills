# 实战全过程（案例：《冬日山脊线》253s 摩旅 VLOG）

本文件记录一次真实交付的时间线、参数与选镜依据，供复用技能时对照。
项目结构、脚本用法见 `SKILL.md`；配色版式见 `design-system.md`；踩坑见 `pitfalls.md`。

## 0. 输入与输出

| 项 | 值 |
|---|---|
| 实拍素材 | 6 段手机 4K/2.5K 视频，约 15 分钟：`20261226130900_202650.MP4`（650）、`…131400_202651`（651）、`…132611_202652`（652）、`…133612_202654`（654）、`…135112_202657`（657）、`…141112_202661`（661） |
| 地图素材 | `map.jpg`（高德路线截图：20.9 km、1h19m、步行/骑行段）、`map.mp4`（15.1s 导航录屏） |
| 叙事主题 | 2026-12-26 邯郸晴，骑摩托到山脚 → 爬小山 → 下谷 → 登紫山 → 沿山脊绕回 → 进佛光禅寺 → 回家；小狗“黑妞”贯穿 |
| 成片 | 《冬日山脊线》`冬日山脊线_摩旅VLOG_1080p.mp4`，253.0s（4:13），1920×1080@30，H.264 High / yuv420p，AAC 48k 立体声 192k，约 1.0 GB（34 Mbps），`+faststart` |
| 旁白 | edge-tts `zh-CN-YunxiNeural` rate `-4%`，48 句，`sum(speech)≈203s` |
| 配乐 | Kevin MacLeod《Deliberate Thought》+《Meditation Impromptu 01》（incompetech.com，CC BY 3.0，片尾署名） |
| 镜头 | 59 段（s01–s59，s59 插入在 s18 之后），总帧 7590 |
| 叠加物 | 20 个静态 PNG + 48 张字幕 + 2 个画中画视频 = 70 个 overlay |

## 1. 素材探测与选镜（最耗时、最值得做的一步）

1. `01_probe.py info` 看每段时长/分辨率/fps/码率，记录总时长。
2. `01_probe.py sheet <src> out.jpg --every 10 --cols 5` 粗看全段（每段 3–5 张联系表），
   用纸笔/文本记下 `时间 → 画面内容` 草图。
3. 对候选段落 `--start/--end --every 2` 或 `--times 198 200 202`（1–2s 步进）精看，
   找每镜的可用入点/出点。
4. 对最终选定的 59 个入点，**每镜抽首/中/尾三帧**放大复核。二次修片替换了 19 个镜头，全部是这一步发现的：
   - 逆光过曝、糊：V654 26–31s、V657 6–17s；
   - 镜头甩开主体：V650 255s 门架、260.5–263s（拍树/路后紫山），拆成两段并改入点；
   - 构图差：签字杆、臀部、垃圾入镜；
   - 路人/杂物：V650 278–282 有 SUV 抢镜；V657 288–290 有手/杂物入镜；
   - 虚焦。
5. 标记可用作画中画的素材：`map.mp4` 整段（片头右侧圆角 PiP）、V661 42s 起寺庙檐角（正文说到“佛光禅寺”时右下小 PiP）。

### 案例：素材内容速查（选镜时直接引用）

| 素材 | 可用内容 | 时间点（源时间秒） |
|---|---|---|
| V650 | 出发/骑行/街道/铁塔+路/营地门架摩托/紫山远景（分两段） | 24、36.4、49、76.0、164.5、170.0、202.8、263.1、256.4、267.4、285.9 |
| V651 | 骑行到达、山脚 | 32.8 等 |
| V652 | 滑雪坡/松林远山（**不可当“下谷”**）70–130；黑妞碎石坡下行 132–139；登山者/红衣人沿碎石脊上爬 279–293；另有 5.4、51.5、63.2、124.6、128.6 |
| V654 | 下谷、枯草、碎石坡、登顶 | 7.2、31.0、32.3、172.0、275.5 |
| V657 | 黑妞嗅地/长影最佳 163–202；山脊松林；绕回小山 | 39.8、52.0、162.9、195.6、264.0、275.8 |
| V661 | 寺庙（42s 起 PiP）、下山、黑妞台阶、回家 | — |

辅助素材 `work/sheets/*.jpg`、`work/frames/` 可保留供复核。

## 2. 旁白稿与时间表

- `work/script.txt` 48 行，一行一句；初稿 → `02_tts.py` 实测语音时长 → 调整句数与长短；
- `work/synth_final.py` 原始写法：逐句 edge-tts，Semaphore(4) 并发，失败重试 4 次，
  已存在且 >1KB 的 mp3 跳过；`detect_leading_silence(-40dB)` 测 lead/tail/speech。
- 实际每句语音 3–8 秒，总语音 ≈203s；48 句落在 4.0s → 约 242.4s（最后一句结束），
  之后片尾 10s 纯音乐与渐黑。
- 句子与镜头对应不是 1:1：章内多为 1 句 1 镜（4–6s），情绪句（“那就上吧。”）单镜 1.5–2s。
- 返工时若改了旁白文本，同步改旁白稿、`assets.py` 里的 `subs[i]`、字幕 PNG、以及
  `schedule_actual.json` 之后的字幕时间；并用 grep 确认全片字幕与旁白逐字一致
  （案例：第 44 句“画个句号”vs“画一个句号”）。

## 3. 旁白音轨

`build_narration.py` 按 start 把每句裁首尾静音、8ms 淡入淡出后写入 48k 单声道 float buffer，
再经 ffmpeg 链：

```
highpass=f=70,
equalizer=f=180:t=q:w=1.0:g=1.2,
equalizer=f=3600:t=q:w=1.2:g=1.5,
treble=g=1.5:f=8500,
acompressor=threshold=0.12:ratio=2.2:attack=8:release=160:makeup=1.6,
loudnorm=I=-17:TP=-2:LRA=7,aresample=48000
```

输出 `work/build/narration.wav`（48k 立体声）与 `schedule_actual.json`（`actual_end` 是字幕依据）。

## 4. 章节结构（5 章，可作模板）

| 章 | 时间（约） | 标题 | 内容 |
|---|---|---|---|
| 01 | 0–25.5 | 出发 | 日期天气、摩托、20.9km 数据卡、地图 PiP |
| 02 | 25.5–77 | 山脚 | 小山、佛光寺远望、决定走到对面最高的山 |
| 03 | 77–135 | 下谷 | 西面小路、碎石、枯草松林、黑妞蓝衣服 |
| 04 | 135–187 | 登紫山 | 无缓冲山脊路、碎石松动、黑妞折返、登顶、寺 PiP |
| 05 | 187–253 | 山脊与回程 | 沿脊向北、影子拉长、绕回小山、寺庙、回家、片尾 |

章节卡坐标约左上 `(64, 56)`，每章开头 4–5 秒；章节切换上一镜 `fadeout 0.3–0.32`、下一镜 `fadein 0.35`。
**章节卡不要加半透明大阴影块**（案例 ch2.png 黑块压画面，已删）。

## 5. 分镜与渲染

- `work/build_shots.py`：59 镜，`(n, t0, t1, src, src_in, opts)`；统一滤镜串：
  `crop=2454:1380:53:0, scale=1920:1080:lanczos, fps=30, eq(1.035/1.015/0.003/0.985), colorbalance(rs-0.012 bs0.022 rm0.022 bm-0.016), vignette=PI/6.0, unsharp=5:5:0.22:5:5:0.0`，
  个别逆光/雪景镜用 opts.eq 微调（contrast≤1.04, saturation≤1.03）。
- 片头 s01 fadein 1.2s；片尾 s59? 实际最后一镜 fadeout 1.4s；章节边界 0.3/0.35s。
- 渲染：`libx264 -preset veryfast -crf 15 -g 30 -keyint_min 30 -sc_threshold 0 -video_track_timescale 15360`，
  每镜先 `-ss src_in -t dur+0.12` 再 `-frames:v N` 锁帧数；4 线程并行。
- 拼接：`list.txt` 按 shots 顺序（s59 手工放在 s19 前）→ `concat -c copy` → `base.mp4`（7590 帧，253.0s）。
- 重渲：`python3 work/build_shots.py 18,59`（只渲指定镜）后手工重建 list 并 concat。
  concat 前用 `ffprobe -count_frames` 或帧数求和确认总帧 = 7590。

## 6. 配乐与混音

- `work/build_music.py`：A《Deliberate Thought》0s 起截 174.5s，gain −2.0dB，
  fade in 2.0s，本地 160.5–169.8s 淡出到静音；B《Meditation Impromptu 01》取 18.0–109.5s，
  放到全局 162.0s，gain +3.2dB，7.5s 淡入，本地 85.0–90.7s 淡出（全局 247–252.7s）；
  自动化：0–3.6s +5dB、3.6–4s 线性过渡、242.9–253s +4dB；整体 0.6s 淡入 / 0.5s 淡出；
  peak>1.1 才缩放。输出 `work/build/music.wav`（float32）。
- 混音 `08_mix.py`：`[1:a]volume=0.95[m]; [0:a]asplit[n1][n2]; [m][n1]sidechaincompress=threshold=0.018:ratio=7:attack=25:release=550:makeup=1:level_sc=1[md]; [n2][md]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.94`。
  结果约 −17.5 LUFS，peak −0.6 dBFS。
- 配乐来源：incompetech 页面 `https://incompetech.com/music/royalty-free/mp3-royaltyfree/<Name>.mp3`
  直下可能很慢，放后台 `curl -L -A "Mozilla/5.0"`；片尾卡必须写 `Music: Deliberate Thought / Meditation Impromptu 01 — Kevin MacLeod (incompetech.com) · Licensed under CC BY 3.0`。

## 7. 图形与字幕（`work/assets.py` → `assets_manifest.json`）

清单：`static` 20 项、`subs` 48 项，每项 `{name,x,y,t0,t1,fi,fo,z}`。
20 个静态物：`open_dim`、`title_block`、`stats_card`、`chapter1..5`、`tag_*` 5 个地点标签、
`wrongturn_map`（错路/岔路地图卡：裁 `map.jpg` 路线局部圆角，红标签）、`temple_card`（佛光寺 PiP 卡片）、
`end_dim`、`end_card`，以及地图卡底/圆角遮罩、寺庙 PiP 遮罩等。
字幕：48 句多数 2 行，切分在逗号/分号/句号；字体 Hiragino Sans GB W6 48px 白字，3px 深色描边 + 柔影；
画布 1920×200，y=880，行基线由底向上 166/100（相对画布），显示 `start-0.06` → `min(actual_end+0.20, 下句 start-0.05)`。
坐标/配色细节见 `design-system.md`，完整脚本见 `scripts/05_graphics_example.py`。

## 8. 画中画视频（alpha MOV）

- `pip_map.mov`：`map.mp4`（15.134s）→ `scale=444:762:lanczos,fps=30,format=rgba` + 圆角遮罩 gray
  → `alphamerge,format=argb`，`-c:v qtrle`；位置 `(1358,188)`，t 2.55–17.684，z=16。
- `pip_temple.mov`：V661 42s 起取约 6.6s 寺庙檐角 → 430×242 圆角，位置 `(1410,760)` 右下，t≈180.8–187.4，z=35；
  与 `temple_card.png`（右下深色卡片+文字）配合。
- qtrle/argb 文件很大但只作为 overlay 输入，成片后可删。

## 9. 最终合成 `work/final_render.py`

- 读 `assets_manifest.json` + `project.json.pip_videos`，合并按 `z` 排序：
  地图/标题/卡 10–32 → 标签 25 → PiP 35 → 片尾 40–45 → 字幕 100；
- 每层独立滤镜：`[i:v]trim=duration=D,setpts=PTS-STARTPTS,fps=30,format=rgba,fade=t=in:st=0:d=fi:alpha=1,fade=t=out:st=D-fo:d=fo:alpha=1,setpts=PTS+t0/TB[ovk]`，
  `overlay=x=X:y=Y:eof_action=pass:enable='between(t,t0,t1)'`；字幕最后叠；
- 输出 `libx264 -crf 20 -preset fast -g 60`，`aac 192k 48k stereo`，`+faststart`，写入 `work/build/filter_final.txt` 以便排查。
- 注意 `-loglevel warning` 下如大量 `swscaler No accelerated colorspace conversion` 可忽略。

## 10. 验收记录（本次通过项）

- `ffprobe`：253.0s，1920×1080，30fps，h264 High yuv420p，aac 48k stereo，nb_frames 7590，AAC 帧数 11861，大小 1,081,436,324 字节。
- 完整解码 `ffmpeg -v error -i 成片 -f null -` 无输出。
- `work/verify/final_sheet_1~5.jpg`（每 10s 一帧，5×5，共 5 张）与 `final_s18.jpg`（拆分处）逐张看图：
  字幕不压脸/不挡主体，PiP 不出框，片尾渐黑+片尾卡完整可读。
- 旁白文本与字幕 48 句逐字对齐；章卡时间与镜头章节边界一致。
- 复查后清理：旧 `test_intro.mp4`、临时 mov 可删；保留 `work/build/schedule_actual.json` 与 `filter_final.txt`。
