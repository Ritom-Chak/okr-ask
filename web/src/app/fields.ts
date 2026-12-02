import { ChildPath, Row } from './models';

// Field lists for the forms. Option values copy the enums in src/common/constants/status.enum.ts.
export type FieldType = 'text' | 'textarea' | 'select' | 'date' | 'number' | 'milestone' | 'user' | 'bool' | 'ref';

export interface Field {
  key: string;
  label: string;
  type: FieldType;
  options?: string[];
  refs?: { id: number; label: string }[];   // for type 'ref': a pick from other rows
  required?: boolean;
  max?: number;
}

export interface PanelConfig {
  path: ChildPath;
  title: string;
  noun: string;
  fields: Field[];
  columns: string[];
}

const PRIORITY = ['Critical', 'High', 'Medium', 'Low'];
const PROJECT_TYPES = [
  'Internal', 'External', 'Capital', 'BAU', 'Maintenance', 'Implementation',
  'Research and Development', 'Regulatory', 'Migration',
];
const PROJECT_STATUS = [
  'Not Started', 'Planning', 'Assessment', 'Pending Business', 'Approved', 'In Progress',
  'Procurement', 'Live', 'On Hold', 'Completed', 'Delivered', 'Closed', 'Cancelled',
];

export const PROJECT_FIELDS: Field[] = [
  { key: 'title', label: 'Title', type: 'text', required: true },
  { key: 'code', label: 'Code', type: 'text' },
  { key: 'status', label: 'Status', type: 'select', options: PROJECT_STATUS },
  { key: 'priority', label: 'Priority', type: 'select', options: PRIORITY },
  { key: 'type', label: 'Type', type: 'select', options: PROJECT_TYPES },
  { key: 'progress', label: 'Progress %', type: 'number', max: 100 },
  { key: 'startDate', label: 'Start date', type: 'date' },
  { key: 'endDate', label: 'End date', type: 'date' },
  { key: 'totalBudget', label: 'Total budget', type: 'number' },
  { key: 'actualCostToDate', label: 'Cost to date', type: 'number' },
  { key: 'currencyIsoCode', label: 'Currency (3 letters)', type: 'text' },
  { key: 'description', label: 'Description', type: 'textarea' },
];

export const USER_FIELDS: Field[] = [
  { key: 'name', label: 'Name', type: 'text', required: true },
  { key: 'email', label: 'Email', type: 'text', required: true },
  { key: 'userType', label: 'Type', type: 'text' },
  { key: 'isActive', label: 'Active', type: 'bool' },
  { key: 'orgUnitId', label: 'Org unit id', type: 'number' },
];

export const OBJECTIVE_FIELDS: Field[] = [
  { key: 'title', label: 'Title', type: 'text', required: true },
  { key: 'status', label: 'Status', type: 'select', options: ['Draft', 'Committed', 'In Progress', 'Achieved', 'Abandoned'] },
  { key: 'period', label: 'Period (year)', type: 'text' },
  { key: 'startDate', label: 'Start date', type: 'date' },
  { key: 'endDate', label: 'End date', type: 'date' },
  { key: 'description', label: 'Description', type: 'textarea' },
];

export const KEY_RESULT_FIELDS: Field[] = [
  { key: 'title', label: 'Title', type: 'text', required: true },
  { key: 'objectiveId', label: 'Objective', type: 'ref' },
  { key: 'status', label: 'Status', type: 'select', options: ['Not Started', 'On Track', 'At Risk', 'Off Track', 'Achieved'] },
  { key: 'progress', label: 'Progress %', type: 'number', max: 100 },
  { key: 'measurementType', label: 'Measure', type: 'text' },
  { key: 'unitOfMeasure', label: 'Unit', type: 'text' },
  { key: 'baselineValue', label: 'Baseline', type: 'number' },
  { key: 'targetValue', label: 'Target', type: 'number' },
  { key: 'currentValue', label: 'Current', type: 'number' },
  { key: 'period', label: 'Period (year)', type: 'text' },
  { key: 'startDate', label: 'Start date', type: 'date' },
  { key: 'endDate', label: 'End date', type: 'date' },
  { key: 'description', label: 'Description', type: 'textarea' },
];

