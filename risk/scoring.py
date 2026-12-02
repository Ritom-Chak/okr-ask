"""Score every in-progress project as of today, and roll the scores up to each initiative.

The model is trained on the simulated study data (the database has no weekly history of progress or spending to train
on), using only signs that can be worked out from the database. Scores rank projects; they are not exact probabilities."""
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from generator.study.defs import FEATURES
from generator.study.models import labels, matrix

NOT_IN_DATABASE = ('overdue_actions', 'end_date_changes_4w', 'assignee_changes_4w')   # no history in the database
SIZE_FEATURES = ('weeks_elapsed', 'log_planned_budget', 'team_size')                  # database projects are longer and bigger
DB_FEATURES = [f for f in FEATURES if f not in NOT_IN_DATABASE + SIZE_FEATURES]


def train_scoring_model(sim_features):
    train = [r for r in sim_features if r['split'] == 'train']
    test = [r for r in sim_features if r['split'] == 'test']
    model = make_pipeline(SimpleImputer(strategy='median'), StandardScaler(),     # a missing sign counts as typical
                          LogisticRegression(max_iter=2000))                      # no class weights: behaves like a probability
    model.fit(matrix(train, DB_FEATURES), labels(train))
    auc = roc_auc_score(labels(test), model.predict_proba(matrix(test, DB_FEATURES))[:, 1])
    return model, auc


def training_ranges(sim_features):
    """Smallest and largest value of each sign in the simulated training data."""
    X = matrix([r for r in sim_features if r['split'] == 'train'], DB_FEATURES)
    return {f: (float(np.nanmin(X[:, i])), float(np.nanmax(X[:, i]))) for i, f in enumerate(DB_FEATURES)}


def project_signs(frames, owner, as_of, score_categories=('IN PROGRESS',), min_weeks=4):
    """One row per project with its current signs, and the reason when it cannot be scored."""
    P = frames.projects.copy()
    ms, dl, ap = frames.milestones, frames.deliverables, frames.approvals
    P['reason_not_scored'] = None
    P.loc[~P.statusCategory.isin(score_categories), 'reason_not_scored'] = 'status is ' + P.statusCategory.astype(str)
    P.loc[P.reason_not_scored.isna() & (P.startDate.isna() | P.endDate.isna()), 'reason_not_scored'] = 'no start or end date'
    P['weeks_elapsed'] = (as_of - P.startDate).dt.days // 7
    P.loc[P.reason_not_scored.isna() & (P.weeks_elapsed < min_weeks), 'reason_not_scored'] = f'under {min_weeks} weeks in'
    planned = (P.endDate - P.startDate).dt.days.clip(lower=1)
    P['elapsed_frac'] = ((as_of - P.startDate).dt.days / planned).clip(0, 1)

    by_project = lambda f, mask: f[mask].groupby('projectId').size()
    overdue_ms = by_project(ms, (ms.dueDate < as_of) & ms.achievedDate.isna() & (ms.status != 'Achieved'))
    overdue_dl = by_project(dl, (dl.dueDate < as_of) & ~dl.status.isin(['Completed', 'Approved']))
    pending = ap[(ap.status == 'Pending') & (ap.createdAt <= as_of)].copy()
    pending['waiting_days'] = (as_of - pending.createdAt).dt.days
    team = frames.assignees[frames.assignees.entityName == 'Project'].groupby('entityId').userId.nunique()

    P['overdue_milestones'] = P.id.map(overdue_ms).fillna(0)
    P['overdue_deliverables'] = P.id.map(overdue_dl).fillna(0)
    P['pending_approvals'] = P.id.map(pending.groupby('projectId').size()).fillna(0)
    P['oldest_pending_approval_days'] = P.id.map(pending.groupby('projectId').waiting_days.max()).fillna(0)
    P['team_size'] = P.id.map(team)
    P['log_planned_budget'] = np.log(P.totalBudget.where(P.totalBudget > 0))
    P['schedule_slip_days_total'] = (P.revisedEndDate - P.endDate).dt.days.clip(lower=0).fillna(0)
    P['budget_burn_ratio'] = P.actualCostToDate / (P.totalBudget.where(P.totalBudget > 0) * P.elapsed_frac.clip(lower=0.05))
    P['progress_pct'] = P.progress

    o = owner.assign(days_ago=(as_of - owner.createdAt).dt.days) if len(owner) else owner.assign(days_ago=[])
    recent = o[(o.days_ago >= 0) & (o.days_ago < 28)].groupby('project_id').tone.agg(['size', 'mean'])
    before = o[(o.days_ago >= 28) & (o.days_ago < 56)].groupby('project_id').tone.mean()
    P['comment_count_4w'] = P.id.map(recent['size']).fillna(0)
    P['sent_mean_4w'] = P.id.map(recent['mean'])
    P['sent_delta_4w'] = P.sent_mean_4w - P.id.map(before)
    return P


