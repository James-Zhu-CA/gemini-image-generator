#!/usr/bin/env python3
import argparse
import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


MODE_TO_MODEL = {
    "quick": "gemini-2.5-flash-image",
    "final": "gemini-3-pro-image-preview",
}

TEXT_SAFE_PREFIX = (
    "You are generating a production-ready marketing image. "
    "If text appears in the image, keep it readable, correctly spelled, high contrast, "
    "not clipped, and not gibberish. Use minimal on-image text and clean hierarchy. "
)


def infer_chinese_script(target_audience: str) -> str:
    txt = (target_audience or "").lower()
    hant_markers = [
        "hong kong",
        "taiwan",
        "macau",
        "cantonese",
        "traditional",
        "香港",
        "台灣",
        "澳门",
        "澳門",
        "粵語",
        "粤语",
        "繁體",
        "繁体",
    ]
    hans_markers = [
        "mainland",
        "mandarin",
        "simplified",
        "中国大陆",
        "中國大陸",
        "内地",
        "內地",
        "普通话",
        "普通話",
        "简体",
        "簡體",
    ]
    hant_score = sum(1 for x in hant_markers if x in txt)
    hans_score = sum(1 for x in hans_markers if x in txt)
    if hant_score > hans_score:
        return "zh-Hant"
    return "zh-Hans"


def build_chinese_copy_policy(target_audience: str, copy_script: str) -> tuple[str, str]:
    script = copy_script
    if script == "auto":
        script = infer_chinese_script(target_audience)
    script_label = "Traditional Chinese (繁體中文)" if script == "zh-Hant" else "Simplified Chinese (简体中文)"
    audience_text = target_audience.strip() if target_audience.strip() else "Not provided"
    policy = (
        f"Target audience reference: {audience_text}. "
        "If any on-image copy or UI text is added, default language must be Chinese. "
        f"Use {script_label} only. "
        "Do not mix Simplified and Traditional Chinese in the same image."
    )
    return script, policy


def call_gemini(api_key: str, model: str, prompt: str, timeout: int, aspect_ratio: str) -> dict:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["TEXT", "IMAGE"],
            "imageConfig": {"aspectRatio": aspect_ratio},
        },
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Gemini API HTTP {e.code}: {raw}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"Gemini API network error: {e}")


def collect_images(response: dict) -> list[bytes]:
    images = []
    for cand in response.get("candidates", []):
        content = cand.get("content", {})
        for part in content.get("parts", []):
            data = None
            if "inlineData" in part:
                data = part["inlineData"].get("data")
            elif "inline_data" in part:
                data = part["inline_data"].get("data")
            if data:
                images.append(base64.b64decode(data))
    return images


def run_generate_base(
    mode: str,
    prompt: str,
    aspect_ratio: str,
    outdir: Path,
    basename: str,
    api_key: str,
    target_audience: str,
    copy_script: str,
    timeout: int,
    no_text_safe: bool,
) -> dict:
    model = MODE_TO_MODEL[mode]
    chosen_script, copy_policy = build_chinese_copy_policy(target_audience, copy_script)
    base_prompt = (
        f"{prompt.strip()} "
        "画面中禁止任何文字、字母、数字、logo、水印。"
    )

    final_prompt = base_prompt
    if not no_text_safe:
        final_prompt = (
            f"{TEXT_SAFE_PREFIX} Output ratio hint: {aspect_ratio}. "
            f"{copy_policy} "
            f"User request: {base_prompt}"
        )

    started = time.time()
    response = call_gemini(
        api_key=api_key,
        model=model,
        prompt=final_prompt,
        timeout=timeout,
        aspect_ratio=aspect_ratio,
    )
    elapsed_ms = int((time.time() - started) * 1000)

    images = collect_images(response)
    if not images:
        raise RuntimeError("Gemini returned no image data")

    base_path = outdir / f"{basename}_bg_01.png"
    base_path.write_bytes(images[0])

    return {
        "ok": True,
        "mode": mode,
        "model": model,
        "text_safe": not no_text_safe,
        "prompt": prompt,
        "final_prompt": final_prompt,
        "target_audience": target_audience,
        "copy_script": chosen_script,
        "output_files": [str(base_path)],
        "elapsed_ms": elapsed_ms,
    }


def fit_font_single_line(draw: ImageDraw.ImageDraw, text: str, font_path: str, max_width: int, start_size: int, min_size: int) -> ImageFont.FreeTypeFont:
    size = start_size
    while size >= min_size:
        font = ImageFont.truetype(font_path, size)
        box = draw.textbbox((0, 0), text, font=font)
        if (box[2] - box[0]) <= max_width:
            return font
        size -= 1
    return ImageFont.truetype(font_path, min_size)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int, max_lines: int) -> list[str]:
    text = text.strip()
    if not text:
        return []
    lines = []
    cur = ""
    for ch in text:
        candidate = cur + ch
        box = draw.textbbox((0, 0), candidate, font=font)
        if (box[2] - box[0]) <= max_width:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            cur = ch
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines and ''.join(lines) != text:
        lines[-1] = lines[-1].rstrip() + "…"
    return lines


