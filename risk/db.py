"""Connect to the database and load every table the pipeline needs."""
import os
from dataclasses import dataclass, field
from urllib.parse import quote_plus

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from . import ROOT


def _url(user, password):
    host, port = os.environ.get('DB_HOST', 'localhost'), os.environ.get('DB_PORT', '3306')
    return f"mysql+pymysql://{quote_plus(user)}:{quote_plus(password)}@{host}:{port}/{os.environ['DB_NAME']}"


def make_engine(verbose=True):
    """Read the connection from .env. Uses the read-only user first, because the pipeline only reads.

    DATABASE_URL, if set, overrides everything (any SQLAlchemy URL)."""
    load_dotenv(ROOT / '.env')
    if os.environ.get('DATABASE_URL'):
        return create_engine(os.environ['DATABASE_URL'])
    candidates = []
    if os.environ.get('DB_READONLY_USER'):
        candidates.append((os.environ['DB_READONLY_USER'], os.environ.get('DB_READONLY_PASSWORD', '')))
    candidates.append((os.environ['DB_USERNAME'], os.environ['DB_PASSWORD']))
    last = None
    for user, password in candidates:
        try:
            engine = create_engine(_url(user, password))
            with engine.connect() as conn:
                conn.execute(text('SELECT 1'))
            if verbose:
                print(f'Connected as {user}')
            return engine
        except Exception as exc:
            last = exc
    raise ConnectionError(f'Could not connect to the database. Is docker compose up? ({last})')


def read_table(engine, name, soft_deleted=True):
    """One whole table. Rows deleted through the API (deletedAt set) are left out.

    Builds the table without pd.read_sql, because pandas 2.2+ rejects SQLAlchemy 1.4 connections there.
    coerce_float turns database decimals into floats, as pd.read_sql does."""
    sql = f'SELECT * FROM `{name}`' + (' WHERE deletedAt IS NULL' if soft_deleted else '')
    with engine.connect() as conn:
        result = conn.execute(text(sql))
        rows = [tuple(row) for row in result]
        return pd.DataFrame.from_records(rows, columns=list(result.keys()), coerce_float=True)


@dataclass
class Frames:
    projects: pd.DataFrame
    milestones: pd.DataFrame
    deliverables: pd.DataFrame
    approvals: pd.DataFrame
    comments: pd.DataFrame
    assignees: pd.DataFrame
    initiatives: pd.DataFrame
    links: pd.DataFrame          # project_initiatives_initiative: projectId, initiativeId
    # Higher levels of the hierarchy (Phase 3). Empty when the tables are missing, so older databases still work.
    key_results: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=['id', 'title', 'objectiveId']))
    objectives: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=['id', 'title']))
    kr_links: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=['initiativeId', 'keyResultId']))

    def counts(self):
        return {k: len(v) for k, v in self.__dict__.items()}


_DATES = {
    'projects': ['startDate', 'endDate', 'revisedEndDate'],
    'milestones': ['dueDate', 'achievedDate'],
    'deliverables': ['dueDate'],
    'approvals': ['createdAt', 'decidedAt'],
    'comments': ['createdAt'],
}


def parse_dates(frames: Frames) -> Frames:
    for attr, cols in _DATES.items():
        df = getattr(frames, attr)
        for col in cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors='coerce')
                if getattr(df[col].dt, 'tz', None) is not None:      # compare dates as plain dates, whatever the server timezone
                    df[col] = df[col].dt.tz_localize(None)
    return frames


def read_optional(engine, name, columns, soft_deleted=True):
    """Like read_table, but an empty table with these columns when the table does not exist."""
    try:
        return read_table(engine, name, soft_deleted)
    except Exception:
        return pd.DataFrame(columns=columns)


def load_frames(engine) -> Frames:
    frames = Frames(
        projects=read_table(engine, 'project'), milestones=read_table(engine, 'milestone'),
        deliverables=read_table(engine, 'deliverable'), approvals=read_table(engine, 'approval'),
        comments=read_table(engine, 'comment'), assignees=read_table(engine, 'assignee'),
        initiatives=read_table(engine, 'initiative'),
        links=read_table(engine, 'project_initiatives_initiative', soft_deleted=False),
        key_results=read_optional(engine, 'key_result', ['id', 'title', 'objectiveId']),
        objectives=read_optional(engine, 'objective', ['id', 'title']),
        kr_links=read_optional(engine, 'initiative_key_results_key_result', ['initiativeId', 'keyResultId'], soft_deleted=False),
    )
    return parse_dates(frames)


def resolve_as_of(value=None):
    """The date the pipeline treats as 'now'. None means today; AS_OF_DATE in the environment also works."""
    value = value or os.environ.get('AS_OF_DATE')
    return pd.Timestamp(value) if value else pd.Timestamp.today().normalize()
