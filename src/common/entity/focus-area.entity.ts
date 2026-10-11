import { Column, Entity, OneToMany, PrimaryGeneratedColumn } from 'typeorm';
import { FocusAreaStatus } from '../constants';
import { BaseAuditEntity } from './base-audit.entity';
import { Goal } from './goal.entity';
import { Strategy } from './strategy.entity';

@Entity()
export class FocusArea extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column()
  title: string;

  @Column('mediumtext', { nullable: true })
  description: string;

  @Column({ type: 'boolean', default: true })
  isActive: boolean;

  @Column({
    type: 'enum',
    enum: FocusAreaStatus,
    default: FocusAreaStatus.PLANNED,
  })
  status: FocusAreaStatus;

  @OneToMany(() => Strategy, (strategy) => strategy.focusArea)
  strategies: Strategy[];

  @OneToMany(() => Goal, (goal) => goal.focusArea)
  goals: Goal[];
}
