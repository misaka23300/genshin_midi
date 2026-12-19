"""genshin-midi：把任意 MIDI 转成原神 BGI 21 键可播放的 MIDI。"""

from .converter import ConvertResult, convert
from .config import BGI_WHITE, BGI_MIN, BGI_MAX, NOTE_NAMES, note_name

__all__ = [
    "convert", "ConvertResult",
    "BGI_WHITE", "BGI_MIN", "BGI_MAX", "NOTE_NAMES", "note_name",
]
