import { Type } from 'class-transformer';
import {
  IsEmail,
  IsIn,
  IsInt,
  IsNotEmpty,
  IsOptional,
  IsString,
  MaxLength,
  Min,
} from 'class-validator';
import { EntityName } from '@app/common';

// Comments can be put on the project itself, one of its milestones or one of its deliverables.
export const COMMENTABLE = [
  EntityName.PROJECT,
  EntityName.MILESTONE,
  EntityName.DELIVERABLE,
] as const;

export class CreateCommentDto {
  @IsString()
  @IsNotEmpty()
  message: string;

  // Leave out both to comment on the project itself.
  @IsOptional()
  @IsIn(COMMENTABLE)
  entityName?: EntityName;

  @IsOptional()
  @IsInt()
  @Min(1)
  entityId?: number;

  // The author. Name and email are copied from this user, as MyPrism stores them on the comment.
  @IsOptional()
  @IsInt()
  @Min(1)
  userId?: number;

  // Only used when userId is left out (there is no login yet).
  @IsOptional()
  @IsString()
  @MaxLength(255)
  name?: string;

  @IsOptional()
  @IsEmail()
  email?: string;
}

export class UpdateCommentDto {
  @IsString()
  @IsNotEmpty()
  message: string;
}

export class ListCommentsQuery {
  @IsOptional()
  @IsIn(COMMENTABLE)
  entityName?: EntityName;

  @IsOptional()
  @Type(() => Number)
  @IsInt()
  @Min(1)
  entityId?: number;
}
