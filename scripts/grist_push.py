from grist import Grist, ensure_access, ensure_pages, ensure_people_tables
from nocodb import RepoCollection
from nocodb_push import ensure_schema, main


def ensure_grist_schema(db: Grist, collections: list[RepoCollection]) -> dict[str, str]:
    ensure_people_tables(db)
    tables = ensure_schema(db, collections)
    ensure_access(db, collections, tables)
    return tables


if __name__ == "__main__":
    main(Grist.from_env, ensure_grist_schema, ensure_pages)
