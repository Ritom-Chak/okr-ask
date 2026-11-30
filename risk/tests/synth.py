"""Synthetic database frames for tests: bad projects slip milestones more often, so a real signal exists to recover."""
import numpy as np
import pandas as pd

from risk.db import Frames

D = pd.Timestamp


class StubTone:
    """Stands in for the text model so tests do not need the simulated data."""
    def predict(self, texts):
        return np.zeros(len(texts))


def make_frames(n=120, seed=0, with_comments=False, start='2025-01-01'):
    r = np.random.default_rng(seed); st = D(start)
    P, M, A, C = [], [], [], []
    mid = aid = cid = 1
    for i in range(1, n + 1):
        s = st + pd.Timedelta(days=int(r.integers(0, 200))); e = s + pd.Timedelta(days=int(r.integers(250, 500)))
        P.append(dict(id=i, title=f'P{i}', statusCategory='IN PROGRESS', startDate=s, endDate=e, revisedEndDate=e,
                      totalBudget=1e5, actualCostToDate=4e4, progress=40, orgUnitName='X', status='x', health=None))
        bad = r.random() < 0.3
        for k in range(1, 7):
            due = s + pd.Timedelta(days=45 * k)
            late = int(r.integers(5, 30)) if (bad and r.random() < 0.6) else -2
            M.append(dict(id=mid, projectId=i, dueDate=due, achievedDate=due + pd.Timedelta(days=late), status='Achieved')); mid += 1
            if bad:   # bad projects also leave an approval hanging before a milestone
                A.append(dict(id=aid, projectId=i, status='Approved', createdAt=due - pd.Timedelta(days=20),
                              decidedAt=due - pd.Timedelta(days=int(r.integers(2, 14))))); aid += 1
            if with_comments:
                C.append(dict(id=cid, message='update', entityName='Project', entityId=i,
                              createdAt=due - pd.Timedelta(days=int(r.integers(1, 25))))); cid += 1
    cols = lambda c: pd.DataFrame(columns=c)
    approvals = pd.DataFrame(A) if A else cols(['id', 'projectId', 'status', 'createdAt', 'decidedAt'])
    comments = pd.DataFrame(C) if C else cols(['id', 'message', 'entityName', 'entityId', 'createdAt'])
    links = pd.DataFrame(dict(projectId=list(range(1, n + 1)), initiativeId=[1 + i // 3 for i in range(n)]))
    return Frames(pd.DataFrame(P), pd.DataFrame(M), cols(['id', 'projectId', 'dueDate', 'status']), approvals, comments,
                  cols(['entityName', 'entityId', 'userId']), pd.DataFrame(dict(id=range(1, n // 3 + 2), title='I')), links)


def empty_owner():
    return pd.DataFrame(columns=['project_id', 'createdAt', 'tone'])
