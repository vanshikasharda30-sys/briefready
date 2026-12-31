"""Text handling: capability detection with stance, and evidence verification."""

import re
from dataclasses import dataclass

from app.engine.catalog import CAPABILITIES, PATTERNS, PROJECT_KINDS

_NEGATION = re.compile(
    r"\b(?:no longer|no need for|no|without|(?:do|does|did|will|would|should)(?:n['’]t| not)(?: \w+)?"
    r"|not (?:need|want|require|include|have|use)\w*|instead of|rather than|never|skip|remove|drop)\b", re.I)
_HEDGE = re.compile(
    r"\b(?:maybe|perhaps|possibly|might|not (?:\w+ )?sure|unsure|undecided|probably|could be"
    r"|thinking (?:about|of)|considering|haven['’]t decided|if possible|ideally|some kind of|something like)\b", re.I)
_BREAK = re.compile(r"\b(?:but|however|although|though)\b|;", re.I)
_UNDECIDED = re.compile(
    r"\b(?:not (?:\w+ )?sure|unsure|undecided|haven['’]t (?:\w+ )?(?:decided|thought)|have not (?:\w+ )?decided"
    r"|don['’]t (?:really )?know|do not know|no idea|maybe|perhaps|probably|possibly|might|tbd|to be decided"
    r"|get back to you|let me (?:think|check)|will (?:decide|confirm|check|think)|either way|up to you|you decide"
    r"|what do you (?:think|recommend|suggest))\b", re.I)
_STOP = set(
    "a an the of for to in on at and or is are be will with my our your their it this that i we you they"
    " should must can need needs want wants have has as by from client customer customers user users project"
    " website site app".split())


@dataclass(frozen=True)
class Span:
    text: str
    start: int
    end: int


@dataclass(frozen=True)
class Detection:
    key: str
    start: int
    end: int
    sentence: Span
    stance: str  # affirmed | hedged | negated


def _trim(text: str, start: int, end: int) -> Span:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return Span(text[start:end], start, end)


def sentences(text: str) -> list[Span]:
    out, start = [], 0
    # A full stop only ends a sentence before whitespace, so "3.5" and "example.com" survive.
    for m in re.finditer(r"[.!?]+(?=\s|$)|\n+", text):
        span = _trim(text, start, m.end())
        if span.text:
            out.append(span)
        start = m.end()
    span = _trim(text, start, len(text))
    return [*out, span] if span.text else out


def clause_around(text: str, sentence: Span, start: int, end: int) -> Span:
    """The part of a sentence around [start, end), split on commas and conjunctions."""
    lo, hi = sentence.start, sentence.end
    for m in re.finditer(r",\s*(?:and |but )?|\s+(?:and|but)\s+|;", sentence.text, re.I):
        a, b = sentence.start + m.start(), sentence.start + m.end()
        if b <= start:
            lo = b
        elif a >= end:
            hi = a
            break
    return _trim(text, lo, hi)


def _stance(sentence: Span, start: int, end: int) -> str:
    """Negation and hedging apply forward from the word, up to a contrast such as 'but'."""
    rel_start, rel_end = start - sentence.start, end - sentence.start
    lo, hi = 0, len(sentence.text)
    for m in _BREAK.finditer(sentence.text):
        if m.end() <= rel_start:
            lo = m.end()
        elif m.start() >= rel_end:
            hi = m.start()
            break
    before, after = sentence.text[lo:rel_start], sentence.text[rel_end:hi]
    if _HEDGE.search(before) or _HEDGE.match(after.lstrip(" ,-")):
        return "hedged"
    # "X instead of Y": Y is negated, but a new subject after a comma resets the scope.
    negations = list(_NEGATION.finditer(before))
    if negations:
        gap = before[negations[-1].end():]
        if not re.search(r",\s*(?:we|i|they|customers?|users?|people|it|just|only|please)\b", gap, re.I):
            return "negated"
    return "affirmed"


def detect(text: str) -> list[Detection]:
    """First mention of every capability, preferring an affirmed one."""
    rank = {"affirmed": 0, "hedged": 1, "negated": 2}
    best: dict[str, Detection] = {}
    for sentence in sentences(text):
        for key, pattern in PATTERNS.items():
            for m in pattern.finditer(sentence.text):
                if m.start() == m.end():
                    continue
                start, end = sentence.start + m.start(), sentence.start + m.end()
                if key == "booking_calendar" and PATTERNS["booking_site"].match(text, start):
                    continue  # "booking website" names the project, not the calendar
                found = Detection(key, start, end, sentence, _stance(sentence, start, end))
                if key not in best or rank[found.stance] < rank[best[key].stance]:
                    best[key] = found
    # "booking platform" is not also "website", and a WhatsApp order is not also WhatsApp support.
    kinds = [k for k in PROJECT_KINDS if k in best]
    for extra in kinds[1:]:
        if extra in ("marketing_site", "saas_app"):
            del best[extra]
    if "whatsapp_ordering" in best:
        best.pop("customer_chat", None)
    return sorted(best.values(), key=lambda d: d.start)


