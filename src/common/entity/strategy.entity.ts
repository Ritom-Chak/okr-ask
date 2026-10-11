import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToMany,
  ManyToOne,
  OneToMany,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { StrategyStatus } from '../constants';
import { BaseAuditEntity } from './base-audit.entity';
import { FocusArea } from './focus-area.entity';
import { Goal } from './goal.entity';
import { Initiative } from './initiative.entity';
import { Objective } from './objective.entity';

@Entity()
export class Strategy extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column()
  title: string;

  @Column({ type: 'mediumtext', nullable: true })
  description: string;

  @Column({ nullable: true })
  periodId: number;

  // Year of the strategy, for example '2026'.
  @Index()
  @Column({ nullable: true })
  period: string;

  @Column({ nullable: true })
  category: string;

  @Column({
    type: 'enum',
    enum: StrategyStatus,
    default: StrategyStatus.PLANNED,
  })
  status: StrategyStatus;

  @Column({ nullable: true })
  progress: number;

  @Column({ nullable: true })
  health: string;

  @Column({ nullable: true })
  startDate: Date;

  @Column({ nullable: true })
  endDate: Date;

  @Column({ nullable: true })
  focusAreaId: number;

  @ManyToOne(() => FocusArea, (focusArea) => focusArea.strategies)
  @JoinColumn({ name: 'focusAreaId' })
  focusArea: FocusArea;

  @OneToMany(() => Goal, (goal) => goal.strategy)
  goals: Goal[];

  @OneToMany(() => Objective, (objective) => objective.strategy)
  objectives: Objective[];

  @ManyToMany(() => Initiative, (initiative) => initiative.strategies)
  initiatives: Initiative[];
}
