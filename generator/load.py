"""Loads a generated Dataset into the MySQL database created by the NestJS app.

Table and column definitions are read from the database itself (reflection), so
the TypeORM entities stay the single source of truth for the schema. Run the
NestJS app once with DB_SYNCHRONIZE=true first so the tables exist.
"""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import MetaData, create_engine, text

from .model import Dataset

BATCH = 1000


def database_url(env_file: Path | None = None) -> str:
    load_dotenv(env_file or Path('.env'))
    try:
        host = os.environ.get('DB_HOST', 'localhost')
        port = os.environ.get('DB_PORT', '3306')
        user = os.environ['DB_USERNAME']
        password = os.environ['DB_PASSWORD']
        name = os.environ['DB_NAME']
    except KeyError as missing:
        raise SystemExit(f'Missing {missing} in .env (see README for the variables).')
    return f'mysql+pymysql://{quote_plus(user)}:{quote_plus(password)}@{host}:{port}/{name}'


def load(ds: Dataset, url: str, truncate: bool = False) -> dict[str, int]:
    engine = create_engine(url)
    meta = MetaData()
    meta.reflect(bind=engine)

    missing = [t for t in Dataset.LOAD_ORDER if t not in meta.tables]
    if missing:
        raise SystemExit(
            'Tables not found: ' + ', '.join(missing) +
            '. Start the NestJS app once with DB_SYNCHRONIZE=true to create them.'
        )

    # Every generated column must exist in the table.
    for name in Dataset.LOAD_ORDER:
        rows = ds.tables[name]
        if not rows:
            continue
        unknown = set(rows[0]) - set(meta.tables[name].columns.keys())
        if unknown:
            raise SystemExit(f'{name}: columns not in database: {sorted(unknown)}')

    loaded: dict[str, int] = {}
    with engine.begin() as conn:
        if truncate:
            conn.execute(text('SET FOREIGN_KEY_CHECKS = 0'))
            for name in reversed(Dataset.LOAD_ORDER):
                conn.execute(text(f'TRUNCATE TABLE `{name}`'))
            conn.execute(text('SET FOREIGN_KEY_CHECKS = 1'))
        else:
            for name in Dataset.LOAD_ORDER:
                n = conn.execute(text(f'SELECT COUNT(*) FROM `{name}`')).scalar()
                if n:
                    raise SystemExit(
                        f'Table {name} already has {n} rows. Re-run with --truncate '
                        'to replace the data (this deletes everything in these tables).'
                    )
        for name in Dataset.LOAD_ORDER:
            rows = ds.tables[name]
            table = meta.tables[name]
            for i in range(0, len(rows), BATCH):
                conn.execute(table.insert(), rows[i : i + BATCH])
            loaded[name] = len(rows)
    return loaded
