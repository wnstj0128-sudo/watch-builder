from app.db.session import SessionLocal
from app.services.master_brands import MasterBrandService


def main() -> None:
    with SessionLocal() as db:
        result = MasterBrandService(db).sync()
        print(result)


if __name__ == "__main__":
    main()
