"""Deterministic vocabulary / forbidden-word checks for Lexis (AUD-09)."""

from __future__ import annotations

import re
import unicodedata


def normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold()


def _norm_index_map(text: str) -> list[int]:
    """For each index in normalize(text), the corresponding start index in `text`.

    Handles casefold expansions (e.g. German ß → ss) by mapping every normalized
    character back to the original codepoint that produced it.
    """
    mapping: list[int] = []
    for i, ch in enumerate(text):
        folded = normalize(ch)
        if not folded:
            # Ignored/combining edge — skip contribution
            continue
        for _ in folded:
            mapping.append(i)
    return mapping


def find_forbidden(
    text: str,
    forbidden_words: list[str],
    replacements: dict[str, str] | None = None,
) -> list[dict]:
    """Whole-word/phrase matching on normalized text; returns exact original spans."""
    replacements = replacements or {}
    if not forbidden_words or not text:
        return []

    norm_text = normalize(text)
    index_map = _norm_index_map(text)
    hits: list[dict] = []
    seen: set[tuple[int, int, str]] = set()

    for raw_term in forbidden_words:
        term = normalize(raw_term.strip())
        if not term:
            continue
        parts = [re.escape(p) for p in term.split() if p]
        if not parts:
            continue
        pattern = r"(?<!\w)" + r"\s+".join(parts) + r"(?!\w)"
        for match in re.finditer(pattern, norm_text, flags=re.UNICODE):
            n_start, n_end = match.start(), match.end()
            if n_start >= len(index_map) or n_end - 1 >= len(index_map):
                continue
            o_start = index_map[n_start]
            # End is exclusive: last matched norm char maps to an original index;
            # advance by that character's length.
            last_orig = index_map[n_end - 1]
            o_end = last_orig + len(text[last_orig]) if last_orig < len(text) else len(text)
            key = (o_start, o_end, term)
            if key in seen:
                continue
            seen.add(key)
            original_slice = text[o_start:o_end]
            repl_key = next((k for k in replacements if normalize(k) == term), None)
            hits.append(
                {
                    "term": original_slice or raw_term,
                    "start": o_start,
                    "end": o_end,
                    "replacement": replacements.get(repl_key) if repl_key else replacements.get(raw_term),
                }
            )
    hits.sort(key=lambda h: h["start"])
    return hits
