"""Measure the candidate's own writing so style checks follow their voice, not a norm."""

from __future__ import annotations

import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import yaml

from docforge.ingest.extractors import compute_file_sha256, extract_to_markdown
from docforge.ingest.profile import FRONTMATTER_PATTERN
from docforge.validate.prose import iter_lines, sentences, words

VOICE_PATH = Path("resources") / "voice.md"
RULES_PATH = Path(__file__).with_name("style_rules.yaml")
MIN_WORDS = 300
TOP_WORDS = 30
TOP_PHRASES = 20
DASH = re.compile(r"(?<!\d)\s?[—–]\s?(?!\d)")


class VoiceError(ValueError):
    """The voice file cannot be produced; the message is meant for the end user."""


def load_rules() -> Dict[str, Any]:
    return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))


def rules_for(language: str) -> Dict[str, Any]:
    rules = load_rules()
    return rules["es" if language.lower().startswith("es") else "en"]


def triad_pattern(join: str) -> re.Pattern[str]:
    item = r"[\w-]+(?:\s[\w-]+){0,2}"
    return re.compile(rf"\b{item},\s{item},?\s{join}\s[\w-]+", re.IGNORECASE)


def count_dashes(text: str) -> int:
    return len(DASH.findall(text))


def measure(text: str, language: str) -> Dict[str, Any]:
    """Compute sentence rhythm, punctuation habits and recurring vocabulary."""
    rules = rules_for(language)
    blocks = [line.text for line in iter_lines(text) if line.kind in ("text", "bullet")]
    # Letters are often reused, and a repeated sentence should not count twice.
    unique = list(dict.fromkeys(s for block in blocks for s in sentences(block)))
    all_sentences = [s for s in unique if len(s.split()) >= 3]
    lengths = [len(s.split()) for s in all_sentences]
    prose = "\n".join(unique)
    total = len(prose.split())
    stop = set(rules["stopwords"])
    lowered = [word.lower() for word in words(prose)]
    content = Counter(word for word in lowered if len(word) >= 4 and word not in stop)
    phrases: Counter = Counter()
    for size in (2, 3):
        for index in range(len(lowered) - size + 1):
            gram = lowered[index:index + size]
            if gram[0] not in stop and gram[-1] not in stop:
                phrases[" ".join(gram)] += 1
    triads = sum(len(triad_pattern(rules["triad_join"]).findall(s)) for s in all_sentences)
    return {
        "words": total,
        "sentence_mean": round(statistics.fmean(lengths), 1) if lengths else 0.0,
        "sentence_stdev": round(statistics.pstdev(lengths), 1) if lengths else 0.0,
        "dashes_per_1000_words": round(1000 * count_dashes(prose) / total, 2) if total else 0.0,
        "triads_per_sentence": round(triads / len(lengths), 2) if lengths else 0.0,
        "frequent_words": [word for word, count in content.most_common(TOP_WORDS) if count >= 3],
        "frequent_phrases": [phrase for phrase, count in phrases.most_common(TOP_PHRASES) if count >= 2],
    }


def load_voice(root: Optional[Path], language: str) -> Optional[Dict[str, Any]]:
    """Return the measurements for this language, or None when there are none."""
    if root is None:
        return None
    path = root / VOICE_PATH
    if not path.is_file():
        return None
    match = FRONTMATTER_PATTERN.match(path.read_text(encoding="utf-8"))
    if match is None:
        return None
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("languages"), dict):
        return None
    return data["languages"].get(language.lower()[:2])


def _render(data: Dict[str, Any]) -> str:
    front = yaml.safe_dump(data, allow_unicode=True, sort_keys=True, width=1000)
    lines = [
        f"---\n{front}---\n",
        "# Voice\n",
        "Measured with `docforge voice` from texts written without AI. `docforge lint` calibrates "
        "its thresholds with these values, so edit the sources rather than this file.\n",
    ]
    for language, metrics in sorted(data["languages"].items()):
        lines.append(f"## {language}\n")
        lines.append(f"- Words measured: {metrics['words']}")
        lines.append(f"- Words per sentence: {metrics['sentence_mean']} (spread {metrics['sentence_stdev']})")
        lines.append(f"- Dashes per 1000 words: {metrics['dashes_per_1000_words']}")
        lines.append(f"- Lists of three per sentence: {metrics['triads_per_sentence']}")
        lines.append(f"- Frequent words: {', '.join(metrics['frequent_words']) or 'none'}")
        lines.append(f"- Frequent phrases: {', '.join(metrics['frequent_phrases']) or 'none'}\n")
    return "\n".join(lines)


def write_voice(root: Path, language: str, sources: Sequence[Path]) -> Tuple[Path, Dict[str, Any]]:
    """Measure the sources and store them under this language, keeping other languages."""
    code = language.strip().lower()[:2]
    if code not in ("es", "en"):
        raise VoiceError("Language must be 'es' or 'en'.")

    texts: List[str] = []
    recorded: Dict[str, str] = {}
    for source in sources:
        if not source.is_file():
            raise VoiceError(f"Source not found: {source}")
        try:
            texts.append(extract_to_markdown(source))
        except (OSError, ValueError) as error:
            raise VoiceError(f"Could not read {source}: {error}") from error
        recorded[source.name] = compute_file_sha256(source)

    metrics = measure("\n\n".join(texts), code)
    if metrics["words"] < MIN_WORDS:
        raise VoiceError(
            f"Only {metrics['words']} words of prose found; at least {MIN_WORDS} are needed "
            "for the measurements to mean anything. Add more of your own texts."
        )

    path = root / VOICE_PATH
    data: Dict[str, Any] = {"languages": {}, "sources": {}}
    if path.is_file():
        match = FRONTMATTER_PATTERN.match(path.read_text(encoding="utf-8"))
        existing = yaml.safe_load(match.group(1)) if match else None
        if isinstance(existing, dict):
            data["languages"] = dict(existing.get("languages") or {})
            data["sources"] = dict(existing.get("sources") or {})
    data["languages"][code] = metrics
    data["sources"][code] = recorded
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_render(data), encoding="utf-8")
    return path, metrics
