import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToMany,
  ManyToOne,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { KeyResultStatus } from '../constants';
import { numericTransformer } from '../transformers/numeric.transformer';
import { BaseAuditEntity } from './base-audit.entity';
import { Initiative } from './initiative.entity';
import { Objective } from './objective.entity';
import { OrgUnit } from './org-unit.entity';

@Entity()
export class KeyResult extends BaseAuditEntity {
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
    enum: KeyResultStatus,
    default: KeyResultStatus.NOT_STARTED,
  })
  status: KeyResultStatus;

  @Column({ nullable: true })
  periodId: number;

  // Year of the key result, for example '2026'.
  @Index()
  @Column({ nullable: true })
  period: string;

  @Column({ nullable: true })
  health: string;

  @Column({ nullable: true })
  startDate: Date;

  @Column({ nullable: true })
  endDate: Date;

  // In MyPrism these are relations to MeasurementType and UnitOfMeasure.
  // Plain text here, for example 'Percentage' and '%'.
  @Column({ nullable: true })
  measurementType: string;

  @Column({ nullable: true })
  unitOfMeasure: string;

  @Column({
    type: 'decimal',
    precision: 15,
    scale: 2,
    default: 0,
    transformer: numericTransformer,
  })
  baselineValue: number;

  @Column({
    type: 'decimal',
    precision: 15,
    scale: 2,
    default: 0,
    transformer: numericTransformer,
  })
  targetValue: number;

  @Column({
    type: 'decimal',
    precision: 15,
    scale: 2,
    default: 0,
    transformer: numericTransformer,
  })
  currentValue: number;

  @Column({ default: 0 })
  progress: number;

  @Column({ nullable: true })
  objectiveId: number;

  @ManyToOne(() => OrgUnit, { nullable: true })
  @JoinColumn({ name: 'orgUnitId' })
  orgUnit: OrgUnit;

  @ManyToOne(() => Objective, (objective) => objective.keyResults)
  @JoinColumn({ name: 'objectiveId' })
  objective: Objective;

  @ManyToMany(() => Initiative, (initiative) => initiative.keyResults)
  initiatives: Initiative[];
}
