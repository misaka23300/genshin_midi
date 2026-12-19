"""常量与配置：原神 BGI 风物之诗琴的 21 键映射与音阶定义。

数据来源：BetterGenshinImpact 源码
``BetterGenshinImpact/GameTask/Music/Service/InstrumentProfileService.cs:20-24``
"""

from __future__ import annotations

# BGI 风物之诗琴：21 个白键，MIDI 48-83（C3-B5）
# 超出此范围或黑键的音会被 BGI 静默丢弃
BGI_WHITE: frozenset[int] = frozenset({
    48, 50, 52, 53, 55, 57, 59,  # C3-B3: Z X C V B N M
    60, 62, 64, 65, 67, 69, 71,  # C4-B4: A S D F G H J
    72, 74, 76, 77, 79, 81, 83,  # C5-B5: Q W E R T Y U
})
BGI_MIN = 48
BGI_MAX = 83
BGI_SPAN = 36  # 3 个八度 = 36 半音

# 键位 -> 音高（展示用）
KEY_TO_NOTE: dict[str, int] = {
    "Z": 48, "X": 50, "C": 52, "V": 53, "B": 55, "N": 57, "M": 59,
    "A": 60, "S": 62, "D": 64, "F": 65, "G": 67, "H": 69, "J": 71,
    "Q": 72, "W": 74, "E": 76, "R": 77, "T": 79, "Y": 81, "U": 83,
}
NOTE_TO_KEY: dict[int, str] = {v: k for k, v in KEY_TO_NOTE.items()}

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
MAJOR_SCALE = (0, 2, 4, 5, 7, 9, 11)  # 大调音阶音级
MINOR_SCALE = (0, 2, 3, 5, 7, 8, 10)  # 小调音阶音级


def note_name(note: int) -> str:
    """MIDI 音高 -> 音名，如 60 -> C4。"""
    return f"{NOTE_NAMES[note % 12]}{note // 12 - 1}"
