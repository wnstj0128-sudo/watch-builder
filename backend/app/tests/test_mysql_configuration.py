from sqlalchemy.dialects import mysql

from app.core.config import Settings
from app.models.entities import Base


def test_mysql_settings_build_url_without_manual_password_encoding():
    settings = Settings(
        database_backend="mysql",
        mysql_host="127.0.0.1",
        mysql_port=3306,
        mysql_database="watch_builder",
        mysql_user="watch_builder",
        mysql_password="p@ss:/word",
    )

    url = settings.sqlalchemy_database_url
    assert url.drivername == "mysql+pymysql"
    assert url.username == "watch_builder"
    assert url.password == "p@ss:/word"
    assert url.database == "watch_builder"
    assert url.query["charset"] == "utf8mb4"


def test_mysql_unique_url_columns_fit_utf8mb4_index_limit():
    dialect = mysql.dialect()
    constrained_urls = (
        ("watch_media", "image_url"),
        ("watch_data_sources", "source_url"),
        ("part_media", "image_url"),
        ("compatibility_evidence", "source_url"),
        ("marketplace_offers", "normalized_product_url"),
        ("marketplace_offer_media", "image_url"),
    )

    for table_name, column_name in constrained_urls:
        column = Base.metadata.tables[table_name].c[column_name]
        assert column.type.dialect_impl(dialect).length == 600
