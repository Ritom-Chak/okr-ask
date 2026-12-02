"""Phase 2 (which signs predict trouble) and Phase 3 (roll-up to the initiative), on the weekly table from the database."""
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .panel import STRUCT, TEXT

GROUPS = {'project signs': STRUCT, 'comments only': TEXT, 'combined': STRUCT + TEXT}
MODEL_ORDER = ['rules / loose', 'rules / strict', 'project signs / logistic', 'project signs / boosting',
               'comments only / logistic', 'comments only / boosting', 'combined / logistic', 'combined / boosting']
BASE_MODEL = 'combined / logistic'


def rule_loose(d):
    return ((d.overdue_ms >= 1) | (d.pend >= 1)).astype(int)


def rule_strict(d):
    return ((d.overdue_ms >= 2) | (d.pend_old > 7)).astype(int)


def rule_table(panel):
    def row(flag):
        y = panel.y_4w
        return dict(warns_on=f'{flag.mean():.1%} of weeks', catches=f'{flag[y == 1].mean():.1%} of trouble',
                    false_alarms=f'{flag[y == 0].mean():.1%} of calm weeks')
    return pd.DataFrame({'loose rule': row(rule_loose(panel)), 'strict rule': row(rule_strict(panel))}).T


def make_model(kind):
    if kind == 'logistic':
        return make_pipeline(SimpleImputer(strategy='median'), StandardScaler(), LogisticRegression(max_iter=2000))
    return make_pipeline(SimpleImputer(strategy='median'),
                         HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=150, random_state=0))


def recall_at_top(score, y, share):
    k = max(int(round(len(y) * share)), 1)
    return y[np.argsort(-score, kind='stable')[:k]].sum() / max(y.sum(), 1)


def project_folds(project_ids, seed, folds):
    ids = pd.Series(sorted(set(project_ids))).sample(frac=1, random_state=seed).reset_index(drop=True)
    return {pid: i % folds for i, pid in enumerate(ids)}


MIN_WEEKS, MIN_TROUBLE_WEEKS, MIN_TROUBLE_PROJECTS = 50, 10, 5


def check_enough_data(panel):
    trouble_projects = int(panel.groupby('project_id').y_4w.max().sum()) if len(panel) else 0
    if len(panel) < MIN_WEEKS or panel.y_4w.sum() < MIN_TROUBLE_WEEKS or trouble_projects < MIN_TROUBLE_PROJECTS:
        raise ValueError(f'Not enough history for the study: {len(panel)} weeks, {int(panel.y_4w.sum())} trouble weeks, '
                         f'{trouble_projects} projects with trouble. It needs at least {MIN_WEEKS} weeks, '
                         f'{MIN_TROUBLE_WEEKS} trouble weeks and {MIN_TROUBLE_PROJECTS} projects with trouble.')


def usable_groups(panel):
    """Drop comment-based models when there are (almost) no comments, instead of reporting meaningless numbers."""
    notes = []
    has_comments = (panel.comment_count_4w > 0).mean() >= 0.05 and panel.sent_mean_4w.notna().any()
    groups = dict(GROUPS)
    if not has_comments:
        groups = {'project signs': STRUCT}
        notes.append('Fewer than 5% of project-weeks have comments, so the comments-only and combined models were skipped.')
    return groups, notes


