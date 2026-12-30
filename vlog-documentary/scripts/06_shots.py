#!/usr/bin/env python3
"""06_shots.py — 镜头表 → 统一规范化调色片段 → 底片 base.mp4

用法:
  python3 06_shots.py --shots work/build/shots.json --project project.json --work work/build
  python3 06_shots.py --only 18,59 --shots work/build/shots.json --project project.json --work work/build

shots.json: [{n, t0, t1, src, src_in, fadein?, fadeout?, eq?, grade?}, ...]
  - t0/t1: 成片时间（秒），必须按数组顺序首尾相接；每镜帧数 = round(t1*fps) - round(t0*fps)，总帧数守恒
  - src: project.json.sources 的键；src_in: 源视频入点秒
  - fadein/fadeout: 秒；eq: 覆盖该镜 eq；grade: true 强制使用默认调色（其余同）
project.json(关键字段):
  {"fps":30, "size":[1920,1080], "crop":"crop=2454:1380:53:0",
   "sources":{"650":"a.mp4", ...}, "crf_clip":15, "preset_clip":"veryfast",
   "grade":{"eq":"eq=contrast=1.035:saturation=1.015:brightness=0.003:gamma=0.985",
            "colorbalance":"colorbalance=rs=-0.012:gs=0.0:bs=0.022:rm=0.022:gm=0.006:bm=-0.016",
            "vignette":"vignette=PI/6.0", "unsharp":"unsharp=5:5:0.22:5:5:0.0"}}
  crop 可为空字符串（不裁切，直接缩放）；vignette/unsharp/colorbalance 可省略或置空。
"""
import argparse, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed


def ffprobe_dur(path):
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).decode().strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shots", default="work/build/shots.json")
    ap.add_argument("--project", default="project.json")
    ap.add_argument("--work", default="work/build")
    ap.add_argument("--only", default=None, help="只渲染这些镜头号，逗号分隔；不重建 base.mp4")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--rebuild-base", action="store_true", help="--only 时也重建 list.txt 并 concat base.mp4")
    args = ap.parse_args()

    proj = json.load(open(args.project, encoding="utf-8")) if os.path.exists(args.project) else {}
    fps = int(proj.get("fps", 30))
    W, H = proj.get("size", [1920, 1080])
    crop = proj.get("crop", "")
    srcs = proj["sources"]
    grade = proj.get("grade", {})
    crf = proj.get("crf_clip", 15)
    preset = proj.get("preset_clip", "veryfast")
    outdir = os.path.join(args.work, "shots")
    os.makedirs(outdir, exist_ok=True)

    shots = json.load(open(args.shots, encoding="utf-8"))
    durs = {k: ffprobe_dur(v) for k, v in srcs.items()}
    sel = None
    if args.only:
        sel = {int(x) for x in args.only.split(",") if x.strip()}

    def render(s):
        n = int(s["n"]); t0 = float(s["t0"]); t1 = float(s["t1"]); src = str(s["src"]); si = float(s["src_in"])
        f0 = round(t0 * fps); f1 = round(t1 * fps); N = f1 - f0; dur = N / fps
        if N <= 0:
            raise ValueError(f"shot {n}: 非正帧数 (t0={t0}, t1={t1})")
        src_out = si + dur
        if src_out > durs[src] + 0.05:
            raise ValueError(f"shot {n}: 源素材不够长 {src} 需要到 {src_out:.2f}s，实际 {durs[src]:.2f}s")
        eq = s.get("eq") or grade.get("eq", "")
        parts = [p for p in [crop, f"scale={W}:{H}:flags=lanczos", f"fps={fps}", eq,
                             grade.get("colorbalance", ""), grade.get("vignette", ""),
                             grade.get("unsharp", "")] if p]
        vf = ",".join(parts)
        fi = float(s.get("fadein", 0) or 0); fo = float(s.get("fadeout", 0) or 0)
        if fi > 0:
            vf += f",fade=t=in:st=0:d={min(fi, dur * 0.45):.3f}"
        if fo > 0:
            vf += f",fade=t=out:st={max(0.0, dur - fo):.4f}:d={min(fo, dur * 0.45):.3f}"
        vf += ",format=yuv420p"
        out = os.path.join(outdir, f"s{n:02d}.mp4")
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
               "-ss", f"{si:.3f}", "-i", srcs[src], "-t", f"{dur + 0.12:.4f}", "-vf", vf,
               "-frames:v", str(N), "-an", "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
               "-pix_fmt", "yuv420p", "-r", str(fps), "-g", str(fps), "-keyint_min", str(fps),
               "-sc_threshold", "0", "-video_track_timescale", str(fps * 512), out]
        subprocess.run(cmd, check=True)
        return n, N, dur

    todo = [s for s in shots if sel is None or int(s["n"]) in sel]
    t_start = time.time()
    info = {}
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(render, s): s for s in todo}
        for f in as_completed(futs):
            n, N, dur = f.result(); info[n] = {"frames": N, "dur": round(dur, 4)}
            print(f"done s{n:02d}  frames={N} dur={dur:.3f}s  elapsed={time.time() - t_start:.0f}s", flush=True)

    if sel is None or args.rebuild_base:
        list_path = os.path.join(outdir, "list.txt")
        with open(list_path, "w", encoding="utf-8") as f:
            for s in shots:
                f.write(f"file 's{int(s['n']):02d}.mp4'\n")
        base = os.path.join(args.work, "base.mp4")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                        "-i", list_path, "-c", "copy", base], check=True)
        frames = sum(round(float(s["t1"]) * fps) - round(float(s["t0"]) * fps) for s in shots)
        dur = ffprobe_dur(base)
        print(f"concat done: {base}  shots={len(shots)} expected_frames={frames} duration={dur:.3f}s")


if __name__ == "__main__":
    main()
