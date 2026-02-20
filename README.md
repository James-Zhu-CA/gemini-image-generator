# gemini-image-generator

Generate ad images with Gemini using a strict two-step pipeline:

1. Generate a no-text base image.
2. Overlay Chinese copy locally with Pillow for stable readability and layout.

## Features

- Two quality modes:
  - `quick` -> `gemini-2.5-flash-image`
  - `final` -> `gemini-3-pro-image-preview`
- Script lock for Chinese copy:
  - `zh-Hant` (Traditional Chinese)
  - `zh-Hans` (Simplified Chinese)
  - `auto` (infer from audience text)
- Text-safe defaults to reduce clipping/gibberish.
- JSON output with generated file paths.

## Project Structure

```text
gemini-image-generator/
├── SKILL.md
├── agents/openai.yaml
├── references/api-notes.md
└── scripts/
    ├── prompt_from_context.py
    └── generate_tc_ad_image.py
```

## Requirements

- Python 3.10+
- Pillow

Install dependency:

```bash
pip install -r requirements.txt
```

## API Key

Provide Gemini API key via one of:

- `--api-key`
- `GEMINI_API_KEY`
- `GOOGLE_API_KEY`

Example:

```bash
export GEMINI_API_KEY="your_key_here"
```

## Usage

### 1) Extract prompt from context

```bash
python3 scripts/prompt_from_context.py \
  --message "请快速生成 香港用户在温哥华街头用手机收验证码的广告图" \
  --history-file /tmp/chat.txt
```

### 2) Generate image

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

The script prints JSON summary including `base_image` and `final_image`.

## Publish to GitHub

```bash
git init
git add .
git commit -m "Initial release: gemini-image-generator"
gh repo create gemini-image-generator --public --source=. --remote=origin --push
```

