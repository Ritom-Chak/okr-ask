import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToOne,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { BaseAuditEntity } from './base-audit.entity';
import { OrgUnit } from './org-unit.entity';

// In MyPrism users live in another service and are copied into each entity as
// strings (userId, userName, userEmail). Here they are one table.
@Entity()
export class User extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column({ length: 200 })
  name: string;

  @Index({ unique: true })
  @Column({ length: 320 })
  email: string;

  @Column({ type: 'varchar', length: 10, nullable: true })
  initials: string;

  @Column({ nullable: true })
  userType: string;

  @Column({ type: 'boolean', default: true })
  isActive: boolean;

  @Index()
  @Column({ nullable: true })
  orgUnitId: number;

  @Column({ nullable: true })
  orgUnitName: string;

  @ManyToOne(() => OrgUnit, { nullable: true })
  @JoinColumn({ name: 'orgUnitId' })
  orgUnit: OrgUnit;
}
