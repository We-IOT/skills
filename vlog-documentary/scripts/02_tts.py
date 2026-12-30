#!/usr/bin/env python3
"""02_tts.py — edge-tts 逐句合成旁白 + 语音/静音时长统计

用法:
  python3 02_tts.py --script work/script.txt --outdir work/tts/lines_final \
      --voice zh-CN-YunxiNeural --rate -4%

读取 script.txt（一行一句，忽略空行），为第 i 句生成 <outdir>/<i:02d>.mp3；
已存在且 >1KB 的文件默认跳过（改了某句就删掉对应 mp3 再跑）。
最后写 <outdir>/info.json: [{i,text,dur,lead,tail,speech}]。
"""
import argparse, asyncio, json, os, sys

import edge_tts
from pydub import AudioSegment
from pydub.silence import detect_leading_silence


async def synth_one(i, text, out, voice, rate, sem, retries=4):
    path = os.path.join(out, f"{i:02d}.mp3")
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return
    async with sem:
        for attempt in range(retries):
            try:
                c = edge_tts.Communicate(text, voice, rate=rate)
                await c.save(path)
                if os.path.getsize(path) > 1000:
                    return
            except Exception as e:  # 网络抖动/限流
                print(f"  retry {i} ({attempt + 1}/{retries}): {e}", file=sys.stderr)
                await asyncio.sleep(2 + attempt * 2)
        raise RuntimeError(f"TTS failed for line {i}: {text[:20]}")


async def run_all(lines, outdir, voice, rate, concurrency):
    os.makedirs(outdir, exist_ok=True)
    sem = asyncio.Semaphore(concurrency)
    await asyncio.gather(*[synth_one(i, t, outdir, voice, rate, sem) for i, t in enumerate(lines, 1)])


def stats(lines, outdir, silence_db=-40.0):
    info = []
    for i, text in enumerate(lines, 1):
        p = os.path.join(outdir, f"{i:02d}.mp3")
        a = AudioSegment.from_file(p)
        lead = detect_leading_silence(a, silence_threshold=silence_db)
        tail = detect_leading_silence(a.reverse(), silence_threshold=silence_db)
        speech = len(a) - lead - tail
        info.append({"i": i, "text": text, "dur": round(len(a) / 1000, 3),
                     "lead": round(lead / 1000, 3), "tail": round(tail / 1000, 3),
                     "speech": round(speech / 1000, 3)})
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--script", default="work/script.txt")
    ap.add_argument("--outdir", default="work/tts/lines_final")
    ap.add_argument("--voice", default="zh-CN-YunxiNeural")
    ap.add_argument("--rate", default="-4%")
    ap.add_argument("--concurrency", type=int, default=4)
    args = ap.parse_args()

    lines = [l.strip() for l in open(args.script, encoding="utf-8") if l.strip()]
    if not lines:
        sys.exit("script.txt 为空")
    print(f"lines={len(lines)} voice={args.voice} rate={args.rate}")
    asyncio.run(run_all(lines, args.outdir, args.voice, args.rate, args.concurrency))
    info = stats(lines, args.outdir)
    with open(os.path.join(args.outdir, "info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    for x in info:
        print(f"{x['i']:02d} dur={x['dur']:5.2f} speech={x['speech']:5.2f} {x['text'][:28]}")
    total = sum(x["speech"] for x in info)
    print(f"n={len(info)}  speech_total={total:.3f}s  (语音总和；成片还需加上句间停顿与片头片尾)")
    print("提示: 记下 speech_total，用 03_schedule.py 排时间表；如需用本次时长也可重跑本脚本（已存在则跳过）。")


if __name__ == "__main__":
    main()
