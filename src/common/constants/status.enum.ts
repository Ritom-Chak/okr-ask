// Status values copied from the Enterprise Performance and Project services.

export enum FocusAreaStatus {
  ACTIVE = 'Active',
  PLANNED = 'Planned',
  ARCHIVED = 'Archived',
}

export enum StrategyStatus {
  PLANNED = 'Planned',
  ACTIVE = 'Active',
  COMPLETED = 'Completed',
  RETIRED = 'Retired',
}

export enum GoalStatus {
  PLANNED = 'Planned',
  IN_PROGRESS = 'In Progress',
  ACHIEVED = 'Achieved',
  NOT_ACHIEVED = 'Not Achieved',
}

export enum ObjectiveStatus {
  DRAFT = 'Draft',
  COMMITTED = 'Committed',
  IN_PROGRESS = 'In Progress',
  ACHIEVED = 'Achieved',
  ABANDONED = 'Abandoned',
}

export enum KeyResultStatus {
  NOT_STARTED = 'Not Started',
  ON_TRACK = 'On Track',
  AT_RISK = 'At Risk',
  OFF_TRACK = 'Off Track',
  ACHIEVED = 'Achieved',
}

export enum InitiativeStatus {
  PLANNED = 'Planned',
  IN_PROGRESS = 'In Progress',
  ON_HOLD = 'On Hold',
  COMPLETED = 'Completed',
  CANCELLED = 'Cancelled',
}

export enum ProjectStatusEnum {
  NOT_STARTED = 'Not Started',
  IN_PROGRESS = 'In Progress',
  ON_HOLD = 'On Hold',
  CLOSED = 'Closed',
  CANCELLED = 'Cancelled',
  COMPLETED = 'Completed',
  PENDING_BUSINESS = 'Pending Business',
  PROCUREMENT = 'Procurement',
  DELIVERED = 'Delivered',
  ASSESSMENT = 'Assessment',
  PLANNING = 'Planning',
  APPROVED = 'Approved',
  LIVE = 'Live',
}

// In MyPrism the category lives on the ProjectStatus entity. Here it is a column
// on Project so the health rules can read it without an extra table.
export enum ProjectStatusCategory {
  NOT_STARTED = 'NOT STARTED',
  IN_PROGRESS = 'IN PROGRESS',
  ON_HOLD = 'ON HOLD',
  COMPLETED = 'COMPLETED',
  CANCELLED = 'CANCELLED',
}

export enum MilestoneStatus {
  ACHIEVED = 'Achieved',
  DELAYED = 'Delayed',
  IN_PROGRESS = 'In Progress',
  UPCOMING = 'Upcoming',
}

export enum DeliverableStatus {
  TO_DO = 'To Do',
  IN_PROGRESS = 'In Progress',
  REVIEW = 'Review',
  REVISION_NEEDED = 'Revision Needed',
  COMPLETED = 'Completed',
  APPROVED = 'Approved',
}

export enum ApprovalStatus {
  PENDING = 'Pending',
  APPROVED = 'Approved',
  REJECTED = 'Rejected',
}
