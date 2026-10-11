import { CreateDateColumn, DeleteDateColumn, UpdateDateColumn } from 'typeorm';

// Timestamps and soft delete shared by every table, as in MyPrism.
export abstract class BaseAuditEntity {
  @CreateDateColumn()
  createdAt: Date;

  @UpdateDateColumn()
  updatedAt: Date;

  @DeleteDateColumn({ nullable: true })
  deletedAt: Date;
}
