"""Prepare a local request for ChatGPT Sound. No network or billing."""
import json, sys, math
from pathlib import Path

def prepare(data):
    if data.get("duration") != 30 or data.get("language") != "ko":
        raise ValueError("Expected 30s ko")
    lines = data["transcript"]
    if not isinstance(lines, list) or not lines:
        raise ValueError("Empty script")
    prev = 0
    for line in lines:
        a, b = line["start"], line["end"]
        if not all(type(n) in (int,float) and math.isfinite(n) for n in [a,b]) or not prev <= a < b <= 30:
            raise ValueError("Invalid timing")
        if set(line) != {"text","start","end"} or not line["text"].strip():
            raise ValueError("Invalid text")
        prev = b
    return dict(seconds=30,caption=dict(description=DEFAULT,language="ko"),
                transcript_mode="transcript",transcript=lines,caption_only_speech=True)

DEFAULT = 'A native Korean female product designer from Seoul, clear precise fluent pronunciation. Warm confident and conversational product walkthrough. Spoken brand name at end, never sung. Dry professional mic. Only voice, no music.'
if __name__ == "__main__":
    request = prepare(json.loads(Path(sys.argv[1]).read_text("utf-8-sig")))
    with Path(sys.argv[2]).open("x", encoding="utf-8") as f:
        json.dump(request, f, ensure_ascii=False, indent=2)
