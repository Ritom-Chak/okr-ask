export enum Priority {
  CRITICAL = 'Critical',
  HIGH = 'High',
  MEDIUM = 'Medium',
  LOW = 'Low',
}

export enum ProjectType {
  INTERNAL = 'Internal',
  EXTERNAL = 'External',
  CAPITAL = 'Capital',
  BAU = 'BAU',
  MAINTENANCE = 'Maintenance',
  IMPLEMENTATION = 'Implementation',
  RESEARCH_AND_DEVELOPMENT = 'Research and Development',
  REGULATORY = 'Regulatory',
  MIGRATION = 'Migration',
}

// Role of a user on an entity. Combines the Enterprise Performance roles
// (Owner, Contributor, Stakeholder) and the Project roles (Member, Sponsor,
// Business Partner).
export enum UserRole {
  OWNER = 'Owner',
  CONTRIBUTOR = 'Contributor',
  MEMBER = 'Member',
  STAKEHOLDER = 'Stakeholder',
  SPONSOR = 'Sponsor',
  BUSINESS_PARTNER = 'Business Partner',
}

// Health labels produced by the project health rules. Severity order:
// Healthy < Needs Attention < At Risk.
export enum HealthStatus {
  HEALTHY = 'Healthy',
  NEEDS_ATTENTION = 'Needs Attention',
  AT_RISK = 'At Risk',
}

// Entities that comments and assignees can attach to (polymorphic link through
// entityName + entityId, as in MyPrism).
export enum EntityName {
  FOCUS_AREA = 'FocusArea',
  STRATEGY = 'Strategy',
  GOAL = 'Goal',
  OBJECTIVE = 'Objective',
  KEY_RESULT = 'KeyResult',
  INITIATIVE = 'Initiative',
  PROJECT = 'Project',
  MILESTONE = 'Milestone',
  DELIVERABLE = 'Deliverable',
}

export enum SentimentLabel {
  POSITIVE = 'Positive',
  NEUTRAL = 'Neutral',
  NEGATIVE = 'Negative',
}
