from sqlalchemy.orm import Session

from app.importers.watch.base import WatchImportRecord, WatchImporter


def import_reviewed_watch(db: Session, record: WatchImportRecord) -> int:
    """Admin entry point; the caller must explicitly set record.verified."""
    watch = WatchImporter(db).import_record(record)
    db.commit()
    return watch.id
