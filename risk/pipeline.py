"""The whole study in one call, so the CLI, the notebook and the tests all run the same code."""
from dataclasses import dataclass, field

import pandas as pd

from . import checks, hierarchy, panel as panel_mod, scoring, study, tone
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
    bootstrap: int = 1000

    def __post_init__(self):
        if self.horizon_days < 7: raise ValueError('horizon_days must be at least 7')
        if self.folds < 2: raise ValueError('folds must be at least 2')
        if self.repeats < 1: raise ValueError('repeats must be at least 1')
        if not 0 < self.flag_share < 1: raise ValueError('flag_share must be between 0 and 1')
        if self.bootstrap < 100: raise ValueError('bootstrap must be at least 100')
        if self.min_weeks_elapsed < 0: raise ValueError('min_weeks_elapsed cannot be negative')
        if isinstance(self.score_categories, str): self.score_categories = (self.score_categories,)


@dataclass
class Result:
    as_of: pd.Timestamp
    counts: dict
    panel: pd.DataFrame = None
    panel_summary: dict = None
    rules: pd.DataFrame = None
    phase2: pd.DataFrame = None
    phase3: pd.DataFrame = None
    phase3_levels: pd.DataFrame = None     # initiative, key result and objective
    phase3_tests: pd.DataFrame = None      # significance of each method against the plain average
    hierarchy_scores: dict = None          # today's key result and objective roll-ups
    scores: pd.DataFrame = None
    not_scored: pd.DataFrame = None
    initiative_scores: pd.DataFrame = None
    scoring_check_auc: float = None
    quality: pd.DataFrame = None
    notes: list = field(default_factory=list)


def run(engine, as_of=None, settings: Settings = None, frames=None, sim=None, text_model=None) -> Result:
    s = settings or Settings()
    as_of = resolve_as_of(as_of)
    frames = frames if frames is not None else load_frames(engine)
    frames, quality = checks.clean(frames, as_of)
    res = Result(as_of=as_of, counts=frames.counts(), quality=quality)

    sim_features, sim_comments = sim or tone.simulated_data(s.train_preset)
    text_model = text_model or tone.train_tone_model(sim_comments)
    owner = tone.comments_by_project(frames, text_model)

    # Phase 1
    res.panel = panel_mod.weekly_table(frames, owner, as_of, s.horizon_days)
    if len(res.panel):
        res.panel_summary = panel_mod.summarize(res.panel)
        res.rules = study.rule_table(res.panel)
        # Phase 2 and 3 need enough history; say so instead of failing the whole run
        try:
            res.phase2, oof = study.run_phase2(res.panel, s.folds, s.repeats, s.flag_share)
            res.notes += res.phase2.attrs.get('notes', [])
            try:
                res.phase3 = study.run_phase3(res.panel, frames.links, oof, s.repeats)
            except ValueError as exc:
                res.notes.append(f'Phase 3 skipped: {exc}')
            try:
                res.phase3_levels, res.phase3_tests, level_notes = hierarchy.run_levels(
                    res.panel, frames, oof, s.repeats, n_boot=s.bootstrap)
                res.notes += level_notes
            except ValueError as exc:
                res.notes.append(f'Hierarchy roll-up skipped: {exc}')
        except ValueError as exc:
            res.notes.append(f'Phase 2 and 3 skipped: {exc}')
    else:
        res.notes.append('No project has 4 weeks of history with a milestone due in the following 4 weeks.')

    # Today's scores
    model, res.scoring_check_auc = scoring.train_scoring_model(sim_features)
    P = scoring.project_signs(frames, owner, as_of, s.score_categories, s.min_weeks_elapsed)
    res.scores = scoring.score_projects(P, model, scoring.training_ranges(sim_features)).sort_values('risk', ascending=False)
    res.not_scored = P[P.reason_not_scored.notna()].groupby('reason_not_scored').size().rename('projects').to_frame()
    res.initiative_scores = scoring.roll_up(res.scores, frames)
    res.hierarchy_scores = scoring.roll_up_levels(res.scores, frames)
    return res


def save(res: Result, out_dir):
    from pathlib import Path
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    for name, df in [('data_quality', res.quality), ('weekly_table', res.panel), ('phase2_results', res.phase2), ('phase3_results', res.phase3), ('phase3_levels', res.phase3_levels), ('phase3_tests', res.phase3_tests),
                     ('project_scores', res.scores), ('initiative_scores', res.initiative_scores)]:
        if df is not None:
            df.to_csv(out / f'{name}.csv')
    for level, df in (res.hierarchy_scores or {}).items():
        df.to_csv(out / f"{level.replace(' ', '_')}_scores.csv", index=False)
    (out / 'summary.md').write_text(summary_markdown(res))
    return out


def _fmt(df):
    return df.round(3).to_string() if df is not None else '(not available)'


def summary_markdown(res: Result):
    lines = [f'# Risk pipeline run, as of {res.as_of.date()}', '', f'Rows used: {res.counts}', '']
    if res.quality is not None and (res.quality.rows > 0).any():
        lines += ['## Data quality', '```', res.quality[res.quality.rows > 0].to_string(), '```', '']
    if res.panel_summary:
        lines += ['## Phase 1: weekly table', '```', pd.Series(res.panel_summary).to_string(), '```', '',
                  '### Rules', '```', _fmt(res.rules), '```', '']
    lines += ['## Phase 2: which signs predict trouble', '```', _fmt(res.phase2), '```', '',
              '## Phase 3: roll-up to the initiative', '```', _fmt(res.phase3), '```', '',
              '### Up the hierarchy (initiative, key result, objective)', '```', _fmt(res.phase3_levels), '```', '',
              '### Is a method really better than the plain average? (paired bootstrap over groups, Holm-adjusted)', '```',
              _fmt(res.phase3_tests), '```', '']
    n = len(res.scores) if res.scores is not None else 0
    lines += [f'## Today\'s scores: {n} projects scored', '```',
              _fmt(res.scores[['id', 'title', 'risk', 'main_drivers']].head(15)) if n else '(none)', '```', '']
    if res.notes:
        lines += ['## Notes', *[f'- {n_}' for n_ in res.notes], '']
    return '\n'.join(lines)