def run_phase2(panel, folds=5, repeats=5, flag_share=0.10):
    """Every week is scored by a model that never saw that week's project. Returns (results table, out-of-sample scores).
    results.attrs['notes'] lists anything that was skipped and why."""
    check_enough_data(panel)
    trouble_projects = int(panel.groupby('project_id').y_4w.max().sum())
    folds = max(2, min(folds, panel.project_id.nunique(), trouble_projects))   # every fold should hold some trouble
    groups, notes = usable_groups(panel)
    y = panel.y_4w.to_numpy()
    oof = {}
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Skipping features without any observed values')
        for seed in range(repeats):
            fold = panel.project_id.map(project_folds(panel.project_id, seed, folds)).to_numpy()
            for gname, cols in groups.items():
                for kind in ['logistic', 'boosting']:
                    s = np.zeros(len(panel))
                    for f in range(folds):
                        tr, te = fold != f, fold == f
                        if y[tr].sum() == 0 or te.sum() == 0:
                            continue
                        s[te] = make_model(kind).fit(panel.loc[tr, cols], y[tr]).predict_proba(panel.loc[te, cols])[:, 1]
                    oof[(f'{gname} / {kind}', seed)] = s
    rows = []
    for name in sorted({k[0] for k in oof}):
        r = np.array([(roc_auc_score(y, oof[(name, s)]), average_precision_score(y, oof[(name, s)]),
                       recall_at_top(oof[(name, s)], y, flag_share)) for s in range(repeats)])
        rows.append((name, *r.mean(0), *r.std(0)))
    for name, flag in {'rules / loose': rule_loose(panel), 'rules / strict': rule_strict(panel)}.items():
        rows.append((name, roc_auc_score(y, flag), average_precision_score(y, flag), np.nan, 0, 0, 0))
    results = pd.DataFrame(rows, columns=['model', 'roc_auc', 'pr_auc', 'caught_in_top10pct', 'roc_sd', 'pr_sd', 'caught_sd']).set_index('model')
    results = results.loc[[m for m in MODEL_ORDER if m in results.index]]
    results.attrs['notes'] = notes
    return results, oof


def noisy_or(p):
    """Chance that at least one project gets into trouble, treating projects as independent."""
    return 1 - np.prod(1 - np.asarray(p))


def group_week_table(panel, pairs, p, min_projects=2):
    """One row per group (initiative, key result or objective) and calendar week.

    pairs: project_id, group_id (each pair once, so a project is counted once per group).
    p: a risk per panel row. A group has trouble in a week when at least one of its projects does.
    Groups with fewer than min_projects projects in that week are left out."""
    d = panel[['project_id', 'y_4w']].assign(week_start=panel.week.dt.to_period('W').dt.start_time, p=np.asarray(p))
    j = d.merge(pairs[['project_id', 'group_id']].drop_duplicates(), on='project_id')
    t = (j.groupby(['group_id', 'week_start'])
          .agg(n_projects=('p', 'size'), average=('p', 'mean'), worst=('p', 'max'), at_least_one=('p', noisy_or),
               y=('y_4w', 'max')).reset_index())
    return t[t.n_projects >= min_projects]


def run_phase3(panel, links, oof, repeats=5, base=None):
    """Compare ways of combining project risks into one initiative risk per week. An initiative has trouble in a week
    when at least one of its projects does. One-project initiatives are skipped."""
    if base is None:
        base = BASE_MODEL if any(k[0] == BASE_MODEL for k in oof) else 'project signs / logistic'
    pairs = links[['projectId', 'initiativeId']].drop_duplicates().rename(columns={'projectId': 'project_id', 'initiativeId': 'group_id'})
    out = []
    for seed in range(repeats):
        t = group_week_table(panel, pairs, oof[(base, seed)])
        if t.empty or t.y.nunique() < 2:
            raise ValueError('Not enough initiatives with 2 or more projects and trouble to compare roll-ups.')
        for name in ['average', 'worst', 'at_least_one']:
            out.append(dict(seed=seed, method=name, roc_auc=roc_auc_score(t.y, t[name]),
                            pr_auc=average_precision_score(t.y, t[name]), n=len(t), base_rate=t.y.mean()))
    res = (pd.DataFrame(out).groupby('method')
             .agg(roc_auc=('roc_auc', 'mean'), roc_sd=('roc_auc', 'std'), pr_auc=('pr_auc', 'mean'), pr_sd=('pr_auc', 'std'),
                  initiative_weeks=('n', 'first'), base_rate=('base_rate', 'first')))
    res = res.loc[['average', 'worst', 'at_least_one']]
    res.attrs['base_model'] = base
    return res.rename(
        index={'average': 'plain average', 'worst': 'worst project', 'at_least_one': 'chance at least one fails'})
