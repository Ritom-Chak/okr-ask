import { ProjectStatusCategory, ProjectStatusEnum } from '@app/common';

// Same grouping the generator uses (see generator/vocab.py PROJECT_STATUS_BY_CATEGORY).
const CATEGORY_BY_STATUS: Record<string, ProjectStatusCategory> = {
  [ProjectStatusEnum.NOT_STARTED]: ProjectStatusCategory.NOT_STARTED,
  [ProjectStatusEnum.PENDING_BUSINESS]: ProjectStatusCategory.NOT_STARTED,
  [ProjectStatusEnum.ASSESSMENT]: ProjectStatusCategory.NOT_STARTED,
  [ProjectStatusEnum.PLANNING]: ProjectStatusCategory.NOT_STARTED,
  [ProjectStatusEnum.APPROVED]: ProjectStatusCategory.NOT_STARTED,
  [ProjectStatusEnum.IN_PROGRESS]: ProjectStatusCategory.IN_PROGRESS,
  [ProjectStatusEnum.PROCUREMENT]: ProjectStatusCategory.IN_PROGRESS,
  [ProjectStatusEnum.LIVE]: ProjectStatusCategory.IN_PROGRESS,
  [ProjectStatusEnum.ON_HOLD]: ProjectStatusCategory.ON_HOLD,
  [ProjectStatusEnum.COMPLETED]: ProjectStatusCategory.COMPLETED,
  [ProjectStatusEnum.DELIVERED]: ProjectStatusCategory.COMPLETED,
  [ProjectStatusEnum.CLOSED]: ProjectStatusCategory.COMPLETED,
  [ProjectStatusEnum.CANCELLED]: ProjectStatusCategory.CANCELLED,
};

const DEFAULT_STATUS_FOR_CATEGORY: Record<ProjectStatusCategory, string> = {
  [ProjectStatusCategory.NOT_STARTED]: ProjectStatusEnum.NOT_STARTED,
  [ProjectStatusCategory.IN_PROGRESS]: ProjectStatusEnum.IN_PROGRESS,
  [ProjectStatusCategory.ON_HOLD]: ProjectStatusEnum.ON_HOLD,
  [ProjectStatusCategory.COMPLETED]: ProjectStatusEnum.COMPLETED,
  [ProjectStatusCategory.CANCELLED]: ProjectStatusEnum.CANCELLED,
};

export function categoryOf(status?: string): ProjectStatusCategory | undefined {
  return status ? CATEGORY_BY_STATUS[status] : undefined;
}

export function defaultStatusFor(category: ProjectStatusCategory): string {
  return DEFAULT_STATUS_FOR_CATEGORY[category];
}
