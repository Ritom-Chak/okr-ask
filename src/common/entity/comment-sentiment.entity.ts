import {
  Column,
  Entity,
  Index,
  JoinColumn,
  OneToOne,
  PrimaryGeneratedColumn,
} from 'typeorm';
import { SentimentLabel } from '../constants';
import { numericTransformer } from '../transformers/numeric.transformer';
import { BaseAuditEntity } from './base-audit.entity';
import { Comment } from './comment.entity';

// Output of the sentiment model for one comment. Kept apart from Comment so the
// comment table stays identical to MyPrism's and models can be swapped or re-run.
@Entity()
export class CommentSentiment extends BaseAuditEntity {
  @PrimaryGeneratedColumn()
  id: number;

  @Index({ unique: true })
  @Column()
  commentId: number;

  // Score from -1 (very negative) to +1 (very positive).
  @Column({
    type: 'decimal',
    precision: 4,
    scale: 3,
    transformer: numericTransformer,
  })
  score: number;

  @Column({ type: 'enum', enum: SentimentLabel })
  label: SentimentLabel;

  @Column({ length: 100 })
  model: string;

  @OneToOne(() => Comment, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'commentId' })
  comment: Comment;
}
