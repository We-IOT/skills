#!/usr/bin/env python3
"""07_music.py — 按 music_plan.json 剪辑/叠轨配乐，做淡入淡出、增益自动化与峰值保护

用法:
  python3 07_music.py --plan work/music_plan.json --out work/build/music.wav

music_plan.json:
{
  "total": 253.0,                  # 成片/音轨总长（秒）
  "sr": 48000,
  "peak": 1.1,                     # 允许的最高浮点峰值（>1 交给最终限幅器压；<=1 完全防削波）
  "master_fade_in": 0.6, "master_fade_out": 0.5,
  "tracks": [
    { "path": "work/music/Deliberate Thought.wav",   # 必须已是 sr 取样率；单声道会自动复制成立体声
      "offset": 0.0,              # 该曲在成片时间轴上的开始时间（秒）
      "src_in": 0.0,              # 从曲子第几秒开始截
      "length": 174.5,            # 截取长度（秒）
      "gain_db": -2.0,
      "fade_in": 2.0,             # 相对本曲起点（秒）
      "fade_out": [160.5, 169.8], # 相对本曲起点的淡出区间（秒），后续静音
      "end_silence": true },
    { "path": "work/music/Meditation_full.wav",
      "offset": 162.0, "src_in": 18.0, "length": 91.5, "gain_db": 3.2,
      "fade_in": 7.5, "fade_out": [85.0, 90.7] }
  ],
  "automation": [                  # 全局时间轴上的增益自动化（可选）：[a,b] 内 gain_db，交叉处线性过渡
    {"a": 0.0, "b": 3.6, "gain_db": 5.0},
    {"a": 242.9, "b": 253.0, "gain_db": 4.0}
  ],
  "note": "首尾纯音乐段抬高 4-5dB、旁白段压低；两首曲子用 7-8s 的 fade_in 交叉叠化"
}
"""
import argparse, json, os

import numpy as np
import soundfile as sf


def cosfade(n, up=True):
    t = np.linspace(0, 1, n)
    return (0.5 - 0.5 * np.cos(np.pi * t)) if up else (0.5 + 0.5 * np.cos(np.pi * t))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", default="work/music_plan.json")
    ap.add_argument("--out", default="work/build/music.wav")
    args = ap.parse_args()

    plan = json.load(open(args.plan, encoding="utf-8"))
    SR = int(plan.get("sr", 48000)); total = float(plan["total"]); N = int(round(total * SR))
    out = np.zeros((N, 2), dtype=np.float64)

    for ti, tr in enumerate(plan["tracks"]):
        x, sr = sf.read(tr["path"], always_2d=False)
        if sr != SR:
            raise SystemExit(f"track {ti}: 采样率 {sr} != {SR}，请先 ffmpeg -ar {SR} 转换")
        x = x.astype(np.float64)
        if x.ndim == 1:
            x = np.stack([x, x], axis=1)
        si = float(tr.get("src_in", 0.0)); off = float(tr.get("offset", 0.0))
        length = tr.get("length")
        a = int(round(si * SR)); n = int(round((length if length else (len(x) / SR - si)) * SR))
        seg = x[a:a + n].copy() * (10 ** (float(tr.get("gain_db", 0.0)) / 20))
        fi = float(tr.get("fade_in", 0.0))
        if fi > 0:
            k = min(len(seg), int(round(fi * SR)))
            seg[:k] *= cosfade(k, True)[:, None]
        fo = tr.get("fade_out")
        if fo:
            f0 = int(round(float(fo[0]) * SR)); f1 = int(round(float(fo[1]) * SR))
            f0 = max(0, min(f0, len(seg))); f1 = max(f0, min(f1, len(seg)))
            if f1 > f0:
                seg[f0:f1] *= cosfade(f1 - f0, False)[:, None]
            seg[f1:] = 0.0
        i0 = int(round(off * SR)); i1 = min(N, i0 + len(seg))
        if i1 > i0:
            out[i0:i1] += seg[:i1 - i0]
            print(f"track {ti}: {os.path.basename(tr['path'])}  offset={off:.2f}s  len={(i1 - i0) / SR:.2f}s  gain={tr.get('gain_db', 0)}dB")

    # 全局自动化：区间内施加固定 dB，区间左边界前用 1.2s 线性过渡避免爆音
    for auto in plan.get("automation", []):
        a = int(round(auto["a"] * SR)); b = min(N, int(round(auto["b"] * SR)))
        if b <= a:
            continue
        g = 10 ** (float(auto["gain_db"]) / 20)
        ramp = min(int(1.2 * SR), (b - a) // 3)
        if ramp > 0:
            out[a:a + ramp] *= (1 + (g - 1) * np.linspace(0, 1, ramp))[:, None]
            out[a + ramp:b] *= g
        else:
            out[a:b] *= g

    n1 = int(round(float(plan.get("master_fade_in", 0.6)) * SR))
    if n1 > 0:
        out[:n1] *= cosfade(n1, True)[:, None]
    n2 = int(round(float(plan.get("master_fade_out", 0.5)) * SR))
    if n2 > 0:
        out[-n2:] *= cosfade(n2, False)[:, None]

    peak = float(np.abs(out).max()); rms = 20 * np.log10(np.sqrt(np.mean(out ** 2)) + 1e-12)
    print(f"music peak={peak:.3f} rms={rms:.1f} dBFS  dur={len(out) / SR:.3f}s")
    cap = float(plan.get("peak", 1.1))
    if peak > cap:
        out *= cap / peak
        print(f"  normalized peak {peak:.3f} -> {cap:.3f}")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    sf.write(args.out, out.astype(np.float32), SR, subtype="FLOAT")
    print(f"written {args.out}")


if __name__ == "__main__":
    main()
