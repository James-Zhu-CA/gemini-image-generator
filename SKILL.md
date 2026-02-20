---
name: gemini-image-generator
description: Generate ad images with Gemini using a strict two-step pipeline only: no-text base image first, then local Chinese text overlay. Use when the user asks for image generation, ad creatives, social covers, or visual mockups, and extract prompt from current/recent context before generation.
---

# Gemini Image Generator

## Overview

Generate Gemini images in two quality modes with a strict two-step flow. Default to `text-safe` behavior and Chinese-script consistency rules.

## Mode Mapping

- `请快速生成` -> `quick` mode -> `gemini-2.5-flash-image`
- `生成最终图片` -> `final` mode -> `gemini-3-pro-image-preview`
- If user requests image generation without trigger phrase, default to `quick` mode and mention how to switch to final mode.

## Workflow

1. Detect mode from trigger phrase.
2. Extract prompt from current user message; if needed, backfill from recent context.
3. If prompt is still missing or too vague, ask the user for:
- subject
- style
- usage goal
- aspect ratio
- whether on-image text is needed
4. Always use the fixed two-step pipeline:
- Step A: generate no-text base image
- Step B: overlay Chinese text locally with adaptive layout
5. Enforce Chinese copy policy:
- default on-image copy language is Chinese
- choose script by target audience (`auto`) or explicit `--copy-script`
- never mix Simplified and Traditional Chinese in one image
6. Return output file paths and a short generation summary.

## Prompt Extraction Rules

- Use `scripts/prompt_from_context.py` when prompt is not explicit.
- Strip command phrases such as `请快速生成` and `生成最终图片` before extraction.
- Prefer the latest concrete visual description over old context.
- If extracted prompt length is too short or generic, ask user follow-up questions instead of guessing.

## Text-Safe Rules (Default On)

- Keep `text-safe` enabled by default for all runs.
- Use `--no-text-safe` only when user explicitly wants pure visual art without text constraints.
- Under text-safe mode, enforce: high contrast text area, no clipped text, no gibberish, and minimal text density.

## Scripts

### `scripts/prompt_from_context.py`

Extract a usable prompt candidate from current message and optional history text.

Example:

```bash
python3 scripts/prompt_from_context.py \
  --message "请快速生成 香港用户在温哥华街头用手机收验证码的广告图" \
  --history-file /tmp/chat.txt
```

### `scripts/generate_tc_ad_image.py`

Generate ad image with strict two-step processing:
- generate no-text base image first
- overlay Chinese copy locally to avoid gibberish and overflow

Example:

```bash
python3 scripts/generate_tc_ad_image.py \
  --mode quick \
  --prompt "雙城概念圖：香港天際線 + 加拿大城市背景，主角用同一手機通話，清爽藍白品牌感" \
  --aspect-ratio 9:16 \
  --target-audience "加拿大華語家庭，偏好粵語內容" \
  --copy-script auto \
  --main "一機多號，跨境不斷線" \
  --sub "香港號碼＋加拿大生活" \
  --cta "立即了解" \
  --outdir /tmp/gemini-images \
  --basename hk_ca_dualcity
```

## Output Contract

- Save images as PNG in the selected output directory.
- Print a machine-readable JSON summary to stdout.

## Environment

- Read API key in this order: `--api-key` > `GEMINI_API_KEY` > `GOOGLE_API_KEY`.
- No built-in fallback key is used.

## References

- `references/api-notes.md`
