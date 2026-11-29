"""Phase 1: rebuild one row per project per week from the dates in the database.

Trouble in a week = a milestone due in the following `horizon_days` was achieved late, or has still not been achieved.
Weeks with no milestone due in that window have no answer (y_4w is NaN) and are dropped by `weekly_table`.
Only information that existed on the week's date is used for the signs, so nothing leaks from the future."""
import numpy as np
import pandas as pd

STRUCT = ['elapsed_frac', 'due_next', 'overdue_ms', 'late_recent', 'pend', 'pend_old', 'rejected_8w']
TEXT = ['comment_count_4w', 'sent_mean_4w', 'sent_delta_4w']


def build_panel(frames, owner, as_of, horizon_days=28):
    H = pd.Timedelta(days=horizon_days)
    ms = dict(tuple(frames.milestones.groupby('projectId')))
    ap = dict(tuple(frames.approvals.groupby('projectId')))
    cm = dict(tuple(owner.groupby('project_id'))) if len(owner) else {}
    rows = []
    for _, p in frames.projects.dropna(subset=['startDate', 'endDate']).iterrows():
        m = ms.get(p.id, frames.milestones.iloc[0:0]); a = ap.get(p.id, frames.approvals.iloc[0:0]); c = cm.get(p.id)
        plan = max((p.endDate - p.startDate).days, 1)
        t = p.startDate + pd.Timedelta(days=28)                   # start once there are 4 weeks of history
        while t + H <= as_of and t <= p.endDate:                  # stop when the next window is not yet known
            due = m[(m.dueDate > t) & (m.dueDate <= t + H)]
            slipped = (due.achievedDate > due.dueDate) | due.achievedDate.isna()
            waiting = a[(a.createdAt <= t) & (a.decidedAt.isna() | (a.decidedAt > t))]
            row = dict(project_id=p.id, week=t, y_4w=(int(slipped.any()) if len(due) else np.nan),
                       elapsed_frac=min((t - p.startDate).days / plan, 1), due_next=len(due),
                       overdue_ms=int(((m.dueDate <= t) & (m.achievedDate.isna() | (m.achievedDate > t))).sum()),
                       late_recent=int(((m.achievedDate > m.dueDate) & (m.achievedDate <= t)
                                        & (m.achievedDate > t - 2 * H)).sum()),
                       pend=len(waiting), pend_old=int((t - waiting.createdAt).dt.days.max()) if len(waiting) else 0,
                       rejected_8w=int(((a.status == 'Rejected') & (a.decidedAt <= t) & (a.decidedAt > t - 2 * H)).sum()))
            if c is not None:
                now = c[(c.createdAt <= t) & (c.createdAt > t - H)].tone
                before = c[(c.createdAt <= t - H) & (c.createdAt > t - 2 * H)].tone
                row.update(comment_count_4w=len(now), sent_mean_4w=now.mean() if len(now) else np.nan,
                           sent_delta_4w=(now.mean() - before.mean()) if len(now) and len(before) else np.nan)
            else:
                row.update(comment_count_4w=0, sent_mean_4w=np.nan, sent_delta_4w=np.nan)
            rows.append(row)
            t += pd.Timedelta(days=7)
    return pd.DataFrame(rows)


def weekly_table(frames, owner, as_of, horizon_days=28):
    """Only weeks where the 4-week answer is known."""
    panel = build_panel(frames, owner, as_of, horizon_days)
    if panel.empty:
        return panel
    panel = panel.dropna(subset=['y_4w']).reset_index(drop=True)
    panel['y_4w'] = panel.y_4w.astype(int)
    return panel


def summarize(panel):
    return {'project-weeks with a known answer': len(panel), 'projects': int(panel.project_id.nunique()),
            'projects that had trouble at some point': int(panel.groupby('project_id').y_4w.max().sum()),
            'trouble weeks': int(panel.y_4w.sum()), 'share of weeks followed by trouble': round(panel.y_4w.mean(), 3)}
