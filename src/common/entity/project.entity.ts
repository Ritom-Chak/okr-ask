import {
  Column,
  Entity,
  Index,
  JoinColumn,
  JoinTable,
  ManyToMany,
  ManyToOne,
  OneToMany,
  OneToOne,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { ProjectStatusCategory } from '../constants';
import { numericTransformer } from '../transformers/numeric.transformer';
import { Approval } from './approval.entity';
import { BaseAuditEntity } from './base-audit.entity';
import { Deliverable } from './deliverable.entity';
import { Initiative } from './initiative.entity';
import { Milestone } from './milestone.entity';
import { OrgUnit } from './org-unit.entity';
import { ProjectStat } from './project-stat.entity';

@Entity()
export class Project extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column()
  title: string;

  @Column({ nullable: true })
  code: string;

  @Column('mediumtext', { nullable: true })
  description: string;

  // Free status value from ProjectStatusEnum, kept as text like MyPrism.
  @Index()
  @Column({ nullable: true })
  status: string;

  // Category of the status. The health rules read this column.
  @Index()
  @Column({
    type: 'enum',
    enum: ProjectStatusCategory,
    default: ProjectStatusCategory.NOT_STARTED,
  })
  statusCategory: ProjectStatusCategory;

  @Column({ nullable: true })
  priority: string;

  @Column({ type: 'text', nullable: true })
  type: string;

  @Index()
  @Column({ nullable: true })
  orgUnitId: number;

  @Column({ nullable: true })
  orgUnitName: string;

  // Financial information
  @Column({ nullable: true })
  currencyIsoCode: string;

  @Column({
    type: 'decimal',
    precision: 15,
    scale: 2,
    default: 0,
    transformer: numericTransformer,
  })
  totalBudget: number;

  @Column({
    type: 'decimal',
    precision: 15,
    scale: 2,
    default: 0,
    transformer: numericTransformer,
  })
  approvedBudget: number;

  @Column({
    type: 'decimal',
    precision: 15,
    scale: 2,
    default: 0,
    transformer: numericTransformer,
  })
  actualCostToDate: number;

  @Column({
    type: 'decimal',
    precision: 15,
    scale: 2,
    default: 0,
    transformer: numericTransformer,
  })
  forecastAtCompletion: number;

  // Stored health label (Healthy, Needs Attention, At Risk) or null.
  // The generator computes it with the same rules as MyPrism's project dashboard.
  @Index()
  @Column({ nullable: true })
  health: string;

  @Column({ nullable: true })
  overallRiskLevel: string;

  // Schedule
  @Column({ nullable: true })
  startDate: Date;

  @Column({ nullable: true })
  endDate: Date;

  @Column({ nullable: true })
  actualEndDate: Date;

  @Column({ nullable: true })
  revisedEndDate: Date;

  @Column({ default: 0 })
  progress: number;

  @ManyToOne(() => OrgUnit, { nullable: true })
  @JoinColumn({ name: 'orgUnitId' })
  orgUnit: OrgUnit;

  @OneToMany(() => Milestone, (milestone) => milestone.project)
  milestones: Milestone[];

  @OneToMany(() => Deliverable, (deliverable) => deliverable.project)
  deliverables: Deliverable[];

  @OneToMany(() => Approval, (approval) => approval.project)
  approvals: Approval[];

  @OneToOne(() => ProjectStat, (projectStat) => projectStat.project)
  projectStat: ProjectStat;

  @ManyToMany(() => Initiative, (initiative) => initiative.projects)
  @JoinTable()
  initiatives: Initiative[];
}
