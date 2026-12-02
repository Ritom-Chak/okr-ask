"""Phase 3 up the whole hierarchy: project -> initiative -> key result -> objective, with a significance test.

A group's projects are the distinct projects linked to it (through its initiatives for key results and objectives).
A project is counted once inside a group, and in every group it belongs to, so it can appear in several key results."""
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.metrics import average_precision_score, roc_auc_score

from .study import BASE_MODEL, group_week_table

LEVELS = ['initiative', 'key result', 'objective']
METHODS = {'average': 'plain average', 'worst': 'worst project', 'at_least_one': 'chance at least one fails'}
_EMPTY = pd.DataFrame(columns=['project_id', 'group_id'])


def project_groups(frames):
    """For each level, the (project_id, group_id) pairs, each pair once."""
    ini = frames.links.rename(columns={'projectId': 'project_id', 'initiativeId': 'group_id'})[['project_id', 'group_id']]
    ini = ini.drop_duplicates()
    kr = (ini.merge(frames.kr_links.rename(columns={'initiativeId': 'group_id', 'keyResultId': 'kr'}), on='group_id')
             [['project_id', 'kr']].drop_duplicates().rename(columns={'kr': 'group_id'}))
    obj = (kr.merge(frames.key_results[['id', 'objectiveId']].rename(columns={'id': 'group_id'}), on='group_id')
             .dropna(subset=['objectiveId']))
    obj = obj[['project_id', 'objectiveId']].drop_duplicates().rename(columns={'objectiveId': 'group_id'})
    return {'initiative': ini if len(ini) else _EMPTY, 'key result': kr if len(kr) else _EMPTY,
            'objective': obj if len(obj) else _EMPTY}


def group_titles(frames):
    """For each level, a Series group id -> title."""
    return {'initiative': frames.initiatives.set_index('id').title,
            'key result': frames.key_results.set_index('id').title if len(frames.key_results) else pd.Series(dtype=object),
            'objective': frames.objectives.set_index('id').title if len(frames.objectives) else pd.Series(dtype=object)}


def auc(y, score):
    """ROC-AUC by ranks (fast enough to bootstrap). NaN when only one class is present."""
    n1 = int(y.sum()); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    return (rankdata(score)[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def paired_bootstrap(t, method, versus='average', n_boot=1000, seed=0):
    """Difference in ROC-AUC (method minus versus) with a 95% interval and p-value.

    Whole groups are resampled, not single weeks, because the weeks of one group are not independent.
    Both methods are scored on the same resample (paired). p-value: twice the smaller tail of the resampled differences."""
    y = t.y.to_numpy(dtype=int); a = t[method].to_numpy(); b = t[versus].to_numpy()
    rows = [np.flatnonzero(m) for m in (t.group_id.to_numpy() == g for g in t.group_id.unique())]
    observed = auc(y, a) - auc(y, b)
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        idx = np.concatenate([rows[i] for i in rng.integers(0, len(rows), len(rows))])
        da, db = auc(y[idx], a[idx]), auc(y[idx], b[idx])
        if not (np.isnan(da) or np.isnan(db)):
            diffs.append(da - db)
    d = np.array(diffs)
    if len(d) < max(20, n_boot // 2):
        return dict(auc_diff=observed, ci_low=np.nan, ci_high=np.nan, p_value=np.nan, groups=len(rows))
    p = min(1.0, 2 * min((d <= 0).mean(), (d >= 0).mean()))
    return dict(auc_diff=observed, ci_low=np.percentile(d, 2.5), ci_high=np.percentile(d, 97.5), p_value=p, groups=len(rows))


def holm(p_values):
    """Holm adjustment for several comparisons at once (NaN stays NaN)."""
    p = np.asarray(p_values, dtype=float); out = np.full(len(p), np.nan)
    order = [i for i in np.argsort(p) if not np.isnan(p[i])]
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (len(order) - rank) * p[i])
        out[i] = min(1.0, running)
    return out


def run_levels(panel, frames, oof, repeats=5, base=None, n_boot=1000, seed=0):
    """Compare the three roll-up methods at every level that has enough groups.

    Returns (levels, tests, notes). levels: ROC-AUC and PR-AUC of each method per level, mean and spread over repeats.
    tests: each method against the plain average per level, as a paired bootstrap over groups, Holm-adjusted across all rows.
    The test uses each project's out-of-sample risk averaged over the repeats."""
    if base is None:
        base = BASE_MODEL if any(k[0] == BASE_MODEL for k in oof) else 'project signs / logistic'
    pairs, notes, level_rows, test_rows = project_groups(frames), [], [], []
    for level in LEVELS:
        pr = pairs[level]
        if pr.empty:
            notes.append(f'No {level} level: no links from projects to {level}s were found.')
            continue
        tables = [group_week_table(panel, pr, oof[(base, s)]) for s in range(repeats)]
        t0 = tables[0]
        if t0.empty or t0.y.nunique() < 2:
            notes.append(f'No {level} level: too few {level}s with 2 or more projects, or no trouble among them.')
            continue
        for s, t in enumerate(tables):
            for m, label in METHODS.items():
                level_rows.append(dict(level=level, method=label, seed=s, roc_auc=roc_auc_score(t.y, t[m]),
                                       pr_auc=average_precision_score(t.y, t[m]), group_weeks=len(t),
                                       groups=t.group_id.nunique(), base_rate=t.y.mean()))
        mean_p = np.mean([oof[(base, s)] for s in range(repeats)], axis=0)
        t = group_week_table(panel, pr, mean_p)
        for m in ['worst', 'at_least_one']:
            test_rows.append(dict(level=level, comparison=f'{METHODS[m]} vs plain average',
                                  **paired_bootstrap(t, m, 'average', n_boot, seed)))
    if not level_rows:
        raise ValueError('No level of the hierarchy has enough projects and trouble to compare roll-ups.')
    levels = (pd.DataFrame(level_rows).groupby(['level', 'method'], sort=False)
                .agg(roc_auc=('roc_auc', 'mean'), roc_sd=('roc_auc', 'std'), pr_auc=('pr_auc', 'mean'), pr_sd=('pr_auc', 'std'),
                     groups=('groups', 'first'), group_weeks=('group_weeks', 'first'), base_rate=('base_rate', 'first')))
    tests = pd.DataFrame(test_rows).set_index(['level', 'comparison'])
    tests['p_adjusted'] = holm(tests.p_value.to_numpy())
    tests['significant'] = np.where(tests.p_adjusted.isna(), 'n/a', np.where(tests.p_adjusted < 0.05, 'yes', 'no'))
    levels.attrs['base_model'] = base
    return levels, tests, notes
