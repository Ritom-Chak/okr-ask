import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToOne,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { ApprovalStatus } from '../constants';
import { BaseAuditEntity } from './base-audit.entity';
import { Project } from './project.entity';
import { User } from './user.entity';

// In MyPrism approvals come from the Action service. The health rules only
// need to know whether a project has pending approvals.
@Entity()
export class Approval extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column()
  title: string;

  @Index()
  @Column({
    type: 'enum',
    enum: ApprovalStatus,
    default: ApprovalStatus.PENDING,
  })
  status: ApprovalStatus;

  @Column({ nullable: true })
  decidedAt: Date;

  @Index()
  @Column({ nullable: true })
  projectId: number;

  @Column({ nullable: true })
  requestedById: number;

  @ManyToOne(() => Project, (project) => project.approvals)
  @JoinColumn({ name: 'projectId' })
  project: Project;

  @ManyToOne(() => User, { nullable: true })
  @JoinColumn({ name: 'requestedById' })
  requestedBy: User;
}
