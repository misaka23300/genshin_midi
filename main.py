#!/usr/bin/env python3
"""命令行入口：把任意 MIDI 转成原神 BGI 21 键可播放的 MIDI。

用法：
    python main.py 输入.mid [选项]
    python main.py 输入目录 --out-dir 输出目录

示例：
    python main.py "C:/Users/laffey/Music/midi/1792231_希望有羽毛和翅膀.mid" \
        --out-dir "C:/Users/laffey/Music/midi/最终版" --suffix _BGI
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from genshin_midi import convert, ConvertResult
from genshin_midi import report
from genshin_midi.config import BGI_WHITE, KEY_TO_NOTE, note_name


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="把任意 MIDI 转成原神 BGI 风物之诗琴（21 键）可播放的 MIDI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("input", nargs="?", help="输入 .mid 文件或目录（--keys 时可不填）")
    parser.add_argument("--out-dir", default="out", help="输出目录（默认 out）")
    parser.add_argument("--suffix", default="_BGI", help="输出文件名后缀（默认 _BGI）")
    parser.add_argument("--bpm", type=int, default=None, help="覆盖速度（默认沿用原曲）")
    parser.add_argument("--no-color", action="store_true", help="关闭彩色输出")
    parser.add_argument("--quiet", action="store_true", help="只输出简要结果，不打印详细报告")
    parser.add_argument("--keys", action="store_true", help="打印 BGI 键位表后退出")
    return parser


def print_key_table() -> None:
    """打印 BGI 21 键映射表。"""
    print("\nBGI 风物之诗琴 21 键映射（MIDI 48-83，C3-B5，纯白键）：\n")
    for row in ("ZXCVBNM", "ASDFGHJ", "QWERTYU"):
        cells = [f"{k}={note_name(KEY_TO_NOTE[k])}" for k in row]
        print("  " + "  ".join(f"{c:<9}" for c in cells))
    print("\n超出 48-83 或黑键的音会被 BGI 丢弃。\n")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report.set_color(not args.no_color)

    if args.keys:
        print_key_table()
        return 0

    if not args.input:
        print("错误：请指定输入 .mid 文件或目录", file=sys.stderr)
        return 2
    src = Path(args.input)
    if src.is_file():
        files = [src]
    elif src.is_dir():
        files = sorted(p for p in src.rglob("*.mid") if args.suffix not in p.stem)
    else:
        print(f"错误：找不到输入 {src}", file=sys.stderr)
        return 2
    if not files:
        print(f"错误：没有找到 .mid 文件：{src}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    results: list[ConvertResult] = []
    for f in files:
        dst = out_dir / f"{f.stem}{args.suffix}.mid"
        result = convert(f, dst, args.bpm)
        if result is None:
            print(f"跳过（无音符）：{f.name}")
            continue
        results.append(result)
        if args.quiet:
            print(f"{f.name} -> {dst.name}  "
                  f"{result.key_name}  {result.kept_notes} 音  "
                  f"命中率 {result.hit_rate:.1f}%")
        else:
            report.print_report(result)

    if len(results) > 1 and not args.quiet:
        report.print_summary(results)
    print(f"\n完成，共转换 {len(results)} 首 -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
