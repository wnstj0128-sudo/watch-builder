from app.db.session import SessionLocal
from app.services.publication import CatalogPublicationService


def main() -> None:
    with SessionLocal() as db:
        print(CatalogPublicationService(db).refresh_all_watches())


if __name__ == "__main__":
    main()
