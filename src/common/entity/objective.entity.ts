import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToOne,
  OneToMany,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { ObjectiveStatus } from '../constants';
import { BaseAuditEntity } from './base-audit.entity';
import { Goal } from './goal.entity';
import { KeyResult } from './key-result.entity';
import { OrgUnit } from './org-unit.entity';
import { Strategy } from './strategy.entity';

@Entity()
export class Objective extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column({ length: 500 })
  title: string;

  @Column({ type: 'mediumtext', nullable: true })
  description: string;

  @Index()
  @Column({ nullable: true })
  orgUnitId: number;

  @Column({ nullable: true })
  orgUnitName: string;

  @Index()
  @Column({
    type: 'enum',
    enum: ObjectiveStatus,
    default: ObjectiveStatus.DRAFT,
    nullable: true,
  })
  status: ObjectiveStatus;

  @Column({ nullable: true })
  periodId: number;

  // Year of the objective, for example '2026'.
  @Index()
  @Column({ nullable: true })
  period: string;

  @Column({ nullable: true })
  health: string;

  @Column({ nullable: true })
  startDate: Date;

  @Column({ nullable: true })
  endDate: Date;

  @Column({ nullable: true })
  goalId: number;

  @Column({ nullable: true })
  strategyId: number;

  @ManyToOne(() => OrgUnit, { nullable: true })
  @JoinColumn({ name: 'orgUnitId' })
  orgUnit: OrgUnit;

  @ManyToOne(() => Goal, (goal) => goal.objectives)
  @JoinColumn({ name: 'goalId' })
  goal: Goal;

  @ManyToOne(() => Strategy, (strategy) => strategy.objectives)
  @JoinColumn({ name: 'strategyId' })
  strategy: Strategy;

  @OneToMany(() => KeyResult, (keyResult) => keyResult.objective)
  keyResults: KeyResult[];
}
