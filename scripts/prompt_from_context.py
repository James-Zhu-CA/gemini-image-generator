#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path

TRIGGERS = [
    "请快速生成",
    "生成最终图片",
    "请用gemini",
    "please quickly generate",
    "generate final image",
]


def clean_text(text: str) -> str:
    out = text.strip()
    for t in TRIGGERS:
        out = out.replace(t, " ")
    out = re.sub(r"\s+", " ", out).strip(" ，,。.!！？?;；")
    return out.strip()


def likely_useful(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if len(s) < 12:
        return False
    low = s.lower()
    blacklist = ["ok", "thanks", "收到", "好的", "继续", "请修改", "可以"]
    if low in blacklist:
        return False
    return True


def extract_prompt(message: str, history_text: str) -> str:
    current = clean_text(message or "")
    if likely_useful(current):
        return current

    lines = [clean_text(x) for x in history_text.splitlines()]
    for line in reversed(lines):
        if likely_useful(line):
            return line
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract image prompt from message and history text")
    parser.add_argument("--message", default="", help="Current user message")
    parser.add_argument("--history-file", default="", help="Optional file with recent chat text")
    parser.add_argument("--min-len", type=int, default=12, help="Minimum extracted prompt length")
    args = parser.parse_args()

    history_text = ""
    if args.history_file:
        p = Path(args.history_file)
        if p.exists():
            history_text = p.read_text(encoding="utf-8", errors="ignore")

    prompt = extract_prompt(args.message, history_text)
    has_prompt = bool(prompt and len(prompt) >= args.min_len)

    result = {
        "prompt": prompt,
        "has_prompt": has_prompt,
        "needs_user_input": not has_prompt,
        "missing_fields_hint": [
            "subject",
            "style",
            "usage",
            "aspect_ratio",
            "text_needed",
        ] if not has_prompt else [],
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