def overlay_tc_copy(src: Path, out: Path, main_text: str, sub_text: str, cta_text: str, font_path: str) -> None:
    img = Image.open(src).convert("RGBA")
    w, h = img.size

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    safe_x = int(w * 0.07)
    safe_bottom = int(h * 0.06)
    panel_h = int(h * 0.34)
    panel_y1 = h - safe_bottom
    panel_y0 = panel_y1 - panel_h
    radius = int(w * 0.045)

    draw.rounded_rectangle((safe_x, panel_y0, w - safe_x, panel_y1), radius=radius, fill=(10, 36, 74, 196))

    text_max_w = (w - safe_x * 2) - int(w * 0.10)
    text_x = safe_x + int(w * 0.05)
    text_y = panel_y0 + int(panel_h * 0.16)

    main_font = fit_font_single_line(draw, main_text, font_path, text_max_w, int(h * 0.062), 22)
    main_lines = wrap_text(draw, main_text, main_font, text_max_w, 2)

    sub_font = fit_font_single_line(draw, sub_text, font_path, text_max_w, int(h * 0.036), 16)
    sub_lines = wrap_text(draw, sub_text, sub_font, text_max_w, 2)

    y = text_y
    for line in main_lines:
        draw.text((text_x, y), line, font=main_font, fill=(255, 255, 255, 255))
        line_h = draw.textbbox((0, 0), line, font=main_font)[3]
        y += line_h + int(h * 0.008)

    y += int(h * 0.010)
    for line in sub_lines:
        draw.text((text_x, y), line, font=sub_font, fill=(220, 238, 255, 255))
        line_h = draw.textbbox((0, 0), line, font=sub_font)[3]
        y += line_h + int(h * 0.006)

    btn_font = ImageFont.truetype(font_path, int(h * 0.034))
    bb = draw.textbbox((0, 0), cta_text, font=btn_font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]

    btn_w = max(int(w * 0.34), tw + int(w * 0.10))
    btn_h = max(int(h * 0.070), th + int(h * 0.030))
    btn_x0 = (w - btn_w) // 2
    btn_y1 = panel_y1 - int(panel_h * 0.10)
    btn_y0 = btn_y1 - btn_h

    min_btn_y0 = y + int(h * 0.04)
    if btn_y0 < min_btn_y0:
        btn_y0 = min_btn_y0
        btn_y1 = btn_y0 + btn_h

    max_btn_y1 = panel_y1 - int(h * 0.03)
    if btn_y1 > max_btn_y1:
        btn_y1 = max_btn_y1
        btn_y0 = btn_y1 - btn_h

    draw.rounded_rectangle((btn_x0, btn_y0, btn_x0 + btn_w, btn_y1), radius=int(btn_h * 0.48), fill=(255, 255, 255, 248))
    tx = btn_x0 + (btn_w - tw) // 2
    ty = btn_y0 + (btn_h - th) // 2 - 1
    draw.text((tx, ty), cta_text, font=btn_font, fill=(18, 72, 138, 255))

    final = Image.alpha_composite(img, overlay).convert("RGB")
    final.save(out, "PNG")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate ad image with strict 2-step pipeline: no-text base + local Chinese overlay")
    parser.add_argument("--mode", choices=["quick", "final"], default="quick")
    parser.add_argument("--prompt", required=True, help="Visual prompt for base image")
    parser.add_argument("--aspect-ratio", default="9:16")
    parser.add_argument("--main", required=True, help="Chinese main headline")
    parser.add_argument("--sub", required=True, help="Chinese sub headline")
    parser.add_argument("--cta", default="立即了解", help="Chinese CTA")
    parser.add_argument("--font", default="/System/Library/Fonts/STHeiti Medium.ttc")
    parser.add_argument("--outdir", default="/tmp/gemini-images")
    parser.add_argument("--basename", default="tc-ad")
    parser.add_argument("--api-key", default="")
    parser.add_argument("--target-audience", default="", help="Target audience/persona summary to guide base image generation")
    parser.add_argument(
        "--copy-script",
        choices=["auto", "zh-Hans", "zh-Hant"],
        default="auto",
        help="Chinese script policy for on-image text: auto, zh-Hans, or zh-Hant",
    )
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--no-text-safe", action="store_true", help="Disable default text-safe prompt wrapper")
    args = parser.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    api_key = args.api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("Missing API key. Set --api-key or GEMINI_API_KEY or GOOGLE_API_KEY.")

    base = run_generate_base(
        mode=args.mode,
        prompt=args.prompt,
        aspect_ratio=args.aspect_ratio,
        outdir=outdir,
        basename=args.basename,
        api_key=api_key,
        target_audience=args.target_audience,
        copy_script=args.copy_script,
        timeout=args.timeout,
        no_text_safe=args.no_text_safe,
    )

    base_img = Path(base["output_files"][0])
    final_img = outdir / f"{args.basename}_tc_01.png"

    overlay_tc_copy(
        src=base_img,
        out=final_img,
        main_text=args.main,
        sub_text=args.sub,
        cta_text=args.cta,
        font_path=args.font,
    )

    result = {
        "ok": True,
        "mode": args.mode,
        "model": base["model"],
        "base_image": str(base_img),
        "final_image": str(final_img),
        "aspect_ratio": args.aspect_ratio,
        "target_audience": args.target_audience,
        "copy_script": base["copy_script"],
        "copy": {"main": args.main, "sub": args.sub, "cta": args.cta},
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
