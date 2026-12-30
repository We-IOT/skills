#!/usr/bin/env python3
"""01_probe.py — 素材探测 + 带时间戳联系表

用法:
  python3 01_probe.py info  file1.mp4 file2.mp4 ...
  python3 01_probe.py sheet SRC OUT.jpg --every 10 --cols 5
  python3 01_probe.py sheet SRC OUT.jpg --times 198 200 202 204 --cols 4

依赖: ffmpeg / ffprobe / Pillow
"""
import argparse, json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw

FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)


def probe(path):
    out = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path]).stdout
    j = json.loads(out)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    fmt = j["format"]
    return {
        "file": os.path.basename(path),
        "duration": float(fmt.get("duration", 0)),
        "size_mb": round(int(fmt.get("size", 0)) / 1e6, 1),
        "width": v.get("width") if v else None,
        "height": v.get("height") if v else None,
        "fps": v.get("r_frame_rate") if v else None,
        "vcodec": v.get("codec_name") if v else None,
        "pix_fmt": v.get("pix_fmt") if v else None,
        "acodec": a.get("codec_name") if a else None,
        "channels": a.get("channels") if a else None,
    }


def cmd_info(args):
    rows = [probe(p) for p in args.files]
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    return rows


def sheet(src, out, times, cols=4, w=384, h=216, quality=86, font=None):
    """从 src 的 times 秒处抽帧并拼成联系表，每格左上角烧录时间。"""
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    fd, fontfile = tempfile.mkstemp(suffix=".ttf") if False else (None, None)
    ff_font = None
    for c in FONT_CANDIDATES:
        if os.path.exists(c):
            ff_font = c
            break
    ims = []
    with tempfile.TemporaryDirectory() as td:
        for k, t in enumerate(times):
            p = os.path.join(td, f"f{k}.jpg")
            vf = f"scale={w}:{h}"
            if ff_font:
                vf += f",drawtext=fontfile='{ff_font}':text='{t:.1f}':x=6:y=6:fontsize={max(14, w // 21)}:fontcolor=white:borderw=2"
            subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", src,
                 "-frames:v", "1", "-vf", vf, "-q:v", "3", p], check=True)
            ims.append(Image.open(p).convert("RGB"))
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new("RGB", (cols * w, rows * h), (16, 16, 16))
    d = ImageDraw.Draw(sh)
    for k, im in enumerate(ims):
        sh.paste(im, ((k % cols) * w, (k // cols) * h))
    sh.save(out, quality=quality)
    print(f"wrote {out}  ({len(ims)} frames, {cols}x{rows})")


def cmd_sheet(args):
    times = []
    if args.times:
        times = [float(x) for x in args.times]
    elif args.every:
        # 先探测时长，均匀取点（从 0 开始，到 duration 之前）
        import math
        dur = probe(args.src)["duration"]
        n = int(math.floor((dur - 0.05) / args.every)) + 1
        times = [round(i * args.every, 2) for i in range(n)]
    else:
        sys.exit("需要 --times 或 --every")
    if args.start is not None or args.end is not None:
        a = args.start if args.start is not None else 0
        b = args.end if args.end is not None else 1e9
        times = [t for t in times if a <= t <= b]
        if args.every and not args.times:
            times = [round(a + i * args.every, 2) for i in range(int((b - a) / args.every) + 1)]
    sheet(args.src, args.out, times, cols=args.cols, w=args.width, h=args.height, quality=args.quality)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("info"); p.add_argument("files", nargs="+"); p.set_defaults(fn=cmd_info)
    p = sub.add_parser("sheet")
    p.add_argument("src"); p.add_argument("out")
    p.add_argument("--times", nargs="+", type=float)
    p.add_argument("--every", type=float)
    p.add_argument("--start", type=float); p.add_argument("--end", type=float)
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--width", type=int, default=384); p.add_argument("--height", type=int, default=216)
    p.add_argument("--quality", type=int, default=86)
    p.set_defaults(fn=cmd_sheet)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
