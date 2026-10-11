import {
  Column,
  Entity,
  Index,
  JoinColumn,
  JoinTable,
  ManyToMany,
  ManyToOne,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { InitiativeStatus } from '../constants';
import { BaseAuditEntity } from './base-audit.entity';
import { KeyResult } from './key-result.entity';
import { OrgUnit } from './org-unit.entity';
import { Project } from './project.entity';
import { Strategy } from './strategy.entity';

@Entity()
export class Initiative extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column()
  title: string;

  @Column({ type: 'mediumtext', nullable: true })
  description: string;

  @Column({ type: 'text', nullable: true })
  purpose: string;

  @Column({ type: 'text', nullable: true })
  impact: string;

  @Column({ nullable: true })
  priority: string;

  @Index()
  @Column({
    type: 'enum',
    enum: InitiativeStatus,
    default: InitiativeStatus.PLANNED,
  })
  status: InitiativeStatus;

  @Column({ nullable: true })
  domain: string;

  @Column({ nullable: true })
  periodId: number;

  // Year of the initiative, for example '2026'.
  @Index()
  @Column({ nullable: true })
  period: string;

  @Index()
  @Column({ nullable: true })
  orgUnitId: number;

  @Column({ nullable: true })
  orgUnitName: string;

  @Column({ nullable: true })
  phase: string;

  @Column({ nullable: true })
  health: string;

  @Column({ nullable: true })
  startDate: Date;

  @Column({ nullable: true })
  endDate: Date;

  @ManyToOne(() => OrgUnit, { nullable: true })
  @JoinColumn({ name: 'orgUnitId' })
  orgUnit: OrgUnit;

  @ManyToMany(() => Strategy, (strategy) => strategy.initiatives)
  @JoinTable()
  strategies: Strategy[];

  @ManyToMany(() => KeyResult, (keyResult) => keyResult.initiatives)
  @JoinTable()
  keyResults: KeyResult[];

  // In MyPrism the link between initiatives and projects crosses two services
  // through relation tables. Here it is a plain join table.
  @ManyToMany(() => Project, (project) => project.initiatives)
  projects: Project[];
}
