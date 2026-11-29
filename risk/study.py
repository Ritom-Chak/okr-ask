"""Phase 2 (which signs predict trouble) and Phase 3 (roll-up to the initiative), on the weekly table from the database."""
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


def check_enough_data(panel):
    if len(panel) < 50 or panel.y_4w.nunique() < 2 or panel.y_4w.sum() < 10:
        raise ValueError(f'Not enough history for the study: {len(panel)} weeks, {int(panel.y_4w.sum())} trouble weeks. '
                         'It needs at least 50 weeks and 10 trouble weeks.')


def run_phase2(panel, folds=5, repeats=5, flag_share=0.10):
    """Every week is scored by a model that never saw that week's project. Returns (results table, out-of-sample scores)."""
    check_enough_data(panel)
    y = panel.y_4w.to_numpy()
    oof = {}
    for seed in range(repeats):
        fold = panel.project_id.map(project_folds(panel.project_id, seed, folds)).to_numpy()
        for gname, cols in GROUPS.items():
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
    return results.loc[[m for m in MODEL_ORDER if m in results.index]], oof


def noisy_or(p):
    """Chance that at least one project gets into trouble, treating projects as independent."""
    return 1 - np.prod(1 - np.asarray(p))


def run_phase3(panel, links, oof, repeats=5, base=BASE_MODEL):
    """Compare ways of combining project risks into one initiative risk per week. An initiative has trouble in a week
    when at least one of its projects does. One-project initiatives are skipped."""
    link = links[['projectId', 'initiativeId']].drop_duplicates()
    week_start = panel.week.dt.to_period('W').dt.start_time
    out = []
    for seed in range(repeats):
        d = panel[['project_id', 'y_4w']].assign(week_start=week_start, p=oof[(base, seed)])
        j = d.merge(link, left_on='project_id', right_on='projectId')
        t = (j.groupby(['initiativeId', 'week_start'])
              .agg(n_projects=('p', 'size'), average=('p', 'mean'), worst=('p', 'max'), at_least_one=('p', noisy_or),
                   y=('y_4w', 'max')).reset_index())
        t = t[t.n_projects >= 2]
        if t.empty or t.y.nunique() < 2:
            raise ValueError('Not enough initiatives with 2 or more projects and trouble to compare roll-ups.')
        for name in ['average', 'worst', 'at_least_one']:
            out.append(dict(seed=seed, method=name, roc_auc=roc_auc_score(t.y, t[name]),
                            pr_auc=average_precision_score(t.y, t[name]), n=len(t), base_rate=t.y.mean()))
    res = (pd.DataFrame(out).groupby('method')
             .agg(roc_auc=('roc_auc', 'mean'), roc_sd=('roc_auc', 'std'), pr_auc=('pr_auc', 'mean'), pr_sd=('pr_auc', 'std'),
                  initiative_weeks=('n', 'first'), base_rate=('base_rate', 'first')))
    return res.loc[['average', 'worst', 'at_least_one']].rename(
        index={'average': 'plain average', 'worst': 'worst project', 'at_least_one': 'chance at least one fails'})
