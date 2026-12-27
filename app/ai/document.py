import re
import unicodedata

from .errors import AIOutputValidationError


ALBANIAN_STOPWORDS = {
    "a", "ai", "ajo", "ata", "ato", "as", "dhe", "do", "duke", "edhe",
    "është", "janë", "i", "ia", "jo", "kjo", "ky", "më", "me", "nga",
    "në", "nëpër", "nuk", "ose", "pa", "për", "që", "se", "si", "së",
    "të", "ta", "te", "ti", "u", "veç", "vetëm", "ësaj", "është", "një",
}


def normalize_text(content: str, max_chars: int = 30000) -> str:
    if not isinstance(content, str) or not content.strip():
        raise AIOutputValidationError(
            "Materiali është bosh. Shto tekst para se të vazhdosh."
        )

    # Rreshtat ruhen: pa ta modeli e sheh (dhe e kopjon) kodin në një rresht.
    text = content.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[^\S\n]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(" ".join(text.split())) < 80:
        raise AIOutputValidationError(
            "Materiali është shumë i shkurtër për përpunim edukativ."
        )

    return text[:max_chars]


def chunk_text(content: str, max_chars: int = 6000) -> list[str]:
    """Split text on sentence and line boundaries while preserving source text."""
    # Pjesët me indeks tek janë ndarëset, që ruhen brenda çdo copëze.
    parts = re.split(r"((?<=[.!?])\s+|\n+)", content.strip())
    chunks = []
    current = ""

    for index in range(0, len(parts), 2):
        piece = parts[index]
        if not piece.strip():
            continue
        separator = parts[index - 1] if index else ""
        if current and len(current) + len(separator) + len(piece) > max_chars:
            chunks.append(current.strip())
            current = piece
        else:
            current = current + separator + piece if current else piece

    if current.strip():
        chunks.append(current.strip())

    return chunks or [content.strip()]


# PDF-të dhe modelet shkruajnë thonjëza e viza të ndryshme për të njëjtin tekst.
_TYPOGRAPHY = str.maketrans({
    "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
    "‘": "'", "’": "'", "–": "-", "—": "-", "\u00ad": None,
})


def compact_whitespace(value: str) -> str:
    text = (value or "").translate(_TYPOGRAPHY)
    return re.sub(r"\s+", " ", text).strip().casefold()


def contains_source_excerpt(material: str, excerpt: str) -> bool:
    excerpt_text = compact_whitespace(excerpt)
    material_text = compact_whitespace(material)
    return bool(excerpt_text) and excerpt_text in material_text


def quoted_in_source(material: str, quote: str) -> bool:
    """True vetëm kur citati gjendet fjalë për fjalë te materiali.

    Lejohen vetëm thonjëzat rrethuese dhe pika në fund, që modelet i shtojnë vetë.
    """
    text = (quote or "").strip().strip('"“”„«»').rstrip(" .…").strip()
    return contains_source_excerpt(material, text)


def _content_tokens(value: str) -> set[str]:
    tokens = re.findall(r"[^\W\d_]+", (value or "").casefold(), flags=re.UNICODE)
    return {
        token
        for token in tokens
        if len(token) > 2 and token not in ALBANIAN_STOPWORDS
    }


# Words a summary uses to talk about studying. They say nothing about the facts,
# so they do not count against a point that is worded differently.
_STUDY_WORDS = (
    "përmbledhje material student koncept kupto kujto njoh dalloni shpjego "
    "rëndësi rol përdorim mënyrë bazë kryesor pika provim tema ligjërata prezanton "
    "përfshirë përfshijnë duhet mund llojet"
)


def _stem(token: str) -> str:
    """A short stem without diacritics, to tolerate Albanian inflections."""
    plain = unicodedata.normalize("NFKD", token)
    return "".join(c for c in plain if not unicodedata.combining(c))[:5]


_STOP_STEMS = {_stem(word) for word in ALBANIAN_STOPWORDS}
_STUDY_STEMS = {_stem(word) for word in _STUDY_WORDS.split()}


def _stems(value: str) -> set[str]:
    return {_stem(token) for token in _content_tokens(value)} - _STOP_STEMS


def grounding_score(material: str, candidate: str) -> tuple[int, int]:
    """(key terms of ``candidate`` found in ``material``, all its key terms).

    This compares words, not meaning: it removes text about other subjects,
    but not a false sentence built from the material's own words. An exact
    quote always scores full marks.
    """
    source = _stems(material)
    terms = _stems(candidate)
    if contains_source_excerpt(material, candidate):
        return max(len(terms), 2), max(len(terms), 2)
    terms -= _STUDY_STEMS - source
    return len(terms & source), len(terms)


# Scripts that never appear in normal Albanian text. Small local models
# sometimes drift into Chinese (or another script) in the middle of an answer.
_FOREIGN_SCRIPT_RANGES = (
    (0x0400, 0x04FF),  # Cyrillic
    (0x0600, 0x06FF),  # Arabic
    (0x0E00, 0x0E7F),  # Thai
    (0x3040, 0x30FF),  # Japanese Hiragana / Katakana
    (0x3400, 0x4DBF),  # CJK Extension A
    (0x4E00, 0x9FFF),  # CJK Unified Ideographs (Chinese)
    (0xAC00, 0xD7AF),  # Korean Hangul
    (0xFF00, 0xFFEF),  # Full-width forms
)


def _is_foreign_char(char: str) -> bool:
    code = ord(char)
    return any(start <= code <= end for start, end in _FOREIGN_SCRIPT_RANGES)


def iter_strings(value):
    """Yield every string inside a nested JSON-like structure."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from iter_strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from iter_strings(item)


def has_foreign_script(payload, source: str = "") -> bool:
    """True when the model output contains a non-Albanian script.

    Characters that also appear in the source material are allowed, so a
    material that legitimately quotes another alphabet is not rejected.
    """
    allowed = {char for char in source if _is_foreign_char(char)}
    for text in iter_strings(payload):
        for char in text:
            if _is_foreign_char(char) and char not in allowed:
                return True
    return False
