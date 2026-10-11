import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToOne,
  OneToMany,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { BaseAuditEntity } from './base-audit.entity';
import { Deliverable } from './deliverable.entity';
import { Project } from './project.entity';

@Entity()
export class Milestone extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column()
  title: string;

  @Column('text', { nullable: true })
  description: string;

  @Column({ nullable: true })
  startDate: Date;

  @Column({ nullable: true })
  endDate: Date;

  @Column({ nullable: true })
  achievedDate: Date;

  @Index()
  @Column({ nullable: true })
  dueDate: Date;

  // Value from MilestoneStatus, kept as text like MyPrism.
  @Index()
  @Column({ nullable: true })
  status: string;

  @Column({ nullable: true })
  health: string;

  @Column({ default: 0 })
  progress: number;

  @Column({ nullable: true })
  priority: string;

  @Index()
  @Column({ nullable: true })
  projectId: number;

  @ManyToOne(() => Project, (project) => project.milestones)
  @JoinColumn({ name: 'projectId' })
  project: Project;

  @OneToMany(() => Deliverable, (deliverable) => deliverable.milestone)
  deliverables: Deliverable[];
}
