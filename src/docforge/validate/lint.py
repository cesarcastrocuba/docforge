"""Style review for CVs and cover letters. It only warns, and never blocks publishing."""

from __future__ import annotations

import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from docforge.models.document import DocumentIR, ValidationIssue, ValidationReport
from docforge.profiles import profile_for
from docforge.validate.evidence import fold
from docforge.validate.prose import Line, find_offer, iter_lines, sentences, words
from docforge.validate.voice import (
    count_dashes,
    load_rules,
    load_voice,
    rules_for,
    triad_pattern,
)

EXPERIENCE_SECTIONS = ("experience", "experiencia")
SAMPLE_SIZE = 3
SAMPLE_CHARS = 60
MIN_OFFER_TERM = 5
# How far from the writer's own measurements a draft may drift.
VOICE_DASH_MARGIN = 1.5
VOICE_STDEV_MARGIN = 0.6
VOICE_TRIAD_MARGIN = 1.5
VOICE_MEAN_MARGIN = 0.3


def _phrase_pattern(phrase: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)", re.IGNORECASE)


def _sample(items: List[str]) -> str:
    return "; ".join(f'"{item[:SAMPLE_CHARS]}"' for item in items[:SAMPLE_SIZE])


class StyleLinter:
    """Reports writing habits, calibrated with resources/voice.md when it exists."""

    def lint(self, ir: DocumentIR, root: Optional[Path]) -> ValidationReport:
        report = ValidationReport(target_path=ir.source_file or Path("draft.md"), is_valid=True)
        profile = profile_for(ir)
        if not profile.checks.lint:
            return report

        language = ir.frontmatter.language or "en"
        rules = rules_for(language)
        defaults = load_rules()["defaults"]
        voice = load_voice(root, language)
        lines = list(iter_lines(ir.markdown_content))
        prose = [line for line in lines if line.kind in ("text", "bullet") and not line.is_entry]
        text = "\n".join(line.text for line in prose)

        self._phrases(text, rules, report)
        self._contrast(text, rules, report)
        self._dashes(lines, defaults, voice, report)
        self._triads([line for line in prose if line.kind == "text"], rules, defaults, voice, report)
        self._rhythm(lines, defaults, voice, report)
        self._bullet_openers(lines, defaults, report)
        if not profile.letter:
            self._bullets_without_result(lines, rules, report)
        else:
            self._generic_company(ir, lines, rules, report)
        return report

    @staticmethod
    def _warn(report: ValidationReport, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level="warning", rule=rule, message=message))

    def _phrases(self, text: str, rules: Dict[str, Any], report: ValidationReport) -> None:
        for key, rule, label in (
            ("crutches", "style_crutch", "Stock phrases"),
            ("metaphors", "style_metaphor", "Decorative metaphors"),
        ):
            found = [phrase for phrase in rules[key] if _phrase_pattern(phrase).search(text)]
            if found:
                self._warn(report, rule, f"{label}: {', '.join(found)}. Say what actually happened instead.")

    def _contrast(self, text: str, rules: Dict[str, Any], report: ValidationReport) -> None:
        found = [m.group(0) for pattern in rules["contrast"] for m in re.finditer(pattern, text, re.IGNORECASE)]
        if found:
            self._warn(report, "style_contrast", f"\"Not X but Y\" structures: {_sample(found)}.")

    def _dashes(self, lines: List[Line], defaults, voice, report: ValidationReport) -> None:
        text = "\n".join(line.text for line in lines if line.kind in ("text", "bullet") and not line.is_entry)
        total = len(text.split())
        if not total:
            return
        limit = defaults["dashes_per_1000_words"]
        if voice:
            limit = max(voice["dashes_per_1000_words"] * VOICE_DASH_MARGIN, limit / 2)
        density = 1000 * count_dashes(text) / total
        if density > limit:
            self._warn(report, "style_dash_density",
                       f"{density:.1f} dashes per 1000 words (limit {limit:.1f}). Use periods and commas.")

    def _triads(self, prose: List[Line], rules, defaults, voice, report: ValidationReport) -> None:
        pattern = triad_pattern(rules["triad_join"])
        all_sentences = [s for line in prose for s in sentences(line.text)]
        found = [m.group(0) for s in all_sentences for m in pattern.finditer(s)]
        if not all_sentences or len(found) < defaults["min_triads"]:
            return
        limit = defaults["triads_per_sentence"]
        if voice:
            limit = max(voice["triads_per_sentence"] * VOICE_TRIAD_MARGIN, limit / 2)
        if len(found) / len(all_sentences) > limit:
            self._warn(report, "style_triads",
                       f"{len(found)} lists of three in {len(all_sentences)} sentences: {_sample(found)}.")

    def _rhythm(self, lines: List[Line], defaults, voice, report: ValidationReport) -> None:
        lengths = [
            len(s.split())
            for line in lines
            if line.kind == "text" and not line.is_entry
            for s in sentences(line.text)
            if len(s.split()) >= 3
        ]
        if len(lengths) < defaults["min_sentences_for_rhythm"]:
            return
        mean = statistics.fmean(lengths)
        spread = statistics.pstdev(lengths)
        minimum = voice["sentence_stdev"] * VOICE_STDEV_MARGIN if voice else defaults["min_sentence_stdev"]
        if spread < minimum:
            self._warn(report, "style_uniform_sentences",
                       f"Sentences are very even (spread {spread:.1f}, expected at least {minimum:.1f}). "
                       "Mix short and long ones.")
        if voice and abs(mean - voice["sentence_mean"]) > voice["sentence_mean"] * VOICE_MEAN_MARGIN:
            self._warn(report, "style_sentence_length",
                       f"{mean:.1f} words per sentence, while your own texts average {voice['sentence_mean']}.")

    def _bullet_openers(self, lines: List[Line], defaults, report: ValidationReport) -> None:
        group: List[str] = []
        repeated: List[str] = []

        def close() -> None:
            counts = Counter(group)
            repeated.extend(w for w, c in counts.items() if c >= defaults["same_opener_bullets"])
            group.clear()

        for line in lines:
            if line.kind != "bullet":
                close()
                continue
            opener = words(line.text)
            if opener:
                group.append(fold(opener[0]))
        close()
        if repeated:
            names = ", ".join(dict.fromkeys(repeated))
            self._warn(report, "style_bullet_openers", f"Several bullets in a row start with: {names}.")

    def _bullets_without_result(self, lines: List[Line], rules, report: ValidationReport) -> None:
        cues = [_phrase_pattern(cue) for cue in rules["result_cues"]]
        bullets = [
            line.text for line in lines
            if line.kind == "bullet" and not line.is_entry
            and line.section.casefold().endswith(EXPERIENCE_SECTIONS)
        ]
        vague = [b for b in bullets if not re.search(r"\d", b) and not any(c.search(b) for c in cues)]
        if vague:
            self._warn(report, "style_bullet_no_result",
                       f"{len(vague)} of {len(bullets)} experience bullets state no concrete result: {_sample(vague)}.")

    def _generic_company(self, ir: DocumentIR, lines: List[Line], rules, report: ValidationReport) -> None:
        target = getattr(ir.frontmatter, "target_company", None)
        if not target:
            return
        company = target.split(",")[0].strip()
        name = fold(company.split()[0]) if company.split() else ""
        body = [s for line in lines if line.kind == "text" for s in sentences(line.text)]
        mentions = [s for s in body if name and name in fold(s)]
        if not mentions:
            self._warn(report, "style_generic_company",
                       f"The letter never names {company}. Say why this company, from what you actually know.")
            return

        offer = find_offer(ir.source_file) if ir.source_file else None
        if offer is None:
            if len(mentions) < 2:
                self._warn(report, "style_generic_company",
                           f"{company} appears only once. Add why this company, from what you actually know.")
            return

        stop = set(rules["stopwords"])
        company_words = {fold(word) for word in words(company)}
        offer_terms = {
            fold(word) for word in words(offer.read_text(encoding="utf-8", errors="replace"))
            if len(word) >= MIN_OFFER_TERM and word.lower() not in stop
        } - company_words
        if not any(offer_terms & {fold(word) for word in words(s)} for s in mentions):
            self._warn(report, "style_generic_company",
                       f"{company} is only mentioned in general terms. Tie it to something specific in the offer.")
