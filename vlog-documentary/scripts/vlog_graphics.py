#!/usr/bin/env python3
"""vlog_graphics.py — VLOG 图形包装 PIL 工具库（字体/文字/卡片/标签/字幕/画中画遮罩/清单）

直接 import 使用（示例见 05_graphics_example.py）:
    from vlog_graphics import *
    g = Graphics('work/build/assets')
    im = text_layer((800, 200))
    add_text(im, (0, 20), '冬日山脊线', g.song(120, 'black'), g.CREAM, tracking=10, shadow=(0, 5, 14, 160))
    g.save(im, 'title.png'); g.reg('title.png', 108, 250, 1.35, 9.25, 0.9, 0.8)
    g.flush_manifest('work/build/assets_manifest.json')   # 写 static 清单

字幕清单单独写（或合并到同一 manifest JSON）:
    sub_manifest = build_subtitles(g, subs, sched_actual, sub_y=880, ...)
    g.manifest_sub = sub_manifest
    g.flush_manifest(...)   # -> {"static": [...], "subs": [...]}

字体（macOS 自带；其它系统把路径换成 Noto Serif/Sans CJK 后传给 Graphics(fonts=...)）:
  Songti SC  : /System/Library/Fonts/Supplemental/Songti.ttc   (Black/Bold/Regular/Light; 标题用)
  Hiragino   : /System/Library/Fonts/Hiragino Sans GB.ttc       (W3/W6; 正文、字幕用)
  Avenir Next: /System/Library/Fonts/Avenir Next.ttc            (英文眉题/小字/单位)
  DIN Alt    : /System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf (大数字)
字符缺字自检: 这些字体不含 ◈ ✕ ↕ ≈(DIN/Avenir) 等，用 ● × → ← ↑ ｜ · 或中文代替最稳。
"""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
import os
import json

DEFAULT_FONTS = {
    "song": "/System/Library/Fonts/Supplemental/Songti.ttc",
    "sans": "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "avenir": "/System/Library/Fonts/Avenir Next.ttc",
    "din": "/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf",
}

CREAM = (250, 245, 234, 255)
GOLD = (230, 194, 132, 255)
WARM = (214, 207, 194, 255)
MUTED = (170, 166, 158, 255)
DARK = (10, 15, 18, 178)
WHITE = (255, 255, 255, 255)
RED = (186, 64, 46, 255)

_font_cache = {}
_text_cache = {}


def _load_font(path, size, index=0):
    key = (path, size, index)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size, index=index)
    return _font_cache[key]


