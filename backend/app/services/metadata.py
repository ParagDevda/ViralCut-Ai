from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .selection import STOP_WORDS

CATEGORY_TAGS = {
    "Motivation and self-improvement": ["motivation", "mindset", "selfimprovement"],
    "Podcasts and interviews": ["podcast", "interview", "conversation"],
    "Business and finance": ["business", "finance", "entrepreneurship"],
    "Technology and AI": ["technology", "AI", "innovation"],
    "Education and tutorials": ["learning", "education", "howto"],
    "Entertainment": ["entertainment", "storytime", "funny"],
    "General conversations": ["conversation", "insights", "clips"],
}


def _topic(text: str) -> str:
    words = [w for w in re.findall(r"[\w']+", text.lower()) if len(w) > 3 and w not in STOP_WORDS]
    common = [word for word, _ in Counter(words).most_common(3)]
    if not common:
        return "this idea"
    return " ".join(word.capitalize() for word in common[:2])


def build_metadata(candidate: dict[str, Any], category: str, platform: str) -> dict[str, Any]:
    text = candidate["text"].strip()
    topic = _topic(text)
    clean = re.sub(r"\s+", " ", text).strip(" .!?\"'")
    quote_title = clean[:64].rstrip(" ,;:-")
    if len(clean) > 64:
        quote_title = quote_title.rsplit(" ", 1)[0] + "…"
    titles = [quote_title, f"What to know about {topic}", f"A useful perspective on {topic}"]
    titles = list(dict.fromkeys(title for title in titles if title))[:3]
    if len(titles) < 3:
        titles.extend([f"A moment about {topic}"] * (3 - len(titles)))
    hashtags = list(dict.fromkeys([*CATEGORY_TAGS.get(category, CATEGORY_TAGS["General conversations"]), *[w for w in re.findall(r"[A-Za-z0-9]+", topic.lower()) if len(w) > 3]]))
    return {
        "title_options": titles,
        "recommended_title": titles[0],
        "description": f"A {candidate['duration']:.0f}-second excerpt about {topic.lower()} from a {category.lower()} video. Review the original context before publishing.",
        "hashtags": ["#" + re.sub(r"[^A-Za-z0-9]", "", tag) for tag in hashtags[:8]],
        "hook": candidate.get("hook", ""),
        "start_seconds": candidate["start"],
        "end_seconds": candidate["end"],
        "category": category,
        "target_platform": platform,
    }
