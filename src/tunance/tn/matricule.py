import re

# FORMAT only: 7 digits + key letter (not I,O,U) + VAT code + category + 3-digit establishment.
# The key-letter algorithm is NOT validated and must not be claimed.
_MF = re.compile(r"\d{7}/?[A-HJ-NP-TV-Z]/?[ABPDN]/?[MPCEF]/?\d{3}")


def is_valid_mf_format(mf: str) -> bool:
    return bool(_MF.fullmatch(mf.strip().upper()))
