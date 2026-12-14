# SubFlow Subtitle QC (`subflow-qc`)

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](#installation)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Try Hosted Studio](https://img.shields.io/badge/Web%20App-SubFlow%20Studio-6d5dfc.svg)](https://subflow-studio.onrender.com/)

**Zero-dependency Python CLI & library for Netflix-grade subtitle reading-speed (CPS) quality checks, smart 2-line auto-wrapping (English + CJK punctuation-aware), brief-cue padding, and 9:16 TikTok/Shorts / 16:9 YouTube `.ass` export for FFmpeg burn-in.**

Built for short-drama localization teams, YouTube Shorts / TikTok editors, and automated video pipelines.

---

## Why `subflow-qc`?

Most auto-generated `.srt` files from Whisper or cloud transcribers break viewer retention on mobile:
- Single 70-character lines that wrap awkwardly across 3–4 rows on vertical 9:16 screens.
- Ultra-fast `25+ CPS` flashes viewers physically cannot read.
- Overlapping cues or `<0.5s` blips that flicker in FFmpeg burn-in.

`subflow-qc` catches and fixes these automatically in milliseconds — with **zero third-party packages**.

---

## Quick Start

### Installation
```bash
git clone https://github.com/Liux1663/subflow-subtitle-qc.git
cd subflow-subtitle-qc
pip install -e .
```
Or run `python subflow_qc.py` directly with zero installation.

### 1. Run Netflix / Broadcast CPS Quality Check
```bash
subflow-qc check examples/sample_short_drama.srt --lang English
```
Example output:
```text
SubFlow QC Report — sample_short_drama.srt (English)
  Score: 25/100 | Cues: 4 | Flagged: 3
  Limits: <= 20.0 CPS, <= 42 chars/line
  [#001 | 9.1 CPS] Too brief (0.55s < 0.70s)
  [#002 | 25.0 CPS] Fast reading speed (25.0 CPS > 20.0); Long line (80 chars > 42)
  [#003 | 17.7 CPS] Long line (53 chars > 42)
```
Use `--json --strict` inside CI/CD pipelines to fail builds when subtitles breach CPS limits.

### 2. Auto-Fix Wrapping & Brief Durations
```bash
subflow-qc fix examples/sample_short_drama.srt -o fixed.srt --lang English
```
Supports both **Latin languages** (`<= 20 CPS`, `<= 42 chars/line`) and **CJK** (`Chinese`, `Japanese`, `Korean` — `<= 9 CPS`, `<= 18 chars/line`, splitting cleanly on `，。！？、；：`).

### 3. Export 9:16 Vertical (TikTok / Shorts) or 16:9 ASS for FFmpeg
```bash
subflow-qc export-ass examples/sample_short_drama.srt -o vertical.ass --preset vertical --fix
ffmpeg -i input.mp4 -vf "ass=vertical.ass" -c:a copy output_subbed.mp4
```

---

## Hosted Web Studio & AI Batch Localization

Want **visual 9:16 / 16:9 live subtitle preview**, **context-aware AI multi-language translation** (English, Spanish, Japanese, Korean, French, German) with locked character glossaries, and **one-click bilingual SRT/VTT/ASS export** without touching the command line?

- **Free Web App**: [**SubFlow Studio**](https://subflow-studio.onrender.com/) — try CPS QC & interactive localization right in your browser.
- **Creator Pro (`$15/mo`)**: [**Upgrade via Creem.io**](https://www.creem.io/product/prod_1nnNKIrsXaFCWvrG2E4fAG) — unlimited cues (full 2-hour movies & courses), batch AI localization, bilingual vertical ASS presets & priority support.

---

## More Creator & Automation Tools by PulseData Labs

Browse the full official [**PulseData Labs Storefront**](https://www.creem.io/stores/pulsedata-labs):
- [**SubFlow Studio Creator Pro ($15/mo)**](https://www.creem.io/product/prod_1nnNKIrsXaFCWvrG2E4fAG) — AI subtitle localization + Netflix CPS QC SaaS.
- [**PulseData Production n8n Automation Vault ($39)**](https://www.creem.io/product/prod_NSdcURLOblF82z06rdLwE) — 4 zero-scraper n8n workflows (CISA KEV alerts, SEC Form 4 tracker, FDA recall guard, Shopify spy).
- [**US Official Compliance & Stock Market CSV Bundle ($79)**](https://www.creem.io/product/prod_1MUwG2ighoB02LIPmw9ZQd) — 13,659 clean rows across CISA KEV, FDA Class I recalls & SEC tickers.
- [**PulseLLM AI SEO Pro for WordPress ($39)**](https://www.creem.io/product/prod_43ENkIJwGGhbmg4fEzKor7) — Automated `/llms-full.txt` & Markdown mirrors for ChatGPT Search / Perplexity.

---

## License

MIT © [PulseData Labs](https://www.creem.io/stores/pulsedata-labs)
