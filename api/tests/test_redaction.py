import pytest

from wilbur_api.chats.redaction import redact

REMOVED = "[card number removed]"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("4111111111111111", REMOVED),
        ("Use 4111 1111 1111 1111 please", f"Use {REMOVED} please"),
        ("5555-5555-5555-4444.", f"{REMOVED}."),
        ("amex 3782 822463 10005", f"amex {REMOVED}"),
        ("card:4111111111111111,thanks", f"card:{REMOVED},thanks"),
        # Digits next to the card must not hide it.
        ("4111 1111 1111 1111 12/28 123", f"{REMOVED} 12/28 123"),
        ("Dec 29 4111 1111 1111 1111", f"Dec 29 {REMOVED}"),
        ("4111 1111 1111 1111 and 5555555555554444", f"{REMOVED} and {REMOVED}"),
        ("4111\u00a01111\u00a01111\u00a01111", REMOVED),
        ("4111 1111\n1111 1111", REMOVED),
    ],
)
def test_card_numbers_are_removed(text: str, expected: str) -> None:
    assert redact(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "SFO to JFK on 2026-12-29, back 2027-01-05, under $450",
        "Call me at +1 415 555 0132",
        "4111 1111 1111 1112",  # Fails the card checksum.
        "My e-ticket is 0162345678903",  # Airline ticket numbers are not cards.
        "UA 1234 at 10:45, then DL 567",
    ],
)
def test_travel_details_are_kept(text: str) -> None:
    assert redact(text) == text
