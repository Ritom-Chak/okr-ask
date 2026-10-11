import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToOne,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { EntityName } from '../constants';
import { BaseAuditEntity } from './base-audit.entity';
import { User } from './user.entity';

// Polymorphic comment, as in MyPrism: comments on deliverable 232 have
// entityName = 'Deliverable' and entityId = 232.
@Entity()
@Index(['entityName', 'entityId'])
export class Comment extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column({ type: 'mediumtext' })
  message: string;

  @Column({ type: 'enum', enum: EntityName })
  entityName: EntityName;

  @Column()
  entityId: number;

  // MyPrism stores the author name and email on the comment.
  @Column()
  name: string;

  @Column()
  email: string;

  @Column({ nullable: true })
  userId: number;

  @ManyToOne(() => User, { nullable: true })
  @JoinColumn({ name: 'userId' })
  user: User;
}
