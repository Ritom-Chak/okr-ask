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
import { DeliverableStatus } from '@app/common';

abstract class DeliverableFieldsDto {
  @IsOptional()
  @IsString()
  description?: string;

  @IsOptional()
  @IsEnum(DeliverableStatus)
  status?: DeliverableStatus;

  @IsOptional()
  @Type(() => Date)
  @IsDate()
  startDate?: Date;

  @IsOptional()
  @Type(() => Date)
  @IsDate()
  endDate?: Date;

  @IsOptional()
  @Type(() => Date)
  @IsDate()
  dueDate?: Date;

  @IsOptional()
  @IsString()
  @MaxLength(50)
  priority?: string;

  // Must be a milestone of the same project.
  @IsOptional()
  @IsInt()
  @Min(1)
  milestoneId?: number;
}

export class UpdateDeliverableDto extends DeliverableFieldsDto {
  @IsOptional()
  @IsString()
  @IsNotEmpty()
  @MaxLength(255)
  title?: string;
}

export class CreateDeliverableDto extends DeliverableFieldsDto {
  @IsString()
  @IsNotEmpty()
  @MaxLength(255)
  title: string;
}
