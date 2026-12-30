#!/usr/bin/env python3
"""10_verify.py — 成片验收：技术探测 + 响度 + 联系表抽帧

用法:
  python3 10_verify.py --input 成片.mp4 --probe
  python3 10_verify.py --input 成片.mp4 --every 10 --out work/verify          # 每 10s 一帧，5x5 联系表
  python3 10_verify.py --input 成片.mp4 --times 2.6 12.5 37 101 243 250 --out work/verify
  python3 10_verify.py --input work/build/base.mp4 --midlines work/build/schedule_actual.json --out work/verify
    （按每句旁白中点抽帧，检查“图文对应”；输出 base_sheet_1.jpg …，每张 25 格）

可组合：--probe 与抽帧可同时给。联系表默认 480x270/格，5 列，时间戳烧在左上角。
"""
import argparse, json, math, os, re, subprocess, tempfile

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def sh(cmd, **kw):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kw)


def run_probe(path):
    print("=== ffprobe ===")
    r = sh(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path])
    j = json.loads(r.stdout)
    f = j["format"]
    print(f"file: {path}\nduration: {float(f['duration']):.3f}s  size: {int(f['size']) / 1e6:.1f} MB  bitrate: {int(f['bit_rate']) / 1e6:.2f} Mbps")
    for s in j["streams"]:
        if s["codec_type"] == "video":
            print(f"video: {s['codec_name']} {s.get('profile','')} {s['width']}x{s['height']} {s['r_frame_rate']} "
                  f"pix_fmt={s.get('pix_fmt')} nb_frames={s.get('nb_frames')}")
        elif s["codec_type"] == "audio":
            print(f"audio: {s['codec_name']} {s.get('profile','')} {s.get('sample_rate')}Hz ch={s.get('channels')} "
                  f"bitrate={int(s.get('bit_rate', 0)) // 1000}kbps")
    print("=== full decode (errors only) ===")
    r = sh(["ffmpeg", "-hide_banner", "-v", "error", "-i", path, "-f", "null", "-"])
    errs = [l for l in r.stderr.splitlines() if l.strip()]
    print("decode: OK" if not errs and r.returncode == 0 else f"decode errors ({len(errs)}): " + " | ".join(errs[:5]))
    print("=== loudness (ebur128) ===")
    r = sh(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = [ln.strip() for ln in r.stderr.splitlines() if re.search(r"^\s*(I:|LRA:|Peak:)", ln)]
    for ln in tail[-3:]:
        print(" ", ln)
    r = sh(["ffmpeg", "-hide_banner", "-i", path, "-af", "volumedetect", "-vn", "-f", "null", "-"])
    for ln in r.stderr.splitlines():
        if "mean_volume" in ln or "max_volume" in ln:
            print(" ", ln.split("] ")[-1])
    # 黑帧粗查：全片平均亮度低于阈值的前 3 个时间段
    print("=== blackdetect (d=0.4, pic_th=0.98) ===")
    r = sh(["ffmpeg", "-hide_banner", "-i", path, "-vf", "blackdetect=d=0.4:pic_th=0.98", "-an", "-f", "null", "-"])
    hits = [l for l in r.stderr.splitlines() if "black_start" in l]
    print("  none" if not hits else "\n".join("  " + re.sub(r"^.*black_start", "black_start", h) for h in hits[:8]))


def _get_font(size):
    for c in FONT_CANDIDATES:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()


def sample_sheet(src, times, out_prefix, cols=5, rows=5, w=480, h=270, quality=86, label_fmt="{:.1f}"):
    os.makedirs(os.path.dirname(os.path.abspath(out_prefix)) or ".", exist_ok=True)
    font = _get_font(20)
    paths = []
    with tempfile.TemporaryDirectory() as td:
        for k, t in enumerate(times):
            p = os.path.join(td, f"f{k:03d}.jpg")
            r = sh(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", src,
                    "-frames:v", "1", "-vf", f"scale={w}:{h}", "-q:v", "3", p])
            if r.returncode != 0 or not os.path.exists(p):
                print(f"  warn: no frame at {t:.2f}s")
                continue
            paths.append((t, p))
        chunk = cols * rows
        for part in range(0, len(paths), chunk):
            fs = paths[part:part + chunk]
            sheet = Image.new("RGB", (cols * w, rows * h), (10, 10, 10))
            d = ImageDraw.Draw(sheet)
            for k, (t, p) in enumerate(fs):
                im = Image.open(p).convert("RGB")
                x = (k % cols) * w; y = (k // cols) * h
                sheet.paste(im, (x, y))
                label = label_fmt.format(t) + "s"
                d.text((x + 8, y + 6), label, font=font, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
            out = f"{out_prefix}_{part // chunk + 1}.jpg"
            sheet.save(out, quality=quality)
            print(f"wrote {out}  ({len(fs)} frames)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--every", type=float, default=None)
    ap.add_argument("--times", nargs="+", type=float, default=None)
    ap.add_argument("--start", type=float, default=None); ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--midlines", default=None, help="schedule_actual.json：按每句旁白中点抽帧")
    ap.add_argument("--out", default="work/verify")
    ap.add_argument("--cols", type=int, default=5); ap.add_argument("--rows", type=int, default=5)
    ap.add_argument("--width", type=int, default=480); ap.add_argument("--height", type=int, default=270)
    args = ap.parse_args()

    if args.probe or not (args.every or args.times or args.midlines):
        run_probe(args.input)

    if args.midlines:
        sched = json.load(open(args.midlines, encoding="utf-8"))["lines"]
        times = []
        for k in sorted(sched, key=lambda x: int(x)):
            v = sched[k]
            times.append(round((v["start"] + v.get("actual_end", v["end"])) / 2, 2))
        sample_sheet(args.input, times, os.path.join(args.out, "base_sheet"), cols=args.cols, rows=args.rows,
                     w=args.width, h=args.height)
    elif args.times:
        times = [t for t in args.times if (args.start is None or t >= args.start) and (args.end is None or t <= args.end)]
        sample_sheet(args.input, times, os.path.join(args.out, "final_sheet"), cols=args.cols, rows=args.rows,
                     w=args.width, h=args.height)
    elif args.every:
        dur = float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", args.input]).stdout.strip())
        a = args.start if args.start is not None else 0.0
        b = min(args.end, dur) if args.end is not None else dur - 0.05
        n = int(math.floor((b - a) / args.every)) + 1
        times = [round(a + i * args.every, 2) for i in range(n)]
        sample_sheet(args.input, times, os.path.join(args.out, "final_sheet"), cols=args.cols, rows=args.rows,
                     w=args.width, h=args.height)


if __name__ == "__main__":
    main()
