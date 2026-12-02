"""Data-quality checks and cleaning. Dirty rows are never fatal: each is reported with what the pipeline does about it."""
import pandas as pd

from .db import Frames, parse_dates


def clean(frames: Frames, as_of):
    """Return (cleaned frames, report). Cleaning only removes or blanks rows that cannot be used; the database is untouched."""
    frames = parse_dates(frames)
    P, M, D, A, C, L = frames.projects.copy(), frames.milestones.copy(), frames.deliverables.copy(), \
        frames.approvals.copy(), frames.comments.copy(), frames.links.copy()
    report = []

    def note(check, n, action):
        report.append(dict(check=check, rows=int(n), what_the_pipeline_does=action))

    bad = P.startDate.notna() & P.endDate.notna() & (P.endDate < P.startDate)
    note('projects with end date before start date', bad.sum(), 'dates ignored (project not studied or scored)')
    P.loc[bad, ['startDate', 'endDate']] = pd.NaT
    note('projects with no start or end date', (P.startDate.isna() | P.endDate.isna()).sum() - bad.sum(),
         'not studied or scored')
    dup = P.id.duplicated()
    note('duplicate project ids', dup.sum(), 'first row kept'); P = P[~dup]

    note('milestones with no due date', M.dueDate.isna().sum(), 'ignored'); M = M[M.dueDate.notna()]
    orphan = ~M.projectId.isin(P.id)
    note('milestones pointing at a missing project', orphan.sum(), 'ignored'); M = M[~orphan]
    future = M.achievedDate > as_of
    note('milestones achieved after the as-of date', future.sum(), 'treated as not yet achieved')
    M.loc[future, 'achievedDate'] = pd.NaT

    orphan = ~D.projectId.isin(P.id)
    note('deliverables pointing at a missing project', orphan.sum(), 'ignored'); D = D[~orphan]

    orphan = ~A.projectId.isin(P.id)
    note('approvals pointing at a missing project', orphan.sum(), 'ignored'); A = A[~orphan]
    backwards = A.decidedAt.notna() & (A.decidedAt < A.createdAt)
    note('approvals decided before they were created', backwards.sum(), 'decision date set to the created date')
    A.loc[backwards, 'decidedAt'] = A.loc[backwards, 'createdAt']
    undecided = A.decidedAt.isna() & (A.status != 'Pending')
    note('approvals with a decision status but no decision date', undecided.sum(), 'kept as waiting until the as-of date; check the data')

    note('comments with no date', C.createdAt.isna().sum(), 'ignored'); C = C[C.createdAt.notna()]
    note('comments dated after the as-of date', (C.createdAt > as_of).sum(), 'ignored for this as-of date')

    dup = L.duplicated(['projectId', 'initiativeId'])
    note('duplicate project-initiative links', dup.sum(), 'counted once'); L = L[~dup]
    missing = ~L.projectId.isin(P.id) | ~L.initiativeId.isin(frames.initiatives.id)
    note('links to a missing project or initiative', missing.sum(), 'ignored'); L = L[~missing]

    # Higher levels of the hierarchy: bad rows are dropped so the roll-up never counts a project through a broken link
    K, O, KL = frames.key_results.copy(), frames.objectives.copy(), frames.kr_links.copy()
    dup = KL.duplicated(['initiativeId', 'keyResultId'])
    note('duplicate initiative-key result links', dup.sum(), 'counted once'); KL = KL[~dup]
    missing = ~KL.initiativeId.isin(frames.initiatives.id) | ~KL.keyResultId.isin(K.id)
    note('initiative-key result links to a missing initiative or key result', missing.sum(), 'ignored'); KL = KL[~missing]
    no_obj = K.objectiveId.notna() & ~K.objectiveId.isin(O.id)
    note('key results pointing at a missing objective', no_obj.sum(), 'left out of the objective roll-up')
    K.loc[no_obj, 'objectiveId'] = pd.NA

    cleaned = Frames(P, M, D, A, C, frames.assignees, frames.initiatives, L, K, O, KL)
    return cleaned, pd.DataFrame(report).set_index('check')
