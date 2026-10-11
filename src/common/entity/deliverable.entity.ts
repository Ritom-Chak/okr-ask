import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToOne,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { BaseAuditEntity } from './base-audit.entity';
import { Milestone } from './milestone.entity';
import { Project } from './project.entity';

@Entity()
export class Deliverable extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column()
  title: string;

  @Column('text', { nullable: true })
  description: string;

  // Value from DeliverableStatus, kept as text like MyPrism.
  @Index()
  @Column({ nullable: true })
  status: string;

  @Column({ nullable: true })
  startDate: Date;

  @Column({ nullable: true })
  endDate: Date;

  @Index()
  @Column({ nullable: true })
  dueDate: Date;

  @Column({ nullable: true })
  priority: string;

  @Index()
  @Column({ nullable: true })
  projectId: number;

  @Column({ nullable: true })
  milestoneId: number;

  @ManyToOne(() => Project, (project) => project.deliverables)
  @JoinColumn({ name: 'projectId' })
  project: Project;

  @ManyToOne(() => Milestone, (milestone) => milestone.deliverables)
  @JoinColumn({ name: 'milestoneId' })
  milestone: Milestone;
}
