"""Tests on a tiny hand-made database. They check the logic, not model quality."""
import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from risk import panel, scoring, study
from risk.db import Frames, load_frames, parse_dates, read_table

AS_OF = pd.Timestamp('2026-06-01')
D = pd.Timestamp


def frames_one_project():
    projects = pd.DataFrame([dict(id=1, title='P', statusCategory='IN PROGRESS', startDate=D('2026-01-01'),
                                  endDate=D('2026-12-31'), revisedEndDate=D('2026-12-31'), totalBudget=100.0,
                                  actualCostToDate=50.0, progress=40, orgUnitName='X', status='x', health=None)])
    milestones = pd.DataFrame([
        dict(id=1, projectId=1, dueDate=D('2026-02-20'), achievedDate=D('2026-02-18'), status='Achieved'),
        dict(id=2, projectId=1, dueDate=D('2026-03-20'), achievedDate=D('2026-04-05'), status='Achieved'),   # 16 days late
        dict(id=3, projectId=1, dueDate=D('2026-04-20'), achievedDate=pd.NaT, status='Delayed'),             # never achieved
        dict(id=4, projectId=1, dueDate=D('2026-05-10'), achievedDate=D('2026-05-09'), status='Achieved'),
    ])
    approvals = pd.DataFrame(columns=['id', 'projectId', 'status', 'createdAt', 'decidedAt'])
    for c in ['createdAt', 'decidedAt']:
        approvals[c] = pd.to_datetime(approvals[c])
    empty = lambda cols: pd.DataFrame(columns=cols)
    return Frames(projects, milestones, empty(['id', 'projectId', 'dueDate', 'status']), approvals,
                  empty(['id', 'message', 'entityName', 'entityId', 'createdAt']), empty(['entityName', 'entityId', 'userId']),
                  pd.DataFrame(columns=['id', 'title']), pd.DataFrame(columns=['projectId', 'initiativeId']))


def owner_empty():
    return pd.DataFrame(columns=['project_id', 'createdAt', 'tone'])


def test_trouble_label_only_looks_forward():
    p = panel.weekly_table(frames_one_project(), owner_empty(), AS_OF)
    p = p.set_index('week')
    # a week shortly before the late milestone (due 2026-03-20) is followed by trouble
    assert p.loc[D('2026-02-26'), 'y_4w'] == 1
    # a week where only the on-time milestone is due next is calm
    assert p.loc[D('2026-01-29'), 'y_4w'] == 0


def test_signs_use_only_what_was_known_that_week():
    p = panel.weekly_table(frames_one_project(), owner_empty(), AS_OF).set_index('week')
    # milestone 3 was due 2026-04-20 and never achieved: overdue from then on, not before
    assert p.loc[D('2026-04-16'), 'overdue_ms'] == 0
    assert p.loc[D('2026-04-23'), 'overdue_ms'] == 1


def test_weeks_with_unknown_future_are_dropped():
    p = panel.weekly_table(frames_one_project(), owner_empty(), AS_OF)
    assert (p.week + pd.Timedelta(days=28) <= AS_OF).all()
    assert p.y_4w.isin([0, 1]).all()


def test_noisy_or_and_roll_up():
    assert study.noisy_or([0.5, 0.5]) == pytest.approx(0.75)
    S = pd.DataFrame(dict(id=[1, 2], risk=[0.1, 0.5]))
    fr = frames_one_project()
    fr.links = pd.DataFrame(dict(projectId=[1, 2], initiativeId=[7, 7]))
    fr.initiatives = pd.DataFrame(dict(id=[7], title=['Init']))
    r = scoring.roll_up(S, fr).iloc[0]
    assert r.plain_average == pytest.approx(0.3) and r.worst_project == pytest.approx(0.5)
    assert r.chance_at_least_one_fails == pytest.approx(0.55)


def test_project_not_scored_has_a_reason():
    fr = frames_one_project()
    fr.projects.loc[0, 'statusCategory'] = 'COMPLETED'
    P = scoring.project_signs(fr, owner_empty(), AS_OF)
    assert P.loc[0, 'reason_not_scored'] == 'status is COMPLETED'


def test_study_refuses_when_history_is_too_thin():
    thin = panel.weekly_table(frames_one_project(), owner_empty(), AS_OF)
    with pytest.raises(ValueError):
        study.run_phase2(thin)


def test_load_frames_skips_soft_deleted_rows(tmp_path):
    eng = create_engine(f'sqlite:///{tmp_path / "t.db"}')
    # Plain SQL, not DataFrame.to_sql, so the test also runs on SQLAlchemy 1.4
    with eng.begin() as conn:
        conn.execute(text('CREATE TABLE project (id INTEGER, title TEXT, deletedAt TEXT)'))
        conn.execute(text("INSERT INTO project VALUES (1, 'a', NULL), (2, 'b', '2026-01-01')"))
    assert list(read_table(eng, 'project').id) == [1]
