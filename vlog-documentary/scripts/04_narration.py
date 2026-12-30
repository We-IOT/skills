#!/usr/bin/env python3
"""04_narration.py — 逐句旁白落位 + 美化 + 响度归一

用法:
  python3 04_narration.py --total 253 --schedule work/schedule.json \
      --tts work/tts/lines_final --out work/build

步骤:
  1) 读 schedule.json（03_schedule.py 输出）与 01.mp3…；用 pydub 裁掉首尾静音，8ms 淡入淡出；
  2) 按 start 精确写入 48k 单声道 float buffer（总长 = --total），写 narration_raw.wav；
     同时把每句真实结束时间写为 actual_end，存 <out>/schedule_actual.json（字幕/验收以它为准）；
  3) ffmpeg 旁白链: highpass 70 → 180Hz +1.2dB → 3.6kHz +1.5dB → 8.5kHz +1.5dB →
     acompressor(0.12/2.2/8ms/160ms) → loudnorm I=-17 TP=-2 LRA=7 → 48k 立体声 narration.wav。
"""
import argparse, json, os, subprocess, sys

import numpy as np
import soundfile as sf
from pydub import AudioSegment
from pydub.silence import detect_leading_silence

CHAIN = ("highpass=f=70,"
         "equalizer=f=180:t=q:w=1.0:g=1.2,"
         "equalizer=f=3600:t=q:w=1.2:g=1.5,"
         "treble=g=1.5:f=8500,"
         "acompressor=threshold=0.12:ratio=2.2:attack=8:release=160:makeup=1.6,"
         "loudnorm=I=-17:TP=-2:LRA=7,aresample=48000")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--total", type=float, default=253.0, help="音轨总长（= 成片时长）")
    ap.add_argument("--schedule", default="work/schedule.json")
    ap.add_argument("--tts", default="work/tts/lines_final")
    ap.add_argument("--out", default="work/build")
    ap.add_argument("--sr", type=int, default=48000)
    ap.add_argument("--no-fx", action="store_true", help="跳过 EQ/压缩，直接输出原始旁白")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    SR = args.sr
    total = args.total
    N = int(total * SR)
    sched = json.load(open(args.schedule, encoding="utf-8"))
    buf = np.zeros(N, dtype=np.float32)
    overflow = []
    for i_s, v in sched["lines"].items():
        i = int(i_s)
        a = AudioSegment.from_file(f"{args.tts}/{i:02d}.mp3").set_frame_rate(SR).set_channels(1)
        lead = detect_leading_silence(a, silence_threshold=-40.0)
        rev = detect_leading_silence(a.reverse(), silence_threshold=-40.0)
        if len(a) - lead - rev <= 0:
            lead, rev = 0, 0
        seg = a[lead:len(a) - rev].fade_in(8).fade_out(8)
        arr = np.array(seg.get_array_of_samples()).astype(np.float32) / 32768.0
        st = int(round(v["start"] * SR))
        en = st + len(arr)
        if en > N:
            overflow.append((i, st / SR + len(arr) / SR))
            arr = arr[:max(0, N - st)]
            if st >= N:
                continue
        buf[st:st + len(arr)] += arr
        v["actual_end"] = round(st / SR + len(arr) / SR, 3)
        v["actual_lead_trim"] = round(lead / 1000, 3)
        v["actual_tail_trim"] = round(rev / 1000, 3)
    raw = os.path.join(args.out, "narration_raw.wav")
    sf.write(raw, buf, SR, subtype="FLOAT")
    json.dump(sched, open(os.path.join(args.out, "schedule_actual.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"written {raw}  ({len(buf) / SR:.3f}s)")
    if overflow:
        print(f"警告: 以下句子超出总长 {total}s 被截断：{overflow}", file=sys.stderr)

    final = os.path.join(args.out, "narration.wav")
    if args.no_fx:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", raw,
                        "-ar", "48000", "-ac", "2", final], check=True)
    else:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", raw,
                        "-af", CHAIN, "-ac", "2", final], check=True)
    dur = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", final]).decode().strip()
    print(f"written {final}  ({float(dur):.3f}s)")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", final, "-af", "volumedetect", "-f", "null", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for ln in r.stderr.splitlines():
        if "mean_volume" in ln or "max_volume" in ln:
            print(" ", ln.split("] ")[-1])
    actual_last = max(v.get("actual_end", v["end"]) for v in sched["lines"].values())
    print(f"旁白实际最后结束: {actual_last:.3f}s / 总长 {total}s")


if __name__ == "__main__":
    main()
