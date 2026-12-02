from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class MediaVariants:
    original_url: str
    thumbnail_url: str | None = None
    medium_url: str | None = None


class MediaVariantService(Protocol):
    """Contract for a policy-approved image resizing/caching implementation.

    The catalog can store variants now without downloading source images. A
    future implementation may only produce derivatives when source rights and
    provider terms explicitly allow it.
    """

    def variants_for(self, source_url: str) -> MediaVariants:
        ...


class PassthroughMediaVariantService:
    """Safe default: preserve the approved remote original without copying it."""

    def variants_for(self, source_url: str) -> MediaVariants:
        return MediaVariants(original_url=source_url)

