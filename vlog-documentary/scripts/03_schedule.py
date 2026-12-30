#!/usr/bin/env python3
"""03_schedule.py — 由旁白稿 + 实测语音时长生成旁白时间表

输入:
  --info   work/tts/lines_final/info.json  (02_tts.py 输出；缺失时退回读 script + tts-dir 现测 mp3)
  --plan   work/timing_plan.json (可选):
      {
        "start": 4.0,              # 第 1 句起点（秒）
        "gap": 0.35,               # 默认句间停顿
        "pauses": {"12": 0.5},     # 第 12 句之后额外停顿（章节切换）
        "pinned": {"3": 13.76},    # 把某句 start 硬锚到指定秒
        "min_gap": 0.22            # 压缩停顿时允许的最小句间隔
      }
  --total  最后一句“结束”的目标秒数（通常 = 成片时长 - 片尾时长）；<=0 表示不拟合
输出:
  work/schedule.json: {"lines": {"1": {"start","end","text","speech"}}, "end": 最后一句结束}

规则:
  1) 顺序排布: start_i = prev_end + gap + pauses[上一句]；遇到 pinned 以 pinned 为准（过小则报错）。
  2) --total 大于当前总长: 把差额平均加到所有“非 pinned 句”前的空隙；
     --total 小于当前总长: 按“水填法”压缩空隙，直到差值补足或全部触到 min_gap（此时给出警告）。
"""
import argparse, json, os, sys


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--info", default="work/tts/lines_final/info.json")
    ap.add_argument("--script", default="work/script.txt", help="info.json 缺失时回退读取脚本并用 pydub 测 mp3")
    ap.add_argument("--tts-dir", default="work/tts/lines_final")
    ap.add_argument("--plan", default=None)
    ap.add_argument("--total", type=float, default=0.0, help="最后一句结束的目标秒数；<=0 不拟合")
    ap.add_argument("--out", default="work/schedule.json")
    args = ap.parse_args()

    if os.path.exists(args.info):
        info = json.load(open(args.info, encoding="utf-8"))
        lines = [x["text"] for x in info]
        speech = [float(x["speech"]) for x in info]
    else:
        from pydub import AudioSegment
        from pydub.silence import detect_leading_silence
        lines = [l.strip() for l in open(args.script, encoding="utf-8") if l.strip()]
        speech = []
        for i in range(1, len(lines) + 1):
            a = AudioSegment.from_file(os.path.join(args.tts_dir, f"{i:02d}.mp3"))
            ld = detect_leading_silence(a, silence_threshold=-40.0)
            tl = detect_leading_silence(a.reverse(), silence_threshold=-40.0)
            speech.append((len(a) - ld - tl) / 1000)
    n = len(lines)
    plan = {"start": 4.0, "gap": 0.35, "pauses": {}, "pinned": {}, "min_gap": 0.22}
    if args.plan and os.path.exists(args.plan):
        plan.update(json.load(open(args.plan, encoding="utf-8")))
    start0 = float(plan["start"]); gap = float(plan["gap"]); min_gap = float(plan["min_gap"])
    pauses = {str(k): float(v) for k, v in plan.get("pauses", {}).items()}
    pinned = {int(k): float(v) for k, v in plan.get("pinned", {}).items()}
    # g[i] = 第 i 句（0-based）之前的空隙；g[0] 不使用
    g = [0.0] + [gap + pauses.get(str(i), 0.0) for i in range(1, n)]

    def layout():
        st = [0.0] * n; en = [0.0] * n
        for i in range(n):
            if (i + 1) in pinned:
                st[i] = pinned[i + 1]
                if i > 0 and st[i] < en[i - 1] + min_gap - 1e-6:
                    raise SystemExit(
                        f"pinned 冲突: 第 {i+1} 句 pinned={st[i]:.3f} 早于前句结束+min_gap {en[i-1] + min_gap:.3f}")
            else:
                st[i] = start0 if i == 0 else en[i - 1] + g[i]
            en[i] = st[i] + speech[i]
        return st, en

    st, en = layout()
    if args.total and args.total > 0:
        target = args.total
        if en[-1] > target + 1e-6:
            print(f"警告: 当前最后一句结束 {en[-1]:.3f}s 超过 --total {target:.3f}s，请删句或减少停顿", file=sys.stderr)
        else:
            for _ in range(120):
                diff = target - en[-1]
                if abs(diff) < 0.002:
                    break
                slots = [i for i in range(1, n) if i not in pinned]
                if not slots:
                    break
                if diff > 0:
                    for i in slots:
                        g[i] += diff / len(slots)
                else:
                    remain = -diff
                    # 水填：每次把仍高于 min_gap 的空隙统一降一点，直到补足 remain 或全部触底
                    while remain > 1e-6:
                        avail = [i for i in slots if g[i] > min_gap + 1e-6]
                        if not avail:
                            break
                        step = remain / len(avail)
                        lowest = min(g[i] - min_gap for i in avail)
                        each = min(step, lowest)
                        for i in avail:
                            g[i] -= each
                        remain -= each * len(avail)
                    if remain > 1e-3:
                        print(f"警告: 空隙已压到 min_gap={min_gap}s 仍无法达到 total={target:.3f}s"
                              f"（当前最后结束 {en[-1]:.3f}s）；可删句/缩短旁白", file=sys.stderr)
                        break
                st, en = layout()

    lines_out = {str(i + 1): {"start": round(st[i], 3), "end": round(en[i], 3),
                              "text": lines[i], "speech": round(speech[i], 3)} for i in range(n)}
    out = {"lines": lines_out, "end": round(en[-1], 3),
           "total_target": args.total if args.total > 0 else None,
           "gap": round(gap, 3), "pauses": pauses,
           "pinned": {str(k): v for k, v in pinned.items()}}
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"wrote {args.out}: {n} lines, first={st[0]:.2f}s, last_end={en[-1]:.3f}s")
    for i in range(n):
        gap_after = (st[i + 1] - en[i]) if i + 1 < n else 0.0
        print(f"{i+1:02d} {st[i]:7.2f} -> {en[i]:7.2f}  (gap {gap_after:4.2f})  {lines[i][:30]}")


if __name__ == "__main__":
    main()
