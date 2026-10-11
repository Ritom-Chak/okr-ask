import {
  Column,
  Entity,
  Index,
  JoinColumn,
  ManyToOne,
  OneToMany,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { BaseAuditEntity } from './base-audit.entity';

// Business function tree created by the organization from Admin.
// level 0 = parent business function (up to about 10 per organization),
// level 1 = child function (for example Product Quality under Technology and Products).
@Entity()
export class OrgUnit extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Column({ length: 200 })
  name: string;

  @Column({ type: 'int', default: 0 })
  level: number;

  @Index()
  @Column({ nullable: true })
  parentId: number;

  @ManyToOne(() => OrgUnit, (orgUnit) => orgUnit.children, {
    nullable: true,
    onDelete: 'SET NULL',
  })
  @JoinColumn({ name: 'parentId' })
  parent: OrgUnit;

  @OneToMany(() => OrgUnit, (orgUnit) => orgUnit.parent)
  children: OrgUnit[];
}