class Graphics:
    def __init__(self, outdir="work/build/assets", fonts=None, size=(1920, 1080)):
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        f = dict(DEFAULT_FONTS)
        if fonts:
            f.update(fonts)
        self.fonts = f
        self.size = size
        self.W, self.H = size
        self.manifest = []        # static PNG 叠层
        self.manifest_sub = []    # 字幕 PNG 叠层
        self.CREAM, self.GOLD, self.WARM, self.MUTED = CREAM, GOLD, WARM, MUTED
        self.DARK, self.WHITE, self.RED = DARK, WHITE, RED

    # ---------- 字体 ----------
    def F(self, which, size, index=0):
        return _load_font(self.fonts[which], size, index)

    def sans(self, size, w6=False):
        return self.F("sans", size, 2 if w6 else 0)

    def song(self, size, weight="black"):
        return self.F("song", size, {"black": 0, "bold": 1, "reg": 6, "light": 3}[weight])

    def din(self, size):
        return self.F("din", size)

    def avenir(self, size, weight="demi"):
        return self.F("avenir", size, {"demi": 2, "med": 5, "reg": 7, "bold": 0, "heavy": 8}[weight])

    # ---------- 图层/文字 ----------
    def text_layer(self, size):
        return Image.new("RGBA", size, (0, 0, 0, 0))

    def add_text(self, img, xy, text, font, fill=CREAM, anchor="la", stroke=0, stroke_fill=(0, 0, 0, 200),
                 shadow=None, tracking=0):
        """在 RGBA 图上写一行字。shadow=(dx,dy,blur,alpha) 做柔和投影；tracking 为字间距（px），用于大字标题。"""
        overlay = self.text_layer(img.size)
        if shadow:
            sh = self.text_layer(img.size); d = ImageDraw.Draw(sh)
            dx, dy, blur, alpha = shadow
            if tracking:
                self.draw_tracked(d, (xy[0] + dx, xy[1] + dy), text, font, (0, 0, 0, alpha), tracking,
                                  anchor=anchor[0], stroke=stroke, stroke_fill=(0, 0, 0, alpha))
            else:
                d.text((xy[0] + dx, xy[1] + dy), text, font=font, fill=(0, 0, 0, alpha), anchor=anchor,
                       stroke_width=stroke, stroke_fill=(0, 0, 0, alpha))
            sh = sh.filter(ImageFilter.GaussianBlur(blur))
            overlay = Image.alpha_composite(overlay, sh)
        d = ImageDraw.Draw(overlay)
        if tracking:
            self.draw_tracked(d, xy, text, font, fill, tracking, anchor=anchor[0], stroke=stroke, stroke_fill=stroke_fill)
        else:
            d.text(xy, text, font=font, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)
        img.alpha_composite(overlay)

    @staticmethod
    def tracked_width(text, font, tracking):
        return sum(font.getlength(ch) for ch in text) + tracking * max(0, len(text) - 1)

    def draw_tracked(self, d, xy, text, font, fill, tracking=0, anchor="l", stroke=0, stroke_fill=None):
        total = self.tracked_width(text, font, tracking)
        x = xy[0] - (total / 2 if anchor == "m" else total if anchor == "r" else 0)
        for ch in text:
            d.text((x, xy[1]), ch, font=font, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
            x += font.getlength(ch) + tracking

    def shadow_card(self, size, box, radius, fill=DARK, outline=(255, 255, 255, 42), accent=None,
                    blur=18, shadow_alpha=120, shadow_offset=(4, 10)):
        """带柔和投影的圆角面板。box=(x0,y0,x1,y1)；accent=(x,y,w,h,color) 画左侧金色竖条。"""
        base = self.text_layer(size)
        sh = self.text_layer(size); d = ImageDraw.Draw(sh)
        x0, y0, x1, y1 = box
        ox, oy = shadow_offset
        d.rounded_rectangle((x0 + ox, y0 + oy, x1 + ox, y1 + oy), radius=radius, fill=(0, 0, 0, shadow_alpha))
        sh = sh.filter(ImageFilter.GaussianBlur(blur))
        base = Image.alpha_composite(base, sh)
        layer = self.text_layer(size); d = ImageDraw.Draw(layer)
        d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=2)
        if accent:
            ax, ay, aw, ah, acol = accent
            d.rounded_rectangle((ax, ay, ax + aw, ay + ah), radius=aw // 2, fill=acol)
        return Image.alpha_composite(base, layer)

    # ---------- 常用组件 ----------
    def tag(self, name, icon, big, small, x, y, t0, t1, fi=0.45, fo=0.45, z=25, big_song=True):
        """左下角地点/数据标签：浅色小图标 + 大字 + 小注。x,y 为最终左上角。"""
        fi_font = self.sans(32, w6=True)
        is_cjk = any("\u4e00" <= c <= "\u9fff" for c in big)
        fb = self.song(36, "bold") if (big_song and is_cjk) else self.sans(34, w6=True)
        fs = self.sans(23, w6=False)
        wi, wb, ws = fi_font.getlength(icon), fb.getlength(big), fs.getlength(small)
        Wt = int(max(480, 40 + wi + 22 + wb + 20 + 2 + 20 + ws + 34)); Ht = 84
        im = self.text_layer((Wt, Ht))
        sh = self.text_layer((Wt, Ht)); d = ImageDraw.Draw(sh)
        d.rounded_rectangle((6, 14, Wt - 8, Ht - 8), radius=12, fill=(0, 0, 0, 110))
        sh = sh.filter(ImageFilter.GaussianBlur(10)); im = Image.alpha_composite(im, sh)
        layer = self.text_layer((Wt, Ht)); d = ImageDraw.Draw(layer)
        d.rounded_rectangle((2, 8, Wt - 6, Ht - 10), radius=12, fill=(9, 14, 17, 180),
                            outline=(255, 255, 255, 42), width=1)
        d.rectangle((2, 20, 6, Ht - 22), fill=self.GOLD)
        im = Image.alpha_composite(im, layer)
        x0 = 24
        self.add_text(im, (x0, 25), icon, fi_font, self.GOLD, shadow=(0, 2, 4, 160)); x0 += wi + 24
        ImageDraw.Draw(im).line((x0, 26, x0, 62), fill=(255, 255, 255, 65), width=1); x0 += 22
        self.add_text(im, (x0, 20), big, fb, self.CREAM, shadow=(0, 2, 4, 160)); x0 += wb + 20
        self.add_text(im, (x0, 30), small, fs, self.WARM, shadow=(0, 2, 4, 160))
        self.save(im, name); self.reg(name, x, y, t0, t1, fi, fo, z)

    def chapter_card(self, name, num, total, title, sub, x, y, t0, t1, fi=0.5, fo=0.5, z=20):
        """左上角章节卡：金色竖条 + 01 / 05 + 宋体大标题 + 副题（不加底，靠投影保证可读）。"""
        im = self.text_layer((680, 230)); d = ImageDraw.Draw(im)
        d.rectangle((22, 62, 26, 208), fill=self.GOLD)
        self.add_text(im, (48, 48), num, self.din(30), self.GOLD, tracking=1, shadow=(0, 2, 5, 160))
        self.add_text(im, (98, 52), f"/ {total}", self.avenir(20, "demi"), (220, 210, 194, 210), tracking=2, shadow=(0, 2, 5, 160))
        self.add_text(im, (46, 84), title, self.song(62, "black"), self.CREAM, tracking=4, shadow=(0, 3, 9, 180))
        self.add_text(im, (48, 168), sub, self.sans(25, w6=False), (232, 225, 212, 245), shadow=(0, 2, 5, 170))
        self.save(im, name); self.reg(name, x, y, t0, t1, fi, fo, z)

    def rounded_mask(self, name, w, h, radius):
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
        m.save(os.path.join(self.outdir, name)); return name

    # ---------- 存取与清单 ----------
    def save(self, img, name):
        img.save(os.path.join(self.outdir, name)); return name

    def reg(self, name, x, y, t0, t1, fi=0.5, fo=0.5, z=10):
        """登记一个 timed overlay：asset 名、最终画面位置 (x,y)、显示区间 [t0,t1]、淡入淡出秒数、层级 z。"""
        self.manifest.append({"name": name, "x": int(x), "y": int(y), "t0": round(float(t0), 3),
                              "t1": round(float(t1), 3), "fi": fi, "fo": fo, "z": z})

    def flush_manifest(self, path="work/build/assets_manifest.json"):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        json.dump({"static": self.manifest, "subs": self.manifest_sub}, open(path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print(f"manifest: {len(self.manifest)} static, {len(self.manifest_sub)} subs -> {path}")

    # ---------- 整幅渐变层 ----------
    def side_dim(self, name, left_alpha=0.88, reach=0.62, base=0.10, power=1.35, rgb=(4, 4, 4)):
        """片头左侧压暗层：alpha 从左边 left_alpha 按 (1 - clip((x-0.02)/reach))^power 衰减 + base。"""
        W, H = self.size
        x = np.linspace(0, 1, W)
        alpha = left_alpha * (1 - np.clip((x - 0.02) / reach, 0, 1)) ** power + base
        alpha = np.clip(alpha, 0, 0.92)
        g = np.zeros((H, W, 4), dtype=np.uint8); g[..., 0:3] = rgb
        g[..., 3] = (alpha * 255).astype(np.uint8)[None, :]
        self.save(Image.fromarray(g, "RGBA"), name); return name

    def radial_dim(self, name, a0=0.30, a1=0.42, inner=0.25, width=0.95, power=1.3, cap=0.80, rgb=(4, 4, 4)):
        """片尾/回忆压暗层：中心亮边缘暗（椭圆径向）。"""
        W, H = self.size
        Y, X = np.mgrid[0:H, 0:W]
        r = np.sqrt(((X - W / 2) / (W / 2)) ** 2 + ((Y - H / 2) / (H / 2)) ** 2)
        a = np.clip(a0 + a1 * np.clip((r - inner) / width, 0, 1) ** power, 0, cap)
        g = np.zeros((H, W, 4), dtype=np.uint8); g[..., 0:3] = rgb
        g[..., 3] = (a * 255).astype(np.uint8)
        self.save(Image.fromarray(g, "RGBA"), name); return name


def build_subtitles(g, subs, sched_actual, sub_y=880, font_size=48, line_height=66, bottom=166,
                    canvas_h=200, color=(255, 253, 247, 255), lead=0.06, tail=0.20, gap_before_next=0.05,
                    fade=0.14, z=100, size=None):
    """把逐句字幕（每句 1–2 行）渲染为透明 PNG 并生成 subs 清单。

    subs: 长度 = N+1 的列表，下标 1..N 每项为 [line1, line2?]；下标 0 占位 None。
    sched_actual: {"lines": {"1": {"start", "actual_end"? , "end"}}}
    显示区间: t0 = start - lead, t1 = min(actual_end + tail, 下一句 start - gap_before_next)，最后一句不截断。
    返回 manifest 列表（py 配字幕时务必与旁白稿逐字一致）。
    """
    W, H = size or g.size
    font = g.sans(font_size, w6=True)
    n = len(subs) - 1
    subs = list(subs)
    # 兜底：如果传入长度=n（没有占位），按 1-based 兼容
    if len(subs) == n:
        subs = [None] + subs
    out = []
    for i in range(1, n + 1):
        lines = subs[i]
        if isinstance(lines, str):
            lines = [lines]
        # 最多 2 行：超过则按 2 行均分劈开（建议手动断句）
        if len(lines) > 2:
            text = "".join(lines); mid = len(text) // 2
            lines = [text[:mid], text[mid:]]
        im = g.text_layer((W, canvas_h))
        ys = [bottom - (len(lines) - 1 - k) * line_height for k in range(len(lines))]
        for line, y in zip(lines, ys):
            g.add_text(im, (W // 2, y), line, font, color, anchor="md", stroke=3,
                       stroke_fill=(12, 12, 12, 215), shadow=(0, 3, 5, 200))
        name = f"sub_{i:02d}.png"
        g.save(im, name)
        v = sched_actual["lines"][str(i)]
        t0 = max(0.0, v["start"] - lead)
        t1 = (v.get("actual_end") or v["end"]) + tail
        if i < n:
            t1 = min(t1, sched_actual["lines"][str(i + 1)]["start"] - gap_before_next)
        out.append({"name": name, "x": 0, "y": sub_y, "t0": round(t0, 3), "t1": round(t1, 3),
                    "fi": 0.14, "fo": 0.14, "z": z})
    g.manifest_sub = out
    return out


# ---------------------------------------------------------------------------
# 画中画视频预处理（圆角 + alpha MOV）命令生成器：
#   python3 -c "from vlog_graphics import pip_cmd; print(pip_cmd('map.mp4','mask.png','out.mov',444,762,15.134,ss=0))"
# 说明: 源视频先 crop/scale 到目标尺寸（或直接 scale），fps=30，转 rgba，与 8bit mask 做 alphamerge，
#       输出 qtrle/argb 的 .mov（体积大但 alpha 精确；仅用于最终叠加输入，几分钟内用完即可删）。
# ---------------------------------------------------------------------------
def pip_cmd(src, mask_png, out_mov, w, h, dur, ss=0.0, src_crop_scale=None, fps=30):
    pre = src_crop_scale or f"scale={w}:{h}:flags=lanczos"
    fc = (f"[0:v]{pre},fps={fps},format=rgba[s];[1:v]format=gray[m];[s][m]alphamerge,format=argb[o]")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    if ss:
        cmd += ["-ss", f"{ss:.3f}"]
    cmd += ["-i", src, "-loop", "1", "-framerate", str(fps), "-i", mask_png,
            "-filter_complex", fc, "-map", "[o]", "-t", f"{dur:.3f}",
            "-c:v", "qtrle", "-pix_fmt", "argb", out_mov]
    return cmd


if __name__ == "__main__":
    print(__doc__)
