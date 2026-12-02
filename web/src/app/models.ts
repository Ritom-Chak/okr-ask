// Shapes returned by the NestJS API (/nlq/projects and its children). Dates arrive as ISO strings.
export interface Milestone {
  id: number;
  projectId: number;
  title: string;
  description?: string;
  status?: string;
  startDate?: string;
  endDate?: string;
  dueDate?: string;
  achievedDate?: string;
  progress: number;
  priority?: string;
}

export interface Deliverable {
  id: number;
  projectId: number;
  title: string;
  description?: string;
  status?: string;
  startDate?: string;
  endDate?: string;
  dueDate?: string;
  priority?: string;
  milestoneId?: number;
}

export interface Approval {
  id: number;
  projectId: number;
  title: string;
  status?: string;
  decidedAt?: string;
  requestedById?: number;
}

export interface Project {
  id: number;
  title: string;
  code?: string;
  description?: string;
  status?: string;
  statusCategory?: string;
  priority?: string;
  type?: string;
  orgUnitName?: string;
  currencyIsoCode?: string;
  totalBudget: number;
  actualCostToDate: number;
  health?: string;
  startDate?: string;
  endDate?: string;
  progress: number;
  milestones?: Milestone[];
  deliverables?: Deliverable[];
  approvals?: Approval[];
}

export interface Page<T> {
  data: T[];
  total: number;
  page: number;
  limit: number;
}

export type ChildPath = 'milestones' | 'deliverables' | 'approvals';
export type Row = Record<string, any>;

export interface Comment {
  id: number;
  message: string;
  entityName: 'Project' | 'Milestone' | 'Deliverable';
  entityId: number;
  userId?: number;
  name: string;
  email: string;
  createdAt: string;
}

export interface User {
  id: number;
  name: string;
  email: string;
  initials?: string;
  userType?: string;
  isActive: boolean;
  orgUnitId?: number;
  orgUnitName?: string;
}
