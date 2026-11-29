"""The whole study in one call, so the CLI, the notebook and the tests all run the same code."""
from dataclasses import dataclass, field

import pandas as pd

from . import panel as panel_mod, scoring, study, tone
from .db import load_frames, resolve_as_of


@dataclass
class Settings:
    horizon_days: int = 28
    folds: int = 5
    repeats: int = 5
    flag_share: float = 0.10
    score_categories: tuple = ('IN PROGRESS',)
    min_weeks_elapsed: int = 4
    train_preset: str = 'default'


@dataclass
class Result:
    as_of: pd.Timestamp
    counts: dict
    panel: pd.DataFrame = None
    panel_summary: dict = None
    rules: pd.DataFrame = None
    phase2: pd.DataFrame = None
    phase3: pd.DataFrame = None
    scores: pd.DataFrame = None
    not_scored: pd.DataFrame = None
    initiative_scores: pd.DataFrame = None
    scoring_check_auc: float = None
    notes: list = field(default_factory=list)


def run(engine, as_of=None, settings: Settings = None, frames=None, sim=None) -> Result:
    s = settings or Settings()
    as_of = resolve_as_of(as_of)
    frames = frames or load_frames(engine)
    res = Result(as_of=as_of, counts=frames.counts())

    sim_features, sim_comments = sim or tone.simulated_data(s.train_preset)
    text_model = tone.train_tone_model(sim_comments)
    owner = tone.comments_by_project(frames, text_model)

    # Phase 1
    res.panel = panel_mod.weekly_table(frames, owner, as_of, s.horizon_days)
    if len(res.panel):
        res.panel_summary = panel_mod.summarize(res.panel)
        res.rules = study.rule_table(res.panel)
        # Phase 2 and 3 need enough history; say so instead of failing the whole run
        try:
            res.phase2, oof = study.run_phase2(res.panel, s.folds, s.repeats, s.flag_share)
            res.phase3 = study.run_phase3(res.panel, frames.links, oof, s.repeats)
        except ValueError as exc:
            res.notes.append(str(exc))
    else:
        res.notes.append('No project has 4 weeks of history with a milestone due in the following 4 weeks.')

    # Today's scores
    model, res.scoring_check_auc = scoring.train_scoring_model(sim_features)
    P = scoring.project_signs(frames, owner, as_of, s.score_categories, s.min_weeks_elapsed)
    res.scores = scoring.score_projects(P, model).sort_values('risk', ascending=False)
    res.not_scored = P[P.reason_not_scored.notna()].groupby('reason_not_scored').size().rename('projects').to_frame()
    res.initiative_scores = scoring.roll_up(res.scores, frames)
    return res


def save(res: Result, out_dir):
    from pathlib import Path
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    for name, df in [('weekly_table', res.panel), ('phase2_results', res.phase2), ('phase3_results', res.phase3),
                     ('project_scores', res.scores), ('initiative_scores', res.initiative_scores)]:
        if df is not None:
            df.to_csv(out / f'{name}.csv')
    (out / 'summary.md').write_text(summary_markdown(res))
    return out


def _fmt(df):
    return df.round(3).to_string() if df is not None else '(not available)'


def summary_markdown(res: Result):
    lines = [f'# Risk pipeline run, as of {res.as_of.date()}', '', f'Rows read: {res.counts}', '']
    if res.panel_summary:
        lines += ['## Phase 1: weekly table', '```', pd.Series(res.panel_summary).to_string(), '```', '',
                  '### Rules', '```', _fmt(res.rules), '```', '']
    lines += ['## Phase 2: which signs predict trouble', '```', _fmt(res.phase2), '```', '',
              '## Phase 3: roll-up to the initiative', '```', _fmt(res.phase3), '```', '']
    n = len(res.scores) if res.scores is not None else 0
    lines += [f'## Today\'s scores: {n} projects scored', '```',
              _fmt(res.scores[['id', 'title', 'risk', 'main_drivers']].head(15)) if n else '(none)', '```', '']
    if res.notes:
        lines += ['## Notes', *[f'- {n_}' for n_ in res.notes], '']
    return '\n'.join(lines)
