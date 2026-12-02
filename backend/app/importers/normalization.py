import re
import unicodedata


def normalize_identifier(value: str) -> str:
    """Canonical form used only for matching/deduplication, never for display."""
    folded = unicodedata.normalize("NFKC", value).upper().strip()
    return re.sub(r"[^A-Z0-9]", "", folded)


def normalize_brand_name(value: str) -> str:
    """Unicode-safe canonical form for localized brand names and aliases."""
    folded = unicodedata.normalize("NFKC", value).casefold().strip()
    return "".join(char for char in folded if char.isalnum()).upper()


def normalize_watch_query(value: str, brand_names: tuple[str, ...] = ()) -> str:
    normalized = normalize_identifier(value)
    for brand in sorted(brand_names, key=len, reverse=True):
        prefix = normalize_identifier(brand)
        # One- and two-character brands (for example "D") are ambiguous with
        # model prefixes such as DW-5600E. Do not strip them from an unbounded
        # normalized query.
        if len(prefix) >= 3 and normalized.startswith(prefix):
            normalized = normalized[len(prefix):]
            break
    return normalized


def normalize_part_number(manufacturer: str, part_number: str) -> str:
    return f"{normalize_identifier(manufacturer)}:{normalize_identifier(part_number)}"
