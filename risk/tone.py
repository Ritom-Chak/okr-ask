"""Comment tone. The text model learns tone from the simulated study comments, then reads database comments."""
import pandas as pd

from . import ROOT
from generator.study.defs import preset
from generator.study.export import generate
from generator.study.experiment import load_run, with_model_sentiment
from generator.study.sentiment import make_model


def simulated_data(preset_name='default'):
    """The simulated study data used to train models. Generated once, then reused from data/study."""
    data_dir = ROOT / 'data' / 'study' / f'live-{preset_name}'
    if not (data_dir / 'features_weekly.csv').exists():
        generate(preset(preset_name), data_dir)
    features, outcomes, comments = load_run(data_dir)
    features, _ = with_model_sentiment(features, comments)
    return features, comments


def train_tone_model(sim_comments):
    train = [c for c in sim_comments if c['split'] == 'train']
    return make_model().fit([c['message'] for c in train], [float(c['intended_score']) for c in train])


def comments_by_project(frames, text_model):
    """Every comment on a project, its milestones or its deliverables, tagged with project_id and tone."""
    c = frames.comments
    parts = [
        c[c.entityName == 'Project'].assign(project_id=lambda d: d.entityId),
        c[c.entityName == 'Milestone'].merge(frames.milestones[['id', 'projectId']], left_on='entityId',
                                            right_on='id', suffixes=('', '_m')).assign(project_id=lambda d: d.projectId),
        c[c.entityName == 'Deliverable'].merge(frames.deliverables[['id', 'projectId']], left_on='entityId',
                                              right_on='id', suffixes=('', '_d')).assign(project_id=lambda d: d.projectId),
    ]
    owner = pd.concat([p for p in parts if len(p)] or parts[:1])
    owner = owner[owner.project_id.isin(frames.projects.id)].copy()
    owner['tone'] = text_model.predict(owner.message.astype(str).tolist()) if len(owner) else []
    return owner
