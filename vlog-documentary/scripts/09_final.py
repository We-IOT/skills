#!/usr/bin/env python3
"""09_final.py — 最终合成：底片 + 图形 PNG + 画中画视频 + 字幕 + 混音 → 成片

用法:
  python3 09_final.py --project project.json --work work/build          # 全量
  python3 09_final.py --test 20.6 --project project.json --work work/build   # 20.6s 小样
  python3 09_final.py --out work/build/preview.mp4 --start 30 --end 60  # 只渲染指定区间（可选）

输入:
  <work>/base.mp4                     底片（06_shots.py）
  <work>/assets_manifest.json         {"static":[...], "subs":[...]}，每项 {name,x,y,t0,t1,fi,fo,z}
  <work>/assets/<name>               PNG 叠层（相对于画布左上角 x,y 摆放）
  project.json:
    "final": "成片文件名.mp4", "total": 253.0, "crf_final": 20, "preset_final": "fast",
    "audio": "work/build/mix.wav",
    "pip_videos": [{"name":"pip_map","path":"work/build/pip_map.mov","x":1358,"y":188,
                    "t0":2.55,"t1":17.684,"fi":0.55,"fo":0.55,"z":16}, ...]
输出:
  全量 -> 项目根目录/成片文件名（+faststart）；--test/--out -> 指定路径
"""
import argparse, json, os, subprocess, sys


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default="project.json")
    ap.add_argument("--work", default="work/build")
    ap.add_argument("--test", type=float, default=None, help="只渲染前 N 秒小样（快速检查叠层）")
    ap.add_argument("--start", type=float, default=None, help="可选：区间渲染起点（配合 --end/--out）")
    ap.add_argument("--end", type=float, default=None, help="可选：区间渲染终点（配合 --start/--out）")
    ap.add_argument("--out", default=None, help="覆盖输出文件")
    ap.add_argument("--crf", type=int, default=None)
    args = ap.parse_args()

    proj = json.load(open(args.project, encoding="utf-8")) if os.path.exists(args.project) else {}
    B = args.work; A = os.path.join(B, "assets")
    fps = int(proj.get("fps", 30))
    total = float(proj.get("total", 253.0))
    man = json.load(open(os.path.join(B, "assets_manifest.json"), encoding="utf-8"))
    ov = []
    for x in man.get("static", []) + man.get("subs", []):
        y = dict(x); y["path"] = os.path.join(A, x["name"]); y["kind"] = "png"; ov.append(y)
    for pv in proj.get("pip_videos", []):
        y = dict(pv); y["kind"] = "mov"; ov.append(y)
    ov.sort(key=lambda o: (o.get("z", 10), o.get("t0", 0)))

    if args.test is not None:
        mode = "test"; out = args.out or os.path.join(B, "test_intro.mp4"); T0 = 0.0; TEND = args.test
        items = [o for o in ov if o["t0"] < TEND and o["t1"] > T0]
        # 小样跳过太靠后的图层可能导致 overlay 输入仍全加载也无妨；直接保留全部但只截前 TEND 秒
        items = ov
        crf = args.crf or 20; preset = "veryfast"
    elif args.out and args.start is not None:
        mode = "range"; out = args.out; T0 = args.start; TEND = args.end if args.end is not None else total
        items = [o for o in ov if o["t1"] > T0 and o["t0"] < TEND]
        crf = args.crf if args.crf is not None else int(proj.get("crf_final", 20)); preset = proj.get("preset_final", "fast")
    else:
        mode = "full"; out = args.out or proj.get("final", "vlog_final.mp4"); T0 = 0.0; TEND = total
        items = ov
        crf = args.crf if args.crf is not None else int(proj.get("crf_final", 20)); preset = proj.get("preset_final", "fast")

    audio = proj.get("audio", os.path.join(B, "mix.wav"))
    base = os.path.join(B, "base.mp4")
    clip_dur = TEND - T0

    # 统一时间基准：把图层时间平移 -T0，底片裁出 [T0, TEND]
    args_ff = ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-y",
               "-ss", f"{T0:.3f}", "-t", f"{clip_dur:.3f}", "-i", base]
    idx = 1
    for o in items:
        D = min(o["t1"], TEND) - max(o["t0"], T0)
        o["_D"] = D; o["_t0"] = max(o["t0"], T0) - T0; o["_t1"] = min(o["t1"], TEND) - T0
        if o["kind"] == "mov":
            args_ff += ["-i", o["path"]]
        else:
            args_ff += ["-loop", "1", "-framerate", str(fps), "-t", f"{D + 0.05:.3f}", "-i", o["path"]]
        o["_idx"] = idx; idx += 1
    args_ff += ["-ss", f"{T0:.3f}", "-t", f"{clip_dur:.3f}", "-i", audio]
    aidx = idx

    fc = [f"[0:v]trim=duration={clip_dur:.4f},setpts=PTS-STARTPTS,fps={fps},format=rgba[v0]"]
    cur = "v0"
    for k, o in enumerate(items, 1):
        D = max(o["_D"], 0.01)
        fi = min(float(o.get("fi", 0.5)), D * 0.4); fo = min(float(o.get("fo", 0.5)), D * 0.4)
        t0 = o["_t0"]; t1 = o["_t1"]
        # 源为 PNG 时，循环输入比 trims 长 0.05s，直接 trim 到 D 即可
        f = (f"[{o['_idx']}:v]trim=duration={D:.4f},setpts=PTS-STARTPTS,fps={fps},format=rgba,"
             f"fade=t=in:st=0:d={fi:.3f}:alpha=1,fade=t=out:st={max(0.0, D - fo):.3f}:d={fo:.3f}:alpha=1,"
             f"setpts=PTS+{t0:.4f}/TB[ov{k}]")
        fc.append(f)
        fc.append(f"[{cur}][ov{k}]overlay=x={o['x']}:y={o['y']}:eof_action=pass:"
                  f"enable='between(t,{t0:.4f},{t1:.4f})'[v{k}]")
        cur = f"v{k}"
    fc.append(f"[{cur}]format=yuv420p[vout]")
    fc.append(f"[{aidx}:a]atrim=duration={clip_dur:.3f},asetpts=PTS-STARTPTS[aout]")
    fpath = os.path.join(B, "filter_final.txt" if mode == "full" else "filter_preview.txt")
    open(fpath, "w", encoding="utf-8").write(";\n".join(fc))

    args_ff += ["-filter_complex_script", fpath, "-map", "[vout]", "-map", "[aout]",
                "-t", f"{clip_dur:.3f}", "-r", str(fps),
                "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", "-g", str(fps * 2),
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart", out]
    print(f"mode={mode} overlays={len(items)} duration={clip_dur:.3f}s crf={crf} preset={preset} -> {out}")
    subprocess.run(args_ff, check=True)
    # 结果摘要
    try:
        o = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration,size",
                                     "-of", "csv=p=0", out]).decode().strip()
        print("output:", o)
    except Exception:
        pass


if __name__ == "__main__":
    main()