def score_projects(P, model, ranges=None):
    """Risk score and the signs pushing it up, for every project that can be scored."""
    S = P[P.reason_not_scored.isna()].copy()
    if S.empty:
        S['risk'] = []; S['main_drivers'] = []; S['signs_outside_training_range'] = []
        return S
    X = S[DB_FEATURES].replace([np.inf, -np.inf], np.nan).to_numpy(dtype=float)
    S['risk'] = model.predict_proba(X)[:, 1]
    contrib = pd.DataFrame(model[:-1].transform(X) * model[-1].coef_[0], columns=DB_FEATURES, index=S.index)
    S['main_drivers'] = contrib.apply(lambda r: ', '.join(n for n, v in r.nlargest(3).items() if v > 0.05), axis=1)
    if ranges:
        S['signs_outside_training_range'] = [
            ', '.join(f for i, f in enumerate(DB_FEATURES) if not np.isnan(row[i]) and not (ranges[f][0] <= row[i] <= ranges[f][1]))
            for row in X]
    return S


def at_least_one(r):
    return 1 - np.prod(1 - np.asarray(r))


def roll_up(S, frames):
    """Combine scored projects per initiative three ways. A project in several initiatives counts in each."""
    J = (frames.links.merge(S[['id', 'risk']], left_on='projectId', right_on='id')
                     .merge(frames.initiatives[['id', 'title']], left_on='initiativeId', right_on='id', suffixes=('', '_init')))
    if J.empty:
        return pd.DataFrame(columns=['initiativeId', 'initiative', 'projects_scored', 'plain_average', 'worst_project',
                                     'chance_at_least_one_fails'])
    return (J.groupby(['initiativeId', 'title'])
              .agg(projects_scored=('risk', 'size'), plain_average=('risk', 'mean'), worst_project=('risk', 'max'),
                   chance_at_least_one_fails=('risk', at_least_one))
              .reset_index().rename(columns={'title': 'initiative'})
              .sort_values('chance_at_least_one_fails', ascending=False))


def roll_up_levels(S, frames):
    """Today's roll-up for key results and objectives, the same three ways as roll_up does for initiatives.

    A project counts once in each group it belongs to. Returns {level: table sorted by chance at least one fails}."""
    from .hierarchy import group_titles, project_groups
    pairs, titles = project_groups(frames), group_titles(frames)
    out = {}
    for level in ['key result', 'objective']:
        J = pairs[level].merge(S[['id', 'risk']], left_on='project_id', right_on='id')
        if J.empty:
            continue
        t = (J.groupby('group_id').agg(projects_scored=('risk', 'size'), plain_average=('risk', 'mean'),
                                       worst_project=('risk', 'max'), chance_at_least_one_fails=('risk', at_least_one)).reset_index())
        t.insert(1, level.replace(' ', '_'), t.group_id.map(titles[level]))
        out[level] = t.drop(columns='group_id').sort_values('chance_at_least_one_fails', ascending=False).reset_index(drop=True)
    return out
