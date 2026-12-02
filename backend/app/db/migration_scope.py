"""Tables already present in the shared MySQL database, owned by the crawler.

Keep this explicit: unexpected drift in every Watch Builder table must still be
reported. These tables have never been part of this application's model metadata.
"""
EXTERNAL_TABLES = frozenset({"watchbase_brands", "watchbase_crawl_pages"})


def include_migration_object(object_, name, type_, reflected, compare_to):
    return not (type_ == "table" and reflected and compare_to is None and name in EXTERNAL_TABLES)
