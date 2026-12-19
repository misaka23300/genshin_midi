"""转换流程：任意完整 MIDI -> 原神 BGI 21 键可播放 MIDI。

流程：读取音符 -> 识别调式 -> 音级映射 -> 八度折叠 -> 和弦清理 -> 写 MIDI。
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import mido

from .config import BGI_WHITE, BGI_MIN, BGI_MAX, NOTE_TO_KEY
from .music_theory import (
    detect_key, build_mapping, transpose_note, find_best_shift, fold_into_range, key_label,
)


@dataclass
class ConvertResult:
    """转换结果与统计信息，供报告模块使用。"""

    src: Path
    dst: Path
    key_name: str
    mode: str
    shift: int
    total_notes: int
    kept_notes: int
    hit_count: int
    pitch_counts: Counter[int] = field(default_factory=Counter)
    dropped_chord_notes: int = 0
    off_scale_notes: int = 0

    @property
    def hit_rate(self) -> float:
        return 100.0 * self.hit_count / self.kept_notes if self.kept_notes else 0.0

    @property
    def pitch_range(self) -> tuple[int, int]:
        return (min(self.pitch_counts), max(self.pitch_counts)) if self.pitch_counts else (0, 0)


def collect_notes(midi: mido.MidiFile) -> list[tuple[int, int, int, int]]:
    """收集所有轨道的音符，返回 ``(绝对tick, 音高, 力度, 时值tick)`` 列表。"""
    events: list[list[int]] = []
    for track in midi.tracks:
        tick = 0
        active: dict[int, list[int]] = {}
        for msg in track:
            tick += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                if active.get(msg.note):
                    i = active[msg.note].pop(0)
                    events[i][3] = max(1, tick - events[i][0])
                active.setdefault(msg.note, []).append(len(events))
                events.append([tick, msg.note, msg.velocity, 0])
            elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                if active.get(msg.note):
                    i = active[msg.note].pop(0)
                    events[i][3] = max(1, tick - events[i][0])
        for idxs in active.values():
            for i in idxs:
                events[i][3] = max(1, midi.ticks_per_beat // 2)
    return [tuple(e) for e in events]


def clean_chords(events: list[tuple[int, int, int, int]]) -> tuple[list[tuple[int, int, int, int]], int]:
    """同 tick 的低音声部折入低八度（48-59）保留，仅合并同度重叠。

    返回 ``(清理后的音符, 被合并的音符数)``。
    """
    by_tick: dict[int, list[tuple[int, int, int]]] = defaultdict(list)
    for tick, note, vel, dur in events:
        by_tick[tick].append((note, vel, dur))

    kept: list[tuple[int, int, int, int]] = []
    dropped = 0
    for tick, group in by_tick.items():
        highest = max(n for n, _, _ in group)
        merged: dict[int, tuple[int, int, int]] = {}
        for note, vel, dur in group:
            if note < highest - 12:  # 低音声部：折入低八度，避免与旋律挤在一起
                while note > 59:
                    note -= 12
                while note < BGI_MIN:
                    note += 12
            if note in merged:
                dropped += 1
                if vel > merged[note][1]:
                    merged[note] = (note, vel, dur)
                continue
            merged[note] = (note, vel, dur)
        kept.extend((tick, n, v, d) for n, v, d in merged.values())
    kept.sort()
    return kept, dropped


def convert(src: Path, dst: Path, bpm: int | None = None) -> ConvertResult | None:
    """转换单个 MIDI 文件，返回统计结果；无音符时返回 None。"""
    try:
        midi = mido.MidiFile(src)
    except OSError:
        # 个别下载的 MIDI 含非法数据字节（>127），用 clip 容错读取
        midi = mido.MidiFile(src, clip=True)
    tpb = midi.ticks_per_beat
    events = collect_notes(midi)
    if not events:
        return None

    # 1) 识别调式并建立映射
    hist = Counter(n % 12 for _, n, _, _ in events)
    root, mode = detect_key(hist)
    mapping, scale_pcs, maj_root = build_mapping(root, mode)
    # 2) 整体移调（保持旋律轮廓），离调音先吸附再移调；求最佳整体平移量
    raw_mapped = [
        (tick, transpose_note(n, maj_root, scale_pcs), vel, dur)
        for tick, n, vel, dur in events
    ]
    shift = find_best_shift([n for _, n, _, _ in raw_mapped])

    # 3) 八度折叠（带原力度与时值）+ 统计离调音
    converted: list[tuple[int, int, int, int]] = []
    off_scale = 0
    for (tick, mapped, _, dur), (_, orig, vel, _) in zip(raw_mapped, events):
        converted.append((tick, fold_into_range(mapped, shift), vel, dur))
        if orig % 12 not in scale_pcs:
            off_scale += 1

    # 4) 和弦清理（低音折入低八度保留，仅去同度重叠）
    kept, dropped = clean_chords(converted)

    # 5) 写 MIDI（用绝对时间统一生成事件，避免负 delta）
    out = mido.MidiFile(ticks_per_beat=tpb)
    out.type = 0
    track = mido.MidiTrack()
    track.append(mido.MetaMessage("track_name", name="Genshin 21-Key"))
    if bpm is None:
        # 默认沿用第一个 tempo 轨道的首条 tempo（保持既有听感）。
        # 仅当该轨道无音符、只有一条静态 tempo，且它晚于乐曲开始（实际不生效）
        # 或与含音符轨道同 tick 冲突时，改取含音符轨道在乐曲开始处的 tempo。
        infos = []
        for tr in midi.tracks:
            has_notes = any(m.type == "note_on" and m.velocity > 0 for m in tr)
            tick = 0
            tempos = []
            for msg in tr:
                tick += msg.time
                if msg.type == "set_tempo":
                    tempos.append((tick, msg.tempo))
            if tempos:
                infos.append((has_notes, tempos))
        if infos:
            has_notes0, tempos0 = infos[0]
            pick = tempos0[0][1]
            if not has_notes0 and len(tempos0) == 1:
                tk0 = tempos0[0][0]
                for hn, tempos in infos[1:]:
                    if not hn:
                        continue
                    if tk0 > 0:
                        early = [t for tk, t in tempos if tk == 0]
                        if early:
                            pick = early[0]
                            break
                    else:
                        same = [t for tk, t in tempos if tk == tk0]
                        if same and same[0] != pick:
                            pick = same[0]
                            break
            bpm = round(mido.tempo2bpm(pick))
    if bpm:
        track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
    track.append(mido.MetaMessage("time_signature", numerator=4, denominator=4))

    abs_events: list[list[int]] = []  # [tick, is_off, note, velocity]
    off_index: dict[int, int] = {}
    for tick, note, vel, dur in kept:
        dur = max(1, dur)
        if note in off_index and abs_events[off_index[note]][0] > tick:
            abs_events[off_index[note]][0] = tick  # 同音重触发：截断前一个音
        abs_events.append([tick, 0, note, vel])
        off_index[note] = len(abs_events)
        abs_events.append([tick + dur, 1, note, 0])
    abs_events.sort(key=lambda e: (e[0], e[1]))

    last = 0
    for tick, is_off, note, vel in abs_events:
        msg = mido.Message("note_off" if is_off else "note_on",
                           note=note, velocity=vel, time=tick - last)
        track.append(msg)
        last = tick
    track.append(mido.MetaMessage("end_of_track", time=0))
    out.tracks.append(track)

    dst.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst)

    pitch_counts = Counter(n for _, n, _, _ in kept)
    hit = sum(1 for n in pitch_counts.elements() if n in BGI_WHITE)
    return ConvertResult(
        src=src, dst=dst, key_name=key_label(root, mode), mode=mode, shift=shift,
        total_notes=len(events), kept_notes=len(kept), hit_count=hit,
        pitch_counts=pitch_counts, dropped_chord_notes=dropped, off_scale_notes=off_scale,
    )
