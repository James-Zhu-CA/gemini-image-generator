# Gemini Image API Notes

## Primary docs

- https://ai.google.dev/gemini-api/docs/image-generation

## Models used by this skill

- Quick image generation: `gemini-2.5-flash-image`
- Final/high quality image generation: `gemini-3-pro-image-preview`

## Operational notes

- This skill calls Gemini REST API endpoint:
  - `POST /v1beta/models/{model}:generateContent`
- Request contains text prompt and optional input images (inline base64).
- Response can contain text parts and inline image data parts.
- Save every returned inline image part as PNG.

## Reliability guidance

- Always check API key env (`GEMINI_API_KEY` or `GOOGLE_API_KEY`) before request.
- Do not commit or hardcode API keys in repository code.
- Handle common errors clearly:
  - 400: invalid prompt/payload
  - 403: auth or quota permissions
  - 429: rate limit
  - 5xx: transient server issue
- Keep prompt deterministic for ads: include audience, scenario, composition, and output ratio.

## Text-safe default policy

- Text-safe is enabled by default in this skill.
- The generator prepends text-legibility constraints before user prompt.
- Disable only on explicit user request with `--no-text-safe`.

## Chinese on-image copy policy

- Use strict two-step processing for all generated ad images:
  - generate base image with strict no-text instruction
  - overlay Chinese copy locally using Pillow
- Enforce single-script Chinese copy in each image:
  - Traditional Chinese (`zh-Hant`) for Hong Kong/Taiwan/Macau/Cantonese-oriented audience
  - Simplified Chinese (`zh-Hans`) for Mainland/Mandarin-oriented audience
  - never mix Simplified and Traditional in the same creative
- This avoids model-side Chinese garbling, overflow, and unstable CTA placement.
