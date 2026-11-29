import { Type } from 'class-transformer';
import {
  IsDate,
  IsEnum,
  IsInt,
  IsNotEmpty,
  IsOptional,
  IsString,
  MaxLength,
  Min,
} from 'class-validator';
import { ApprovalStatus } from '@app/common';

abstract class ApprovalFieldsDto {
  @IsOptional()
  @IsEnum(ApprovalStatus)
  status?: ApprovalStatus;

  // If omitted, set to now when the status becomes Approved or Rejected.
  @IsOptional()
  @Type(() => Date)
  @IsDate()
  decidedAt?: Date;

  @IsOptional()
  @IsInt()
  @Min(1)
  requestedById?: number;
}

export class UpdateApprovalDto extends ApprovalFieldsDto {
  @IsOptional()
  @IsString()
  @IsNotEmpty()
  @MaxLength(255)
  title?: string;
}

export class CreateApprovalDto extends ApprovalFieldsDto {
  @IsString()
  @IsNotEmpty()
  @MaxLength(255)
  title: string;
}
