import re

REPLACEMENT = "[card number removed]"

# Groups of digits separated by at most two spaces, dots or dashes.
_DIGIT_RUN = re.compile(r"[0-9]+(?:[\s.\-\u2010-\u2015]{1,2}[0-9]+)*")
_DIGITS = re.compile(r"[0-9]+")
# First digits used by the major card networks. Airline ticket numbers start with 0.
_CARD_PREFIX = re.compile(r"2[2-7]|[3-6]")


def _passes_checksum(digits: str) -> bool:
    """The Luhn check that every card number satisfies."""
    total = 0
    for position, digit in enumerate(reversed(digits)):
        value = int(digit) * (2 if position % 2 else 1)
        total += value - 9 if value > 9 else value
    return total % 10 == 0


def _is_card(digits: str) -> bool:
    return (
        13 <= len(digits) <= 19
        and _CARD_PREFIX.match(digits) is not None
        and _passes_checksum(digits)
    )


def _redact_run(match: re.Match[str]) -> str:
    """Remove cards from one run, which may also hold a date or security code."""
    run = match.group()
    groups = list(_DIGITS.finditer(run))
    spans: list[tuple[int, int]] = []
    for first, start in enumerate(groups):
        digits = ""
        for end in groups[first:]:
            digits += end.group()
            if len(digits) > 19:
                break
            if _is_card(digits):
                spans.append((start.start(), end.end()))

    result, position = "", 0
    for span_start, span_end in spans:
        if span_start >= position:
            result += run[position:span_start] + REPLACEMENT
        # Overlapping matches extend the part already removed.
        position = max(position, span_end)
    return result + run[position:]


def redact(text: str) -> str:
    """Remove card numbers from a message before it is stored or sent to a model."""
    return _DIGIT_RUN.sub(_redact_run, text)
