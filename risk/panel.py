"""Phase 1: rebuild one row per project per week from the dates in the database.

Trouble in a week = a milestone due in the following `horizon_days` was achieved late, or has still not been achieved.
Weeks with no milestone due in that window have no answer (y_4w is NaN) and are dropped by `weekly_table`.
Only information that existed on the week's date is used for the signs, so nothing leaks from the future."""
import numpy as np
import pandas as pd

STRUCT = ['elapsed_frac', 'due_next', 'overdue_ms', 'late_recent', 'pend', 'pend_old', 'rejected_8w']
TEXT = ['comment_count_4w', 'sent_mean_4w', 'sent_delta_4w']


def _days(a, b):
    """(a - b) in days as floats, for datetime64 arrays."""
    return (a - b) / np.timedelta64(1, 'D')


def build_panel(frames, owner, as_of, horizon_days=28):
    """All weeks of every project at once (vectorised per project), so it stays fast with thousands of projects."""
    H = np.timedelta64(horizon_days, 'D'); W = np.timedelta64(7, 'D'); DAY = np.timedelta64(1, 'D')
    asof = np.datetime64(as_of, 'ns')
    ms = dict(tuple(frames.milestones.groupby('projectId')))
    ap = dict(tuple(frames.approvals.groupby('projectId')))
    cm = dict(tuple(owner.groupby('project_id'))) if len(owner) else {}
    frames_out = []
    for p in frames.projects.dropna(subset=['startDate', 'endDate']).itertuples():
        start, end = np.datetime64(p.startDate, 'ns'), np.datetime64(p.endDate, 'ns')
        last = min(end, asof - H)
        first = start + 4 * W
        if last < first:
            continue
        T = first + W * np.arange(int(_days(last, first) // 7) + 1)               # one date per week
        m = ms.get(p.id); a = ap.get(p.id); c = cm.get(p.id)
        n = len(T)
        out = dict(project_id=np.full(n, p.id), week=T, elapsed_frac=np.minimum(_days(T, start) / max(_days(end, start), 1), 1.0))

        if m is not None and len(m):
            due = m.dueDate.to_numpy('datetime64[ns]')[None, :]; ach = m.achievedDate.to_numpy('datetime64[ns]')[None, :]
            t = T[:, None]; missing = np.isnat(ach); late = ~missing & (ach > due)
            in_window = (due > t) & (due <= t + H)
            out['y_4w'] = np.where(in_window.any(1), (in_window & (late | missing)).any(1).astype(float), np.nan)
            out['due_next'] = in_window.sum(1)
            out['overdue_ms'] = ((due <= t) & (missing | (ach > t))).sum(1)
            out['late_recent'] = (late & (ach <= t) & (ach > t - 2 * H)).sum(1)
        else:
            out.update(y_4w=np.full(n, np.nan), due_next=np.zeros(n, int), overdue_ms=np.zeros(n, int), late_recent=np.zeros(n, int))

        if a is not None and len(a):
            cr = a.createdAt.to_numpy('datetime64[ns]')[None, :]; de = a.decidedAt.to_numpy('datetime64[ns]')[None, :]
            t = T[:, None]; waiting = (cr <= t) & (np.isnat(de) | (de > t))
            out['pend'] = waiting.sum(1)
            out['pend_old'] = np.where(waiting, _days(t, cr), 0).max(1).astype(int)
            rejected = (a.status == 'Rejected').to_numpy()[None, :]
            out['rejected_8w'] = (rejected & (de <= t) & (de > t - 2 * H)).sum(1)
        else:
            out.update(pend=np.zeros(n, int), pend_old=np.zeros(n, int), rejected_8w=np.zeros(n, int))

        if c is not None and len(c):
            cd = c.createdAt.to_numpy('datetime64[ns]')[None, :]; tone = c.tone.to_numpy(float)[None, :]; t = T[:, None]
            now = (cd <= t) & (cd > t - H); before = (cd <= t - H) & (cd > t - 2 * H)
            n_now, n_before = now.sum(1), before.sum(1)
            with np.errstate(invalid='ignore', divide='ignore'):
                mean_now = np.where(n_now > 0, (tone * now).sum(1) / n_now, np.nan)
                mean_before = np.where(n_before > 0, (tone * before).sum(1) / n_before, np.nan)
            out.update(comment_count_4w=n_now, sent_mean_4w=mean_now, sent_delta_4w=mean_now - mean_before)
        else:
            out.update(comment_count_4w=np.zeros(n, int), sent_mean_4w=np.full(n, np.nan), sent_delta_4w=np.full(n, np.nan))
        frames_out.append(pd.DataFrame(out))
    cols = ['project_id', 'week', 'y_4w', 'elapsed_frac', 'due_next', 'overdue_ms', 'late_recent', 'pend', 'pend_old',
            'rejected_8w', 'comment_count_4w', 'sent_mean_4w', 'sent_delta_4w']
    return pd.concat(frames_out, ignore_index=True)[cols] if frames_out else pd.DataFrame(columns=cols)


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
