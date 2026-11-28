import re


def rib_key(first18: str) -> int:
    return 97 - ((int(first18) * 100) % 97)


def is_valid_rib(rib: str) -> bool:
    rib = re.sub(r"[\s-]", "", rib)
    return bool(re.fullmatch(r"\d{20}", rib)) and rib_key(rib[:18]) == int(rib[18:])


def make_rib(first18: str) -> str:
    return f"{first18}{rib_key(first18):02d}"