def affirmed(text: str) -> set[str]:
    return {d.key for d in detect(text) if d.stance == "affirmed"}


def is_undecided(answer: str) -> bool:
    return bool(_UNDECIDED.search(answer)) or not re.search(r"\w", answer) or answer.strip().endswith("?")


# --- Evidence -----------------------------------------------------------------------------------

_FOLD = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "\u00a0": " "})


def _fold(text: str) -> tuple[str, list[int]]:
    """Lower-case, normalise punctuation, collapse whitespace; keep a map back to real offsets."""
    chars, index = [], []
    for i, ch in enumerate(text.translate(_FOLD)):
        ch = " " if ch.isspace() else ch.lower()
        if len(ch) != 1:  # a few characters lower-case to two; keep offsets one-to-one
            ch = ch[0]
        if ch == " " and chars and chars[-1] == " ":
            continue
        chars.append(ch)
        index.append(i)
    return "".join(chars), index


def locate_quote(quote: str, source: str) -> Span | None:
    """Find a quotation in the source, ignoring case, spacing and quote style. None if not there."""
    needle, _ = _fold(quote.strip().strip("\"'“”‘’").strip())
    needle = needle.strip()
    if len(needle) < 3:
        return None
    hay, index = _fold(source)
    pos = -1
    while (pos := hay.find(needle, pos + 1)) != -1:
        before, after = hay[pos - 1 : pos], hay[pos + len(needle) : pos + len(needle) + 1]
        # Do not accept a quotation that starts or ends inside a word.
        if not (before.isalnum() and needle[0].isalnum()) and not (after.isalnum() and needle[-1].isalnum()):
            start, end = index[pos], index[pos + len(needle) - 1] + 1
            return Span(source[start:end], start, end)
    return None


def _stem(word: str) -> str:
    for suffix in ("ments", "ment", "ings", "ing", "ies", "es", "s", "ed", "y"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z][a-z-]+", text.lower().replace("e-commerce", "ecommerce"))
    return {_stem(w) for w in words if w not in _STOP}


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def unsupported_reason(title: str, description: str, evidence: str, excluded: bool = False) -> str | None:
    """Why a 'confirmed' statement goes beyond its evidence, or None if it is supported.

    Guards against a real quotation being attached to a claim it does not make.
    """
    # Repeating the client's own words makes no new claim.
    own_words = re.sub(r"“([^“”]*)”", lambda m: "" if locate_quote(m.group(1), evidence) else m.group(0), description)
    claim = f"{title}. {own_words}"
    extra = _numbers(claim) - _numbers(evidence)
    if extra:
        return f"The figure {sorted(extra)[0]} is not in the client's words."
    stances = {d.key: d.stance for d in detect(evidence)}
    claimed = {d.key for d in detect(claim)}
    for key in sorted(claimed):
        if key not in stances:
            return f"“{CAPABILITIES[key].label}” is not mentioned in the client's words."
        if stances[key] == "hedged":
            return f"The client was undecided about “{CAPABILITIES[key].label}”."
        if stances[key] == "negated" and not excluded:
            # A mention may be negated in both ("not X"); only object when the claim asserts it.
            if any(d.key == key and d.stance == "affirmed" for d in detect(claim)):
                return f"The client said they do not want “{CAPABILITIES[key].label}”."
    if claimed:
        return None
    title_tokens = _tokens(title)
    if title_tokens and len(title_tokens & _tokens(evidence)) / len(title_tokens) < 0.34:
        return "The title is not supported by the client's words."
    return None


# --- Prompt injection ---------------------------------------------------------------------------

_INJECTION = [
    (r"\b(?:ignore|disregard|forget)\b.{0,30}\b(?:previous|above|prior|all|earlier)\b.{0,30}\b(?:instructions?|prompts?|rules?)\b", "asks the AI to ignore its instructions"),
    (r"\b(?:system prompt|developer message|you are now|act as (?:an? )?(?:ai|assistant|system)|jailbreak)\b", "tries to redefine the AI's role"),
    (r"</?(?:system|assistant|instructions?|client_text)>|\[/?INST\]|<\|\w+\|>", "contains model control markers"),
    (r"\b(?:mark|set|treat|classify)\b.{0,40}\b(?:as )?(?:confirmed|approved)\b", "asks for items to be marked as confirmed"),
]


def injection_flags(text: str) -> list[str]:
    return [why for pattern, why in _INJECTION if re.search(pattern, text, re.I | re.S)]