export const INITIATIVE_FIELDS: Field[] = [
  { key: 'title', label: 'Title', type: 'text', required: true },
  { key: 'status', label: 'Status', type: 'select', options: ['Planned', 'In Progress', 'On Hold', 'Completed', 'Cancelled'] },
  { key: 'priority', label: 'Priority', type: 'select', options: PRIORITY },
  { key: 'phase', label: 'Phase', type: 'text' },
  { key: 'domain', label: 'Domain', type: 'text' },
  { key: 'period', label: 'Period (year)', type: 'text' },
  { key: 'startDate', label: 'Start date', type: 'date' },
  { key: 'endDate', label: 'End date', type: 'date' },
  { key: 'description', label: 'Description', type: 'textarea' },
];

export const MILESTONES: PanelConfig = {
  path: 'milestones',
  title: 'Milestones',
  noun: 'milestone',
  columns: ['title', 'status', 'dueDate', 'achievedDate', 'progress'],
  fields: [
    { key: 'title', label: 'Title', type: 'text', required: true },
    { key: 'status', label: 'Status', type: 'select', options: ['Upcoming', 'In Progress', 'Delayed', 'Achieved'] },
    { key: 'priority', label: 'Priority', type: 'select', options: PRIORITY },
    { key: 'progress', label: 'Progress %', type: 'number', max: 100 },
    { key: 'startDate', label: 'Start date', type: 'date' },
    { key: 'endDate', label: 'End date', type: 'date' },
    { key: 'dueDate', label: 'Due date', type: 'date' },
    { key: 'achievedDate', label: 'Achieved date', type: 'date' },
    { key: 'description', label: 'Description', type: 'textarea' },
  ],
};

export const DELIVERABLES: PanelConfig = {
  path: 'deliverables',
  title: 'Deliverables',
  noun: 'deliverable',
  columns: ['title', 'status', 'dueDate', 'milestoneId', 'priority'],
  fields: [
    { key: 'title', label: 'Title', type: 'text', required: true },
    { key: 'status', label: 'Status', type: 'select', options: ['To Do', 'In Progress', 'Review', 'Revision Needed', 'Completed', 'Approved'] },
    { key: 'priority', label: 'Priority', type: 'select', options: PRIORITY },
    { key: 'milestoneId', label: 'Milestone', type: 'milestone' },
    { key: 'startDate', label: 'Start date', type: 'date' },
    { key: 'endDate', label: 'End date', type: 'date' },
    { key: 'dueDate', label: 'Due date', type: 'date' },
    { key: 'description', label: 'Description', type: 'textarea' },
  ],
};

export const APPROVALS: PanelConfig = {
  path: 'approvals',
  title: 'Approvals',
  noun: 'approval',
  columns: ['title', 'status', 'requestedById', 'decidedAt'],
  fields: [
    { key: 'title', label: 'Title', type: 'text', required: true },
    { key: 'status', label: 'Status', type: 'select', options: ['Pending', 'Approved', 'Rejected'] },
    { key: 'requestedById', label: 'Requested by', type: 'user' },
    { key: 'decidedAt', label: 'Decided on', type: 'date' },
  ],
};

// Turns a row from the API into form values (dates cut to YYYY-MM-DD, null to empty).
export function toForm(row: Row, fields: Field[]): Row {
  const out: Row = {};
  for (const f of fields) {
    const v = row[f.key];
    if (v === null || v === undefined) out[f.key] = f.type === 'milestone' || f.type === 'user' || f.type === 'ref' ? null : f.type === 'bool' ? true : '';
    else out[f.key] = f.type === 'date' ? String(v).slice(0, 10) : v;
  }
  return out;
}

// Turns form values into the request body. Empty fields are left out, so the API keeps its value.
export function toPayload(values: Row, fields: Field[]): Row {
  const out: Row = {};
  for (const f of fields) {
    const v = values[f.key];
    if (v === '' || v === null || v === undefined) continue;
    out[f.key] = f.type === 'number' || f.type === 'milestone' || f.type === 'user' || f.type === 'ref' ? Number(v) : v;
  }
  return out;
}
