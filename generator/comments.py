"""Hand-written comment templates, grouped by how positive or negative they are.

Each template has a topic tag (what the comment is about) so questions like
"which projects mention vendor delays" have answers. Placeholders:
{subject} the entity title, {dep} a team or vendor, {n} a small number,
{person} a first name, {days} a number of days.
"""

from __future__ import annotations

import random

# (topic, text)
VERY_NEGATIVE = [
    ('schedule', "Honestly don't see how we make the date for {subject}. {dep} still hasn't delivered."),
    ('vendor', 'Vendor delayed again on {subject}. This is the {n}th time and nobody is giving us a firm date.'),
    ('resources', "We are badly understaffed on {subject}. Two people left and we have no replacements."),
    ('budget', 'Costs on {subject} are way over what was approved. We need a decision this week or work stops.'),
    ('quality', 'Test results for {subject} are poor. {n} critical defects open and the fixes keep breaking other parts.'),
    ('approvals', "Still waiting on {dep} to approve {subject}. It has been blocked for {days} days and escalation is not working."),
    ('scope', 'Scope on {subject} keeps changing every week. The team is demoralised and nothing is getting finished.'),
    ('schedule', "We missed the deadline on {subject}. Not sure we can recover without cutting scope or adding people."),
    ('vendor', "{dep} has gone quiet on {subject}. Escalated twice, no response. This could sink the plan."),
    ('resources', 'Team is burnt out. {subject} is getting worse, not better, and I do not see relief coming.'),
    ('quality', 'Failed the review again for {subject}. Rework is huge and the date is clearly unrealistic.'),
    ('budget', 'No budget left for {subject} and we still have {n} items to deliver. We need help.'),
]

NEGATIVE = [
    ('schedule', 'Slight slip on {subject}, waiting on {dep} to confirm the new dates.'),
    ('vendor', '{dep} is late with their part of {subject}. Following up daily.'),
    ('resources', 'Short of capacity on {subject} this sprint, {person} is covering two streams.'),
    ('budget', 'Spend on {subject} is trending a bit above plan. Reviewing options.'),
    ('quality', 'Found {n} defects in {subject} during testing. Fixing now, may affect the date.'),
    ('approvals', 'Approval for {subject} is taking longer than expected. Chasing {dep}.'),
    ('scope', 'New requests keep coming in for {subject}. Need to agree what is in and out.'),
    ('schedule', 'We are a few days behind on {subject}. Not critical yet but worth watching.'),
    ('vendor', 'Not happy with the pace from {dep} on {subject}. Raised it in the weekly call.'),
    ('resources', 'Lost a key person on {subject} last week. Handover is slow.'),
    ('quality', 'Review comments on {subject} were tough. More work needed before sign-off.'),
    ('approvals', 'Still no response from {dep} on {subject}. Sent a reminder.'),
]

NEUTRAL = [
    ('status', 'Status update on {subject}: work continues as planned, nothing to flag.'),
    ('status', 'Weekly check-in for {subject} done. {n} items in progress.'),
    ('status', 'Met with {dep} about {subject}. Agreed next steps, notes shared.'),
    ('status', 'Updated the plan for {subject}. No change to dates.'),
    ('status', '{person} is picking up the next tasks on {subject}.'),
    ('status', 'Reviewed risks for {subject}. Two open, both being tracked.'),
    ('status', 'Documentation for {subject} is in progress, review scheduled next week.'),
    ('status', 'Sync with stakeholders on {subject} went fine. A couple of questions to follow up.'),
    ('status', 'Started the next phase of {subject}. Kickoff notes are in the shared folder.'),
    ('status', 'Waiting for the next build of {subject}. Expected mid-week.'),
    ('status', 'No blockers on {subject} right now.'),
    ('status', 'Budget for {subject} is in line with plan so far.'),
]

POSITIVE = [
    ('progress', 'Good progress on {subject} this week, the team is on track.'),
    ('progress', '{subject}: {n} items closed since last update. Looking solid.'),
    ('vendor', '{dep} delivered their part of {subject} ahead of schedule.'),
    ('quality', 'Testing for {subject} went well. Only minor issues found and already fixed.'),
    ('approvals', 'Approval for {subject} came through quickly. Thanks {dep}.'),
    ('progress', 'Demo of {subject} landed well with stakeholders. Positive feedback overall.'),
    ('resources', 'New team member joined {subject} and is already contributing.'),
    ('budget', 'Spend on {subject} is slightly under plan. Good position to absorb surprises.'),
    ('progress', 'On track for the next milestone on {subject}. Confident about the date.'),
    ('scope', 'Scope for {subject} is agreed and stable. Team is focused.'),
    ('progress', 'Great collaboration with {dep} on {subject} this sprint.'),
    ('quality', 'No open critical defects on {subject}. Quality is where we want it.'),
]

VERY_POSITIVE = [
    ('progress', 'Fantastic result on {subject}! Delivered early and customers are already happy.'),
    ('progress', '{subject} is ahead of plan by {days} days. Brilliant effort from the whole team.'),
    ('quality', 'Zero defects in the release of {subject}. Outstanding work by {person} and team.'),
    ('vendor', 'Excellent support from {dep} on {subject}. They went above and beyond.'),
    ('progress', 'We hit the milestone on {subject} with room to spare. Very proud of the team.'),
    ('budget', '{subject} came in well under budget. Great discipline from everyone.'),
    ('progress', 'Stakeholders loved the outcome of {subject}. Best feedback we have had this year.'),
    ('resources', 'Team morale on {subject} is excellent. Everyone is motivated and delivering.'),
    ('progress', 'Big win: {subject} is live and performing better than expected.'),
    ('approvals', 'Leadership approved the next phase of {subject} without changes. Great confidence.'),
]

BANDS = [
    (-1.01, -0.55, VERY_NEGATIVE),
    (-0.55, -0.15, NEGATIVE),
    (-0.15, 0.30, NEUTRAL),
    (0.30, 0.65, POSITIVE),
    (0.65, 1.01, VERY_POSITIVE),
]


def sentiment_label(score: float) -> str:
    """Label used when summarising intended scores. Mirrors the later model's labels."""
    if score <= -0.2:
        return 'Negative'
    if score >= 0.2:
        return 'Positive'
    return 'Neutral'


def make_comment(
    rng: random.Random,
    score: float,
    subject: str,
    dep: str,
    person: str,
    preferred_topic: str | None = None,
) -> tuple[str, str]:
    """Return (text, topic) for a comment with the given intended sentiment."""
    for low, high, pool in BANDS:
        if low <= score < high:
            break
    candidates = pool
    if preferred_topic and rng.random() < 0.5:
        matching = [t for t in pool if t[0] == preferred_topic]
        if matching:
            candidates = matching
    topic, template = rng.choice(candidates)
    text = template.format(
        subject=subject,
        dep=dep,
        person=person,
        n=rng.randint(2, 9),
        days=rng.randint(3, 21),
    )
    # Light variation so identical templates do not look copy-pasted.
    if rng.random() < 0.12:
        text = text[0].lower() + text[1:]
    if rng.random() < 0.08:
        text = text.rstrip('.') + '.. will update soon.'
    return text, topic
