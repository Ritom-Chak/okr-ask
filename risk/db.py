"""Connect to the database and load every table the pipeline needs."""
import os
from dataclasses import dataclass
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
    """One whole table. Rows deleted through the API (deletedAt set) are left out."""
    sql = f'SELECT * FROM `{name}`' + (' WHERE deletedAt IS NULL' if soft_deleted else '')
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn)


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
                df[col] = pd.to_datetime(df[col])
    return frames


def load_frames(engine) -> Frames:
    frames = Frames(
        projects=read_table(engine, 'project'), milestones=read_table(engine, 'milestone'),
        deliverables=read_table(engine, 'deliverable'), approvals=read_table(engine, 'approval'),
        comments=read_table(engine, 'comment'), assignees=read_table(engine, 'assignee'),
        initiatives=read_table(engine, 'initiative'),
        links=read_table(engine, 'project_initiatives_initiative', soft_deleted=False),
    )
    return parse_dates(frames)


def resolve_as_of(value=None):
    """The date the pipeline treats as 'now'. None means today; AS_OF_DATE in the environment also works."""
    value = value or os.environ.get('AS_OF_DATE')
    return pd.Timestamp(value) if value else pd.Timestamp.today().normalize()
