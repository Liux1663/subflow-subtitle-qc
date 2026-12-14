"""SubFlow Subtitle QC — Zero-dependency Netflix CPS readability checker,
auto line-wrapper, duration padder, and 9:16/16:9 FFmpeg ASS subtitle exporter.

Open-source CLI extracted from SubFlow Studio (https://subflow-studio.onrender.com/).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import textwrap
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

__version__ = "1.0.0"

TIME_RE = re.compile(
    r"(?P<sh>\d{1,2}):(?P<sm>\d{2}):(?P<ss>\d{2})[,.](?P<sms>\d{3})\s*-->\s*"
    r"(?P<eh>\d{1,2}):(?P<em>\d{2}):(?P<es>\d{2})[,.](?P<ems>\d{3})"
)


@dataclass
class SubtitleCue:
    index: int
    start_sec: float
    end_sec: float
    text: str
    secondary: str = ""
    cps: float = 0.0
    warnings: list[str] | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["warnings"] = self.warnings or []
        return d


def _to_seconds(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def fmt_srt_time(seconds: float) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(total_ms, 3600000)
    mins, rem = divmod(rem, 60000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def fmt_vtt_time(seconds: float) -> str:
    return fmt_srt_time(seconds).replace(",", ".")


def fmt_ass_time(seconds: float) -> str:
    total_cs = max(0, int(round(seconds * 100)))
    hours, rem = divmod(total_cs, 360000)
    mins, rem = divmod(rem, 6000)
    secs, cs = divmod(rem, 100)
    return f"{hours}:{mins:02d}:{secs:02d}.{cs:02d}"


def parse_subtitles(raw_text: str) -> list[SubtitleCue]:
    """Parse SRT or WebVTT text into structured SubtitleCue entries."""
    cleaned = raw_text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n\s*\n", cleaned.strip())
    cues: list[SubtitleCue] = []

    for block in blocks:
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        if not lines or lines[0].upper().startswith("WEBVTT"):
            continue
        time_idx = -1
        match = None
        for i, ln in enumerate(lines):
            m = TIME_RE.search(ln)
            if m:
                time_idx = i
                match = m
                break
        if match is None:
            continue
        text_lines = lines[time_idx + 1 :]
        if not text_lines:
            continue
        start_s = _to_seconds(
            match.group("sh"), match.group("sm"), match.group("ss"), match.group("sms")
        )
        end_s = _to_seconds(
            match.group("eh"), match.group("em"), match.group("es"), match.group("ems")
        )
        cues.append(
            SubtitleCue(
                index=len(cues) + 1,
                start_sec=start_s,
                end_sec=max(start_s + 0.1, end_s),
                text="\n".join(text_lines),
            )
        )
    return cues


def is_cjk_language(lang: str) -> bool:
    low = lang.lower()
    return any(k in low for k in ["chinese", "zh", "中文", "japanese", "ja", "日语", "korean", "ko", "韩语"])


def auto_wrap_text(text: str, max_line_chars: int, is_cjk: bool) -> str:
    """Wrap overly long single subtitle lines cleanly into balanced 2-line broadcast format."""
    flat = re.sub(r"\s+", " ", text.replace("\n", " ")).strip()
    if len(flat) <= max_line_chars:
        return flat
    if is_cjk:
        mid = len(flat) // 2
        for offset in range(0, min(6, mid)):
            for idx in (mid + offset, mid - offset):
                if 0 < idx < len(flat) and flat[idx - 1] in "，。！？、；：—…":
                    return flat[:idx].strip() + "\n" + flat[idx:].strip()
        return flat[:mid].strip() + "\n" + flat[mid:].strip()
    wrapped = textwrap.wrap(flat, width=max_line_chars, break_long_words=False)
    if len(wrapped) > 2:
        half = (len(wrapped) + 1) // 2
        return " ".join(wrapped[:half]) + "\n" + " ".join(wrapped[half:])
    return "\n".join(wrapped)


def auto_fix_cues(cues: list[SubtitleCue], lang: str = "English") -> list[SubtitleCue]:
    """Rebalance long subtitle lines and gently extend ultra-brief durations without overlap."""
    cjk = is_cjk_language(lang)
    max_line = 18 if cjk else 40
    for i, cue in enumerate(cues):
        cue.text = auto_wrap_text(cue.text.strip(), max_line_chars=max_line, is_cjk=cjk)
        if (cue.end_sec - cue.start_sec) < 0.85:
            next_start = cues[i + 1].start_sec - 0.08 if i + 1 < len(cues) else cue.start_sec + 1.2
            if next_start > cue.end_sec:
                cue.end_sec = min(next_start, cue.start_sec + 1.0)
    return cues


def analyze_qc(cues: list[SubtitleCue], lang: str = "English") -> dict[str, Any]:
    """Check Netflix/YouTube reading speed (CPS), duration bounds, overlaps, and line length."""
    cjk = is_cjk_language(lang)
    max_cps = 9.0 if cjk else 20.0
    max_line_chars = 18 if cjk else 42

    issues = 0
    for i, cue in enumerate(cues):
        content = cue.text.strip()
        dur = max(0.1, cue.end_sec - cue.start_sec)
        char_count = len(re.sub(r"\s+", "" if cjk else " ", content))
        cps = round(char_count / dur, 1)
        cue.cps = cps

        warns: list[str] = []
        if cps > max_cps:
            warns.append(f"Fast reading speed ({cps} CPS > {max_cps})")
        if dur < 0.7:
            warns.append(f"Too brief ({dur:.2f}s < 0.70s)")
        if dur > 7.5:
            warns.append(f"Long cue ({dur:.1f}s > 7.5s)")
        if i + 1 < len(cues) and cue.end_sec > cues[i + 1].start_sec:
            warns.append(f"Overlap with cue #{cues[i + 1].index}")
        for ln in content.split("\n"):
            if len(ln) > max_line_chars:
                warns.append(f"Long line ({len(ln)} chars > {max_line_chars})")
                break
        cue.warnings = warns
        if warns:
            issues += 1

    total = max(1, len(cues))
    score = max(0, int(round(100.0 * (total - issues) / total)))
    return {
        "total_cues": len(cues),
        "cues_with_warnings": issues,
        "qc_score": score,
        "language": lang,
        "max_cps_limit": max_cps,
        "max_line_chars": max_line_chars,
        "flagged_cues": [c.to_dict() for c in cues if c.warnings],
    }


def export_srt(cues: list[SubtitleCue]) -> str:
    blocks = []
    for c in cues:
        body = f"{c.text}\n{c.secondary}" if c.secondary else c.text
        blocks.append(f"{c.index}\n{fmt_srt_time(c.start_sec)} --> {fmt_srt_time(c.end_sec)}\n{body}")
    return "\n\n".join(blocks) + "\n"


def export_vtt(cues: list[SubtitleCue]) -> str:
    blocks = ["WEBVTT"]
    for c in cues:
        body = f"{c.text}\n{c.secondary}" if c.secondary else c.text
        blocks.append(f"{fmt_vtt_time(c.start_sec)} --> {fmt_vtt_time(c.end_sec)}\n{body}")
    return "\n\n".join(blocks) + "\n"


def export_ass(
    cues: list[SubtitleCue],
    width: int = 1080,
    height: int = 1920,
    font_name: str = "Segoe UI Semibold",
) -> str:
    """Export styled ASS subtitle file optimized for 9:16 Shorts/TikTok or 16:9 YouTube FFmpeg burn-in."""
    is_vertical = height >= width
    font_size = 54 if is_vertical else 46
    margin_v = 260 if is_vertical else 68
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{font_name},{font_size},&H00FFFFFF,&H000000FF,&H00120E0A,&H70000000,1,0,0,0,100,100,0.4,0,1,3.0,1.8,2,48,48,{margin_v},1
Style: SubOrig,{font_name},{int(font_size * 0.68)},&H2266BDF2,&H000000FF,&H00120E0A,&H70000000,0,0,0,0,100,100,0.4,0,1,2.0,1.2,2,48,48,{margin_v - 54},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header.strip()]
    for c in cues:
        t0 = fmt_ass_time(c.start_sec)
        t1 = fmt_ass_time(c.end_sec)
        main_txt = c.text.replace("\n", r"\N")
        lines.append(f"Dialogue: 1,{t0},{t1},Main,,0,0,0,,{main_txt}")
        if c.secondary:
            sec_txt = c.secondary.replace("\n", r"\N")
            lines.append(f"Dialogue: 0,{t0},{t1},SubOrig,,0,0,0,,{sec_txt}")
    return "\n".join(lines) + "\n"


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="subflow-qc",
        description="Netflix CPS subtitle quality checker, auto-wrapper, and 9:16/16:9 ASS exporter.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_check = sub.add_parser("check", help="Analyze an SRT/VTT file for Netflix CPS & line-length issues")
    p_check.add_argument("input", type=Path, help="Input .srt or .vtt file")
    p_check.add_argument("--lang", default="English", help="Language profile (English, Chinese, Japanese, Korean, Spanish...)")
    p_check.add_argument("--json", action="store_true", help="Emit JSON report")
    p_check.add_argument("--strict", action="store_true", help="Exit with code 1 if any QC warnings exist")

    p_fix = sub.add_parser("fix", help="Auto-wrap long lines and pad brief durations into a clean SRT/VTT")
    p_fix.add_argument("input", type=Path, help="Input .srt or .vtt file")
    p_fix.add_argument("-o", "--output", type=Path, required=True, help="Output .srt or .vtt path")
    p_fix.add_argument("--lang", default="English", help="Language profile")

    p_ass = sub.add_parser("export-ass", help="Export FFmpeg-ready styled .ass subtitles for 9:16 Shorts/TikTok or 16:9 YouTube")
    p_ass.add_argument("input", type=Path, help="Input .srt or .vtt file")
    p_ass.add_argument("-o", "--output", type=Path, required=True, help="Output .ass file")
    p_ass.add_argument("--preset", choices=["vertical", "landscape"], default="vertical", help="9:16 vertical (1080x1920) or 16:9 landscape (1920x1080)")
    p_ass.add_argument("--lang", default="English", help="Language profile for auto-wrapping before export")
    p_ass.add_argument("--fix", action="store_true", help="Auto-wrap and pad brief cues before export")
    p_ass.add_argument("--font", default="Segoe UI Semibold", help="ASS font family")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    raw = args.input.read_text(encoding="utf-8-sig")
    cues = parse_subtitles(raw)

    if args.cmd == "check":
        report = analyze_qc(cues, lang=args.lang)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(f"SubFlow QC Report — {args.input.name} ({report['language']})")
            print(f"  Score: {report['qc_score']}/100 | Cues: {report['total_cues']} | Flagged: {report['cues_with_warnings']}")
            print(f"  Limits: <= {report['max_cps_limit']} CPS, <= {report['max_line_chars']} chars/line")
            for item in report["flagged_cues"]:
                print(f"  [#{item['index']:03d} | {item['cps']} CPS] {'; '.join(item['warnings'])}")
                print(f"         {item['text'].replace(chr(10), ' / ')}")
        return 1 if (args.strict and report["cues_with_warnings"] > 0) else 0

    if args.cmd == "fix":
        auto_fix_cues(cues, lang=args.lang)
        report = analyze_qc(cues, lang=args.lang)
        out_txt = export_vtt(cues) if args.output.suffix.lower() == ".vtt" else export_srt(cues)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(out_txt, encoding="utf-8")
        print(f"Saved fixed subtitles to {args.output} (QC score: {report['qc_score']}/100, warnings: {report['cues_with_warnings']})")
        return 0

    if args.cmd == "export-ass":
        if args.fix:
            auto_fix_cues(cues, lang=args.lang)
        w, h = (1080, 1920) if args.preset == "vertical" else (1920, 1080)
        ass_txt = export_ass(cues, width=w, height=h, font_name=args.font)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(ass_txt, encoding="utf-8")
        print(f"Exported {args.preset} ({w}x{h}) ASS to {args.output} ({len(cues)} cues)")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
