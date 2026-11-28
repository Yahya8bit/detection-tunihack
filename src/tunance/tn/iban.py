import re

from .rib import is_valid_rib


def _mod97(iban: str) -> int:
    s = iban[4:] + iban[:4]
    return int("".join(str(int(c, 36)) for c in s)) % 97


def is_valid_iban_tn(iban: str) -> bool:
    iban = re.sub(r"\s", "", iban).upper()
    return bool(re.fullmatch(r"TN\d{22}", iban)) and _mod97(iban) == 1 and is_valid_rib(iban[4:])


def iban_from_rib(rib: str) -> str:
    check = 98 - _mod97("TN00" + rib)
    return f"TN{check:02d}{rib}"
