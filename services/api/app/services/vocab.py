"""Deterministic vocabulary / forbidden-word checks for Lexis."""

from __future__ import annotations

import re
import unicodedata


def normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold()


def find_forbidden(
    text: str,
    forbidden_words: list[str],
    replacements: dict[str, str] | None = None,
) -> list[dict]:
    """Whole-word/phrase matching on normalized text; returns original spans approximately."""
    replacements = replacements or {}
    if not forbidden_words or not text:
        return []

    # Map normalized indices back approximately via original casefold scan
    norm_text = normalize(text)
    hits: list[dict] = []
    seen: set[tuple[int, int, str]] = set()

    for raw_term in forbidden_words:
        term = normalize(raw_term.strip())
        if not term:
            continue
        # Escape and allow flexible whitespace inside multi-word phrases
        parts = [re.escape(p) for p in term.split() if p]
        if not parts:
            continue
        pattern = r"(?<!\w)" + r"\s+".join(parts) + r"(?!\w)"
        for match in re.finditer(pattern, norm_text, flags=re.UNICODE):
            key = (match.start(), match.end(), term)
            if key in seen:
                continue
            seen.add(key)
            # Best-effort original span: same indices when ASCII-heavy content
            start, end = match.start(), match.end()
            original_slice = text[start:end] if end <= len(text) else text[start : len(text)]
            repl_key = next((k for k in replacements if normalize(k) == term), None)
            hits.append(
                {
                    "term": original_slice or raw_term,
                    "start": start,
                    "end": end,
                    "replacement": replacements.get(repl_key) if repl_key else replacements.get(raw_term),
                }
            )
    hits.sort(key=lambda h: h["start"])
    return hits
