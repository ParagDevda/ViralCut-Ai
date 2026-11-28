from __future__ import annotations

import re
from collections import Counter
from typing import Any

STOP_WORDS = set("a an the and or but if so because as at by for from in into of on to with is are was were be been being it this that these those i you we they he she them my your our their what when where why how who which do did does not no yes can could should would will just very really about have has had its than then also there here".split())
HOOK_WORDS = {"why", "how", "what", "never", "always", "secret", "mistake", "truth", "because", "imagine", "actually", "remember", "lesson"}
VALUE_WORDS = {"learn", "lesson", "because", "result", "reason", "important", "difference", "example", "first", "step", "change", "understand", "realize", "mistake", "success", "fail", "solution", "research"}
EMOTION_WORDS = {"love", "hate", "fear", "excited", "surprised", "worried", "amazing", "terrible", "incredible", "hard", "beautiful", "fail", "win", "proud", "angry", "funny"}


def _sentences(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    sentences: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    for word in words:
        if current and float(word["start"]) - float(current[-1]["end"]) > 1.8:
            sentences.append(current)
            current = []
        current.append(word)
        if re.search(r"[.!?][\"')\]]?$", str(word.get("word", "")).strip()):
            sentences.append(current)
            current = []
    if current:
        sentences.append(current)
    return [s for s in sentences if s]


def _text(words: list[dict[str, Any]]) -> str:
    return "".join(
        str(w["word"]) if str(w["word"]).startswith((" ", ".", ",", "!", "?", ":", ";", "'")) else " " + str(w["word"])
        for w in words
    ).strip()


def _components(text: str, duration: float, complete: bool, category: str) -> dict[str, float]:
    tokens = re.findall(r"[\w']+", text.lower())
    if not tokens:
        return {key: 1.0 for key in ("hook", "relevance", "information", "emotion", "standalone", "story", "ending")}
    content = [token for token in tokens if token not in STOP_WORDS and len(token) > 2]
    unique_ratio = len(set(content)) / max(1, len(content))
    hook = 7.0 if tokens[0] in HOOK_WORDS or text.rstrip().endswith("?") else 5.4
    hook += 0.8 if any(phrase in text.lower() for phrase in ("you need to", "here's why", "the reason", "one thing")) else 0
    category_terms = {
        "Motivation and self-improvement": {"goal", "habit", "focus", "mindset", "life", "success", "growth", "work"},
        "Podcasts and interviews": {"think", "experience", "story", "question", "answer", "learn"},
        "Business and finance": {"business", "money", "market", "company", "customer", "revenue", "profit", "invest"},
        "Technology and AI": {"technology", "software", "data", "model", "computer", "ai", "system", "code"},
        "Education and tutorials": {"learn", "first", "step", "example", "explain", "because", "method"},
        "Entertainment": {"funny", "story", "game", "music", "movie", "laugh", "character"},
        "General conversations": set(),
    }.get(category, set())
    relevance = min(9.0, 5.0 + 4.0 * sum(token in category_terms for token in content) / max(1, len(content)))
    information = min(9.5, 4.5 + unique_ratio * 2.5 + min(2.0, sum(token in VALUE_WORDS for token in tokens) * 0.35) + (0.5 if re.search(r"\d", text) else 0))
    emotion = min(9.0, 4.5 + min(4.0, sum(token in EMOTION_WORDS for token in tokens) * 0.7))
    start_tokens = set(tokens[:6])
    standalone = 8.0 - (1.6 if start_tokens.intersection({"he", "she", "they", "it", "this", "that", "because", "but"}) else 0)
    story = 7.5 if complete else 5.5
    ending = 7.5 if complete and text.rstrip().endswith((".", "!", "?", '"')) else 5.2
    if duration < 20 or duration > 90:
        ending -= 1
    return {"hook": hook, "relevance": relevance, "information": information, "emotion": emotion, "standalone": standalone, "story": story, "ending": ending}


def select_candidates(
    words: list[dict[str, Any]], category: str, clip_count: int, min_duration: int, max_duration: int
) -> list[dict[str, Any]]:
    sentences = _sentences(words)
    candidates: list[dict[str, Any]] = []
    for start_index in range(len(sentences)):
        window: list[dict[str, Any]] = []
        for end_index in range(start_index, len(sentences)):
            window.extend(sentences[end_index])
            duration = float(window[-1]["end"]) - float(window[0]["start"])
            if duration > max_duration:
                break
            if duration < min_duration:
                continue
            text = _text(window)
            complete = bool(re.search(r"[.!?][\"')\]]?$", text))
            components = _components(text, duration, complete, category)
            weights = {"hook": .18, "relevance": .15, "information": .16, "emotion": .10, "standalone": .14, "story": .15, "ending": .12}
            score = round(sum(components[key] * weights[key] for key in weights), 1)
            candidates.append({
                "start": float(window[0]["start"]), "end": float(window[-1]["end"]),
                "duration": round(duration, 2), "text": text, "score": score,
                "score_breakdown": {k: round(v, 1) for k, v in components.items()},
                "hook": text[:120],
            })
    candidates.sort(key=lambda item: (item["score"], item["duration"]), reverse=True)
    selected: list[dict[str, Any]] = []
    for candidate in candidates:
        overlap = any(
            min(candidate["end"], other["end"]) - max(candidate["start"], other["start"])
            > 0.35 * min(candidate["duration"], other["duration"])
            for other in selected
        )
        if overlap:
            continue
        selected.append(candidate)
        if len(selected) >= clip_count:
            break
    return sorted(selected, key=lambda item: item["start"])
