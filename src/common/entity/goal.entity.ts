import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToOne,
  OneToMany,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { GoalStatus } from '../constants';
import { BaseAuditEntity } from './base-audit.entity';
import { FocusArea } from './focus-area.entity';
import { Objective } from './objective.entity';
import { OrgUnit } from './org-unit.entity';
import { Strategy } from './strategy.entity';

@Entity()
export class Goal extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column({ length: 500 })
  title: string;

  @Column({ type: 'mediumtext', nullable: true })
  description: string;

  @Index()
  @Column({
    type: 'enum',
    enum: GoalStatus,
    default: GoalStatus.PLANNED,
  })
  status: GoalStatus;

  @Column({ nullable: true })
  scope: string;

  @Index()
  @Column({ nullable: true })
  orgUnitId: number;

  @Column({ nullable: true })
  orgUnitName: string;

  @Column({ nullable: true })
  periodId: number;

  // Year of the goal, for example '2026'.
  @Index()
  @Column({ nullable: true })
  period: string;

  @Column({ nullable: true })
  privacy: string;

  @Column({ nullable: true })
  health: string;

  @Column({ nullable: true })
  startDate: Date;

  @Column({ nullable: true })
  endDate: Date;

  @Column({ nullable: true })
  focusAreaId: number;

  @Column({ nullable: true })
  strategyId: number;

  @ManyToOne(() => OrgUnit, { nullable: true })
  @JoinColumn({ name: 'orgUnitId' })
  orgUnit: OrgUnit;

  @ManyToOne(() => FocusArea, (focusArea) => focusArea.goals)
  @JoinColumn({ name: 'focusAreaId' })
  focusArea: FocusArea;

  @ManyToOne(() => Strategy, (strategy) => strategy.goals)
  @JoinColumn({ name: 'strategyId' })
  strategy: Strategy;

  @OneToMany(() => Objective, (objective) => objective.goal)
  objectives: Objective[];
}
