import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToOne,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { EntityName, UserRole } from '../constants';
import { BaseAuditEntity } from './base-audit.entity';
import { User } from './user.entity';

// Polymorphic link between a user and an entity, with the user's role.
// Replaces MyPrism's Assignee plus the per-entity *User tables.
// "Unassigned" means an entity with no row here.
@Entity()
@Index(['entityName', 'entityId'])
export class Assignee extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column()
  userId: number;

  @Column({ type: 'enum', enum: EntityName })
  entityName: EntityName;

  @Column()
  entityId: number;

  @Column({ type: 'enum', enum: UserRole, default: UserRole.CONTRIBUTOR })
  role: UserRole;

  @ManyToOne(() => User)
  @JoinColumn({ name: 'userId' })
  user: User;
}
