"""终端可视化报告：彩色统计表、21 键覆盖图、八度分布柱状图。

无第三方依赖，仅用 ANSI 转义序列。支持 --no-color 关闭颜色。
"""

from __future__ import annotations

from collections import Counter

from .config import KEY_TO_NOTE, NOTE_TO_KEY, BGI_WHITE, note_name
from .converter import ConvertResult

# ANSI 颜色
_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_RED = "\033[31m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_BLUE = "\033[34m"
_MAGENTA = "\033[35m"
_CYAN = "\033[36m"

_COLOR_ENABLED = True


def set_color(enabled: bool) -> None:
    """全局开关颜色。"""
    global _COLOR_ENABLED
    _COLOR_ENABLED = enabled


def _c(text: str, color: str) -> str:
    return f"{color}{text}{_RESET}" if _COLOR_ENABLED else text


def _bar(value: int, maximum: int, width: int = 24, color: str = _GREEN) -> str:
    """生成彩色柱状图条。"""
    filled = int(width * value / maximum) if maximum else 0
    bar = _c("█" * filled, color) + _DIM + "░" * (width - filled) + _RESET if _COLOR_ENABLED else ("█" * filled + "░" * (width - filled))
    return bar


def print_report(result: ConvertResult) -> None:
    """打印单个文件的完整转换报告。"""
    name = result.src.name
    print()
    print(_c("═" * 64, _CYAN))
    print(_c(f"  🎹  BGI 21 键转换报告  ", _BOLD + _CYAN) + _DIM + name + _RESET)
    print(_c("═" * 64, _CYAN))

    # 基本信息
    print(_c("【调式分析】", _BOLD + _BLUE))
    print(f"  识别调式     {_c(result.key_name, _YELLOW)}")
    print(f"  整体八度平移 {result.shift:+d} 半音")
    print(f"  原音符数     {result.total_notes}")
    print(f"  输出音符数   {result.kept_notes}" + (f"  (清理跨八度和弦 -{result.dropped_chord_notes})" if result.dropped_chord_notes else ""))
    if result.off_scale_notes:
        print(f"  离调音吸附   {_c(str(result.off_scale_notes) + ' 个', _YELLOW)}")

    # 质量指标
    print()
    print(_c("【质量指标】", _BOLD + _BLUE))
    rate = result.hit_rate
    rate_color = _GREEN if rate >= 99 else (_YELLOW if rate >= 90 else _RED)
    print(f"  21 键命中率  {_bar(int(rate), 100, 20, rate_color)} {_c(f'{rate:.1f}%', rate_color)}")
    lo, hi = result.pitch_range
    print(f"  音域         {note_name(lo)}({lo}) - {note_name(hi)}({hi})")
    print(f"  超出 21 键   {len([n for n in result.pitch_counts if n not in BGI_WHITE])} 个音")

    # 八度分布柱状图
    print()
    print(_c("【八度分布】", _BOLD + _BLUE))
    oct_counts = Counter(n // 12 - 1 for n in result.pitch_counts.elements())
    max_oct = max(oct_counts.values()) if oct_counts else 1
    for octave in sorted(oct_counts):
        count = oct_counts[octave]
        label = f"C{octave}-B{octave}"
        print(f"  {label:8s} {_bar(count, max_oct, 24, _MAGENTA)} {count:5d}")

    # 21 键覆盖图（三排琴键）
    print()
    print(_c("【21 键使用热度】", _BOLD + _BLUE))
    max_note = max(result.pitch_counts.values()) if result.pitch_counts else 1
    rows = [
        ("高音 Q-U", ["Q", "W", "E", "R", "T", "Y", "U"]),
        ("中音 A-J", ["A", "S", "D", "F", "G", "H", "J"]),
        ("低音 Z-M", ["Z", "X", "C", "V", "B", "N", "M"]),
    ]
    for label, keys in rows:
        print(f"  {label}:")
        cells = []
        for key in keys:
            note = KEY_TO_NOTE[key]
            count = result.pitch_counts.get(note, 0)
            if count == 0:
                cells.append(f"  {key}:{_DIM}--{_RESET}  ")
            else:
                level = int(4 * count / max_note)  # 0-4 热度
                shade = _GREEN if level <= 1 else (_YELLOW if level <= 2 else _RED)
                mark = _c("●" * (level + 1), shade)
                cells.append(f" {key}:{mark}{count:4d}")
        print("   " + "".join(cells))

    # 底部结论
    print()
    if rate >= 99:
        verdict = _c("✓ 全部音符可由 BGI 21 键播放，transpose 设为 0 即可", _GREEN)
    else:
        verdict = _c("⚠ 存在超出 21 键的音符，请检查", _YELLOW)
    print("  " + verdict)
    print(_c("═" * 64, _CYAN))


def print_summary(results: list[ConvertResult]) -> None:
    """打印批量转换的总览表。"""
    if not results:
        return
    print()
    print(_c("═" * 64, _CYAN))
    print(_c("  📊  批量转换总览", _BOLD + _CYAN))
    print(_c("═" * 64, _CYAN))
    print(f"  {'文件':<28} {'调式':<12} {'音符':>6} {'命中率':>8}")
    print("  " + "-" * 58)
    for r in results:
        rate_color = _GREEN if r.hit_rate >= 99 else (_YELLOW if r.hit_rate >= 90 else _RED)
        name = r.src.name[:28]
        print(f"  {name:<28} {r.key_name:<12} {r.kept_notes:>6} {_c(f'{r.hit_rate:.1f}%', rate_color):>8}")
    print(_c("═" * 64, _CYAN))
