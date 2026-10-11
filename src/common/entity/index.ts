import { Approval } from './approval.entity';
import { Assignee } from './assignee.entity';
import { Comment } from './comment.entity';
import { CommentSentiment } from './comment-sentiment.entity';
import { Deliverable } from './deliverable.entity';
import { FocusArea } from './focus-area.entity';
import { Goal } from './goal.entity';
import { Initiative } from './initiative.entity';
import { KeyResult } from './key-result.entity';
import { Milestone } from './milestone.entity';
import { Objective } from './objective.entity';
import { OrgUnit } from './org-unit.entity';
import { Project } from './project.entity';
import { ProjectStat } from './project-stat.entity';
import { Strategy } from './strategy.entity';
import { User } from './user.entity';

export {
  Approval,
  Assignee,
  Comment,
  CommentSentiment,
  Deliverable,
  FocusArea,
  Goal,
  Initiative,
  KeyResult,
  Milestone,
  Objective,
  OrgUnit,
  Project,
  ProjectStat,
  Strategy,
  User,
};
export { BaseAuditEntity } from './base-audit.entity';

// Every entity, in one list for TypeORM.
export const ENTITIES = [
  Approval,
  Assignee,
  Comment,
  CommentSentiment,
  Deliverable,
  FocusArea,
  Goal,
  Initiative,
  KeyResult,
  Milestone,
  Objective,
  OrgUnit,
  Project,
  ProjectStat,
  Strategy,
  User,
];
