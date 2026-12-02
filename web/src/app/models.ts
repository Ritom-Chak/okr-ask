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

// Objective > key result > initiative > project, from GET /nlq/hierarchy.
export interface TreeProject { id: number; title: string; status?: string; health?: string }
export interface TreeInitiative { id: number; title: string; status?: string; projects: TreeProject[] }
export interface TreeKeyResult { id: number; title: string; status?: string; progress?: number; initiatives: TreeInitiative[] }
export interface TreeObjective { id: number; title: string; status?: string; keyResults: TreeKeyResult[] }
export interface Hierarchy {
  objectives: TreeObjective[];
  keyResultsWithoutObjective: { id: number; title: string; status?: string }[];
  initiativesWithoutKeyResult: TreeInitiative[];
}
export interface InitiativeRef { id: number; title: string; status?: string }
export type Level = 'objectives' | 'key-results' | 'initiatives';
