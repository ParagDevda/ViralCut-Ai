from __future__ import annotations

import re
from pathlib import Path
from typing import Any


def _stamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, rem = divmod(milliseconds, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    whole_seconds, millis = divmod(rem, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"


def make_caption_cues(words: list[dict[str, Any]], start: float, end: float, max_words: int = 5) -> list[dict[str, Any]]:
    selected = [w for w in words if float(w["end"]) > start and float(w["start"]) < end]
    cues: list[dict[str, Any]] = []
    group: list[dict[str, Any]] = []
    for word in selected:
        clipped = dict(word)
        clipped["start"] = max(start, float(word["start"])) - start
        clipped["end"] = min(end, float(word["end"])) - start
        if group and (len(group) >= max_words or clipped["start"] - group[-1]["end"] > 0.65):
            cues.append(_cue(group))
            group = []
        group.append(clipped)
        token = str(word["word"])
        if re.search(r"[.!?][\"')\]]?$", token.strip()) and len(group) >= 2:
            cues.append(_cue(group))
            group = []
    if group:
        cues.append(_cue(group))
    return cues


def _cue(words: list[dict[str, Any]]) -> dict[str, Any]:
    text = "".join(
        str(w["word"]) if str(w["word"]).startswith((" ", ".", ",", "!", "?", ":", ";", "'")) else " " + str(w["word"])
        for w in words
    ).strip()
    return {"start": words[0]["start"], "end": max(words[-1]["end"], words[0]["start"] + 0.08), "text": text}


def write_srt(cues: list[dict[str, Any]], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    content = "\n\n".join(
        f"{index}\n{_stamp(cue['start'])} --> {_stamp(cue['end'])}\n{cue['text']}"
        for index, cue in enumerate(cues, start=1)
    )
    target.write_text(content + ("\n" if content else ""), encoding="utf-8-sig")
    return target
