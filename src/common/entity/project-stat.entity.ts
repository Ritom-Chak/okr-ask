import {
  Column,
  Entity,
  JoinColumn,
  OneToOne,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { BaseAuditEntity } from './base-audit.entity';
import { Project } from './project.entity';

// Counters the health rules read. Trimmed from MyPrism's ProjectStat:
// the risk and board-detail counters are left out.
@Entity()
export class ProjectStat extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column({ default: 0 })
  toDo: number;

  @Column({ default: 0 })
  inProgress: number;

  @Column({ default: 0 })
  review: number;

  @Column({ default: 0 })
  closed: number;

  @Column({ default: 0 })
  overall: number;

  // Number of overdue actions.
  @Column({ default: 0 })
  overdue: number;

  @Column({ default: 0 })
  unassigned: number;

  @Column({ default: 0 })
  noDueDate: number;

  @Column({ default: 0 })
  dueToday: number;

  @Column({ default: 0 })
  needAttention: number;

  @Column({ default: 0 })
  progress: number;

  @Column({ default: 0 })
  milestoneOverall: number;

  @Column({ default: 0 })
  milestoneAchieved: number;

  @Column({ default: 0 })
  milestoneDelayed: number;

  @Column({ default: 0 })
  deliverableOverall: number;

  @Column({ default: 0 })
  deliverableClosed: number;

  @Column({ default: 0 })
  boardActive: number;

  @Column({ nullable: true })
  projectId: number;

  @OneToOne(() => Project, (project) => project.projectStat, {
    onDelete: 'CASCADE',
  })
  @JoinColumn({ name: 'projectId' })
  project: Project;
}
