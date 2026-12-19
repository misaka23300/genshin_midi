"""乐理核心：调式识别、音级映射、八度折叠。

算法思路（参考 river flows in you 的高完整度做法）：
- 大小调共享同一套音高集合（关系大小调），统一用大调音阶映射到 C 大调；
- 按调式音级映射（原音阶第 i 级 -> C 大调第 i 级），保留旋律音程关系；
- 离调音吸附到最近音阶音级；
- 八度折叠先整体平移、再 ±12 就近折入，避免高音绕回低音。
"""

from __future__ import annotations

from collections import Counter

from .config import MAJOR_SCALE, MINOR_SCALE, BGI_MIN, BGI_MAX, NOTE_NAMES


def detect_key(hist: Counter[int]) -> tuple[int, str]:
    """从音高类直方图识别原调。

    返回 ``(root, mode)``，root 为 0-11（C=0），mode 为 'major'/'minor'。
    评分 = 音阶内音符覆盖率 + 主音出现频率加权，避免把出现最多的音误当主音。
    """
    total = sum(hist.values()) or 1
    best_score = -1.0
    best: tuple[int, str] = (0, "major")
    for root in range(12):
        for mode, scale in (("major", MAJOR_SCALE), ("minor", MINOR_SCALE)):
            pcs = {(root + x) % 12 for x in scale}
            cover = sum(hist[i] for i in pcs) / total
            score = cover + 0.1 * hist[root] / total
            if score > best_score:
                best_score, best = score, (root, mode)
    return best


def build_mapping(root: int, mode: str) -> tuple[dict[int, int], frozenset[int], int]:
    """建立原调音级 -> C 大调音级的映射。

    小调自动转成关系大调（小调主音 +3 半音），因为两者共用白键音高集合。
    返回 ``(映射表, 音阶音高类集合, 关系大调主音)``。
    """
    if mode == "minor":
        root = (root + 3) % 12
    scale = [(root + iv) % 12 for iv in MAJOR_SCALE]
    index = {pc: i for i, pc in enumerate(scale)}
    mapping = {pc: MAJOR_SCALE[i] for pc, i in index.items()}
    return mapping, frozenset(scale), root


def map_pitch_class(pc: int, mapping: dict[int, int], scale_pcs: frozenset[int]) -> int:
    """把音高类映射到 C 大调白键音级；离调音吸附到最近音阶音级。"""
    if pc in mapping:
        return mapping[pc]
    nearest = min(scale_pcs, key=lambda p: min((p - pc) % 12, (pc - p) % 12))
    return mapping[nearest]


def transpose_note(note: int, maj_root: int, scale_pcs: frozenset[int]) -> int:
    """整体移调到 C 大调（保持旋律轮廓）；离调音先按带符号最短距离吸附再移调。"""
    pc = note % 12
    if pc in scale_pcs:
        return note - maj_root
    best_d, best_abs = 0, 7
    for p in sorted(scale_pcs):
        d = (p - pc + 6) % 12 - 6
        if (abs(d), d) < (best_abs, best_d):
            best_abs, best_d = abs(d), d
    return note + best_d - maj_root


def find_best_shift(raw_mapped: list[int]) -> int:
    """找覆盖 48-83 最多的整体八度平移量（12 的整数倍）。

    先整体平移再处理离群音，能保住旋律的相对高低轮廓。
    """
    best_shift, best_count = 0, -1
    for k in range(-6, 7):
        s = k * 12
        count = sum(1 for n in raw_mapped if BGI_MIN <= n + s <= BGI_MAX)
        if count > best_count or (count == best_count and abs(k) < abs(best_shift // 12)):
            best_count, best_shift = count, s
    return best_shift


def fold_into_range(note: int, shift: int) -> int:
    """先整体平移 shift，再用 ±12 就近折进 48-83（高音最多降一个八度，低音最多升一个八度）。"""
    note += shift
    while note > BGI_MAX:
        note -= 12
    while note < BGI_MIN:
        note += 12
    return note


def key_label(root: int, mode: str) -> str:
    """调式可读名称，如 'A 大调' / 'G# 小调'。"""
    return f"{NOTE_NAMES[root]} {'大调' if mode == 'major' else '小调'}"
