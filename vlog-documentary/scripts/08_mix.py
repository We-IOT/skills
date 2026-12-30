#!/usr/bin/env python3
"""08_mix.py — 旁白 + 配乐 侧链混音（配乐在人声出现时自动压低）

用法:
  python3 08_mix.py --narration work/build/narration.wav --music work/build/music.wav \
      --out work/build/mix.wav --total 253

默认链:
  [1:a]volume=0.95[m]; [0:a]asplit=2[n1][n2];
  [m][n1]sidechaincompress=threshold=0.018:ratio=7:attack=25:release=550:makeup=1:level_sc=1[md];
  [n2][md]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.94:attack=4:release=80:level=0[a]
调参: 配乐偏大→volume 降；人声段仍听到配乐→threshold 降低/ratio 提高；泵感明显→release 减小。
"""
import argparse, json, os, re, subprocess


def rms_db(path, a, b, sr):
    import numpy as np
    import soundfile as sf
    x, s = sf.read(path)
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    seg = x[int(a * s):int(b * s)]
    if len(seg) == 0:
        return float("nan")
    return 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--narration", default="work/build/narration.wav")
    ap.add_argument("--music", default="work/build/music.wav")
    ap.add_argument("--out", default="work/build/mix.wav")
    ap.add_argument("--total", type=float, default=253.0)
    ap.add_argument("--music-gain", type=float, default=0.95)
    ap.add_argument("--threshold", type=float, default=0.018)
    ap.add_argument("--ratio", type=float, default=7)
    ap.add_argument("--attack", type=int, default=25)
    ap.add_argument("--release", type=int, default=550)
    ap.add_argument("--limit", type=float, default=0.94)
    ap.add_argument("--schedule", default=None, help="可选: work/build/schedule_actual.json，用于打印人声/间隙 RMS")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    fc = (f"[1:a]volume={args.music_gain}[m];[0:a]asplit=2[n1][n2];"
          f"[m][n1]sidechaincompress=threshold={args.threshold}:ratio={args.ratio}:attack={args.attack}:"
          f"release={args.release}:makeup=1:level_sc=1[md];"
          f"[n2][md]amix=inputs=2:duration=longest:normalize=0,"
          f"alimiter=limit={args.limit}:attack=4:release=80:level=0[a]")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", args.narration, "-i", args.music,
                    "-filter_complex", fc, "-map", "[a]", "-ar", "48000", "-ac", "2",
                    "-t", f"{args.total}", args.out], check=True)

    import numpy as np
    import soundfile as sf
    x, sr = sf.read(args.out)
    dur = len(x) / sr
    print(f"written {args.out}  dur={dur:.3f}s  peak={np.abs(x).max():.3f}  "
          f"rms={20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12):.1f} dBFS")

    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", args.out, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    tail = [ln.strip() for ln in r.stderr.splitlines() if re.search(r"(I:|LRA:|Peak:)", ln)]
    for ln in tail[-3:]:
        print("  " + ln)

    if args.schedule and os.path.exists(args.schedule):
        sched = json.load(open(args.schedule, encoding="utf-8"))["lines"]
        # 人声段取每句前 75% 的中段，间隙取两句之间的中点前后 0.1s
        print("  人声段 / 间隙 RMS(dB):")
        for k in ["1", "10", "25", "40", "48"]:
            if k not in sched:
                continue
            v = sched[k]; a = v["start"]; b = v.get("actual_end", v["end"])
            print(f"    line {k}: {rms_db(args.out, a + 0.2, min(b, a + 0.2 + 1.5), sr):.1f}")
        keys = list(sched.keys())
        for k in keys[:-1]:
            b = sched[k].get("actual_end", sched[k]["end"]); a = sched[k if False else keys[keys.index(k) + 1]]["start"]
            if a - b > 0.8:
                mid = (a + b) / 2
                print(f"    gap after {k}: {rms_db(args.out, mid - 0.1, mid + 0.1, sr):.1f}  ({a - b:.2f}s)")
                break
    print("验收: 人声段约 -21 ~ -19 dB，句间纯配乐约 -22 ~ -18 dB，片头/片尾纯音乐 -24 ~ -20 dB；"
          "整体 -17 ~ -16 LUFS，峰值 ≤ -0.5 dBFS 即可。")


if __name__ == "__main__":
    main()
