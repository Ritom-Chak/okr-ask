from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from generator.build import build
from generator.config import GenConfig
from generator.model import Dataset
from nlq.config import Settings
from nlq.tools import Ctx


def _cell(v):
    if isinstance(v, datetime):
        return v.strftime('%Y-%m-%d %H:%M:%S')
    if isinstance(v, date):
        return v.strftime('%Y-%m-%d 00:00:00')
    if isinstance(v, bool):
        return int(v)
    return v


def load_sqlite(ds: Dataset):
    engine = create_engine('sqlite://', poolclass=StaticPool, connect_args={'check_same_thread': False})
    with engine.begin() as conn:
        for table in Dataset.LOAD_ORDER:
            rows = ds.tables[table]
            if not rows:
                continue
            cols = sorted({k for r in rows for k in r})
            conn.execute(text(f'CREATE TABLE `{table}` (' + ', '.join(f'`{c}`' for c in cols) + ')'))
            names = ', '.join(f'`{c}`' for c in cols)
            marks = ', '.join(f':{c}' for c in cols)
            conn.execute(
                text(f'INSERT INTO `{table}` ({names}) VALUES ({marks})'),
                [{c: _cell(r.get(c)) for c in cols} for r in rows],
            )
    return engine


@pytest.fixture(scope='session')
def ds() -> Dataset:
    return build(GenConfig())


@pytest.fixture(scope='session')
def ctx(ds) -> Ctx:
    return Ctx(load_sqlite(ds), Settings())
