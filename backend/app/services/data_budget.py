import hashlib
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

from app.core.config import ROOT_DIR, get_settings


class DataBudgetExceeded(RuntimeError):
    pass


@dataclass(frozen=True)
class DataBudgetSnapshot:
    database_bytes: int
    media_bytes: int
    staging_bytes: int
    total_bytes: int
    budget_bytes: int
    disk_free_bytes: int

    def as_dict(self) -> dict[str, int | float]:
        values = asdict(self)
        values["budget_gb"] = round(self.budget_bytes / 1024**3, 3)
        values["total_mb"] = round(self.total_bytes / 1024**2, 3)
        values["disk_free_gb"] = round(self.disk_free_bytes / 1024**3, 3)
        return values


def _directory_size(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


class DataBudgetService:
    """Measures catalog storage only; build artifacts are deliberately excluded."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def _storage_path(self, configured: str) -> Path:
        path = Path(configured)
        return path if path.is_absolute() else ROOT_DIR / path

    def _database_size(self) -> int:
        parsed = urlparse(
            self.settings.sqlalchemy_database_url.render_as_string(hide_password=False)
        )
        if parsed.scheme != "sqlite":
            return 0  # PostgreSQL size is reported by its database statistics endpoint later.
        raw_path = unquote(parsed.path)
        if raw_path.startswith("/") and len(raw_path) > 2 and raw_path[2] == ":":
            raw_path = raw_path[1:]
        path = Path(raw_path)
        if not path.is_absolute():
            path = ROOT_DIR / raw_path.lstrip("/")
        return path.stat().st_size if path.exists() else 0

    def snapshot(self) -> DataBudgetSnapshot:
        database = self._database_size()
        media = _directory_size(self._storage_path(self.settings.media_cache_dir))
        staging = _directory_size(self._storage_path(self.settings.raw_staging_dir))
        total = database + media + staging
        return DataBudgetSnapshot(
            database_bytes=database,
            media_bytes=media,
            staging_bytes=staging,
            total_bytes=total,
            budget_bytes=int(self.settings.max_data_budget_gb * 1024**3),
            disk_free_bytes=shutil.disk_usage(ROOT_DIR).free,
        )

    def ensure_capacity(self, additional_bytes: int = 0) -> DataBudgetSnapshot:
        if additional_bytes < 0:
            raise ValueError("additional_bytes must be non-negative")
        snapshot = self.snapshot()
        projected = snapshot.total_bytes + additional_bytes
        if projected > snapshot.budget_bytes:
            raise DataBudgetExceeded("Configured data budget would be exceeded")
        if additional_bytes > snapshot.disk_free_bytes:
            raise DataBudgetExceeded("Available disk space is insufficient")
        return snapshot


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
