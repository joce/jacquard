"""Text to phonemes for the narration, in the alphabet Kokoro was trained on.

kokoro-onnx phonemises with raw espeak, which writes diphthongs and affricates as two
symbols, flattens the stress of small words and gets names and heteronyms wrong ("lead
weight" as LEED). Here every word of the script comes from lexicon.json, a reviewed list
(base entries: the British dictionary of misaki, Apache-2.0; names and fixes: ours).
A word not in the list falls back to espeak, converted, with a warning.

    uv run python audio/pronounce.py          print every line, to read through
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEXICON = json.loads((HERE / "lexicon.json").read_text("utf-8"))
WORDS: dict = LEXICON["words"]
LINES: dict = LEXICON["lines"]
VOWELS = set("AIOQWYaiuæɑɒɔəɛɜɪʊʌɐ")
PIECE = re.compile(r"[A-Za-z]+(?:'[a-z]+)?|\d+|[.,;:!?]")

_espeak = None


def _fallback(word: str) -> str:
    global _espeak
    if _espeak is None:
        from kokoro_onnx.tokenizer import Tokenizer
        _espeak = Tokenizer()
    ps = _espeak.phonemize(word, "en-gb")
    for a, b in (("dʒ", "ʤ"), ("tʃ", "ʧ"), ("eɪ", "A"), ("aɪ", "I"), ("aʊ", "W"), ("ɔɪ", "Y"), ("əʊ", "Q"),
                 ("eə", "ɛː"), ("iə", "ɪə"), ("əl", "ᵊl"), ("ɐ", "ə")):
        ps = ps.replace(a, b)
    print(f"[pronounce] {word!r} is not in lexicon.json, guessed {ps}", file=sys.stderr)
    return ps


def _starts_with_vowel(ps: str) -> bool | None:
    for c in ps:
        if c in ".,;:!?":
            return None
        if c.isalpha() and c not in "ˈˌ":
            return c in VOWELS
    return None


def line_to_words(text: str, line_id: str = "", lexicon: dict | None = None) -> list[dict]:
    """[{word, phonemes, after}] with after = the punctuation that follows ('' if none)."""
    table = lexicon or WORDS
    pieces = PIECE.findall(text)
    fixes = LINES.get(line_id, {})
    out: list[dict] = []
    seen: dict[str, int] = {}
    for piece in pieces:
        if piece in ".,;:!?":
            if out:
                out[-1]["after"] += piece
            continue
        low = piece.lower()
        seen[low] = seen.get(low, 0) + 1
        ps = fixes.get(f"{low}#{seen[low]}") or fixes.get(low) or table.get(piece) or table.get(low)
        out.append({"word": piece, "phonemes": ps or _fallback(piece), "after": ""})
    # small words that depend on what comes next
    for i, w in enumerate(out):
        nxt = out[i + 1]["phonemes"] if i + 1 < len(out) and not w["after"] else ""
        v = _starts_with_vowel(nxt)
        if w["phonemes"] == "THE":
            w["phonemes"] = "ði" if v else "ðə"
        elif w["phonemes"] == "TO":
            w["phonemes"] = "tʊ" if v else "tə" if v is False else "tuː"
        elif v and w["phonemes"][-1] in "əː" and w["word"].lower().endswith(("r", "re")):
            w["phonemes"] += "ɹ"  # linking r: "for ever", "over it"
    return out


def join(words: list[dict]) -> str:
    return " ".join(w["phonemes"] + w["after"] for w in words)


if __name__ == "__main__":
    script = json.loads((HERE.parent / "script.json").read_text("utf-8"))
    for shot in script["shots"]:
        for i, text in enumerate(shot["lines"], 1):
            lid = f"{shot['id']}_{i}"
            print(lid, text, "\n     ", join(line_to_words(text, lid)))
