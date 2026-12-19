# genshin-midi

把任意完整 MIDI 转成**原神 BGI（BetterGenshinImpact）风物之诗琴**可播放的 MIDI。

目标：100% 音符落在 BGI 的 **21 个白键（MIDI 48–83，C3–B5）** 上，导入 BGI 后 `transpose = 0` 即可演奏。

## 快速开始

```bash
# 单文件
python main.py "C:/Users/laffey/Music/midi/希望有羽毛和翅膀.mid" --out-dir 输出目录

# 批量（整个目录）
python main.py "C:/Users/laffey/Music/midi" --out-dir 输出目录

# 查看 BGI 键位表
python main.py --keys
```

## 依赖

| 依赖 | 版本要求 | 用途 | 安装方式 |
|---|---|---|---|
| Python | ≥ 3.10（实测 3.13） | 运行环境 | 自行安装 |
| [mido](https://pypi.org/project/mido/) | ≥ 1.3（实测 1.3.3） | MIDI 解析与写出；`clip=True` 容错读取需要 1.3+ | `pip install mido` |
| packaging | 随 mido 自动安装 | mido 的内部依赖 | pip 自动处理 |

一键安装：`pip install -r requirements.txt`

其余全部为标准库（`argparse`、`sys`、`pathlib`、`collections`、`dataclasses`），无需额外安装；
终端报告为纯 ANSI 转义序列，不依赖 colorama 等第三方库。

**不需要** `python-rtmidi` / `pygame`：它们是 mido 的实时端口 extra，本项目只做 MIDI 文件读写，不碰实时端口。

## 命令行选项

| 选项 | 说明 |
|---|---|
| `--out-dir DIR` | 输出目录，默认 `out` |
| `--suffix SUF` | 输出文件名后缀，默认 `_BGI` |
| `--bpm N` | 覆盖速度，默认沿用原曲 |
| `--quiet` | 只输出简要结果，不打印详细报告 |
| `--no-color` | 关闭彩色输出 |
| `--keys` | 打印 BGI 键位表后退出 |

## 键位映射

BGI 风物之诗琴只有 21 个白键，超出 48–83 或黑键的音会被静默丢弃。

| 排 | 键盘 | MIDI | 音名 |
|---|---|---|---|
| 高 | Q W E R T Y U | 72 74 76 77 79 81 83 | C5–B5 |
| 中 | A S D F G H J | 60 62 64 65 67 69 71 | C4–B4 |
| 低 | Z X C V B N M | 48 50 52 53 55 57 59 | C3–B3 |

数据来源：BetterGenshinImpact 源码 `InstrumentProfileService.cs:20-24`。

## 转换算法

参考 river flows in you 的高完整度做法：

1. **调式识别**：音高类直方图 + 大小调模板匹配，主音频率加权（避免认错主音）。
2. **移调映射**：大小调统一按关系大调处理，整体移调到 C 大调以保持旋律轮廓（不做按八度块的音级替换，避免六/七级音被顶高八度）；离调音按带符号最短距离吸附到音阶音后再移调。
3. **八度折叠**：先找覆盖 48–83 最多的整体八度平移量，再用 ±12 就近折入——高音最多降一个八度、低音最多升一个八度，避免"高音绕回低音"。
4. **和弦清理**：同一时刻比最高音低一个八度以上的低音声部折入低八度（C3–B3）保留伴奏，仅合并同度重叠（原神琴可同时按相邻键）。
5. **输出**：合并为单轨标准 MIDI；配对 note_on/note_off 保留原音符时值，同音重触发时自动截断前一个音。

## 项目结构

```
genshin-midi/
├── main.py                 # CLI 入口
├── README.md
├── requirements.txt        # 第三方依赖（mido）
├── .gitignore
└── genshin_midi/
    ├── __init__.py         # 公共 API
    ├── config.py           # BGI 键位常量、音阶定义
    ├── music_theory.py     # 调式识别、音级映射、八度折叠
    ├── converter.py        # 转换流程 + ConvertResult 数据结构
    └── report.py           # 彩色终端报告（柱状图、21 键热度图）
```

各模块职责单一，便于维护：改 BGI 键位只需动 `config.py`；改算法只需动 `music_theory.py`；改报告样式只需动 `report.py`。

## 作为库调用

```python
from pathlib import Path
from genshin_midi import convert, note_name

result = convert(Path("input.mid"), Path("output.mid"))
print(result.key_name, result.hit_rate, result.pitch_range)
```
