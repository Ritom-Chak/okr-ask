import { Type } from 'class-transformer';
import { IsEnum, IsInt, IsOptional, IsString, Max, Min } from 'class-validator';
import { ProjectStatusCategory, ProjectStatusEnum } from '@app/common';

export class ListProjectsQuery {
  @IsOptional()
  @Type(() => Number)
  @IsInt()
  @Min(1)
  page: number = 1;

  @IsOptional()
  @Type(() => Number)
  @IsInt()
  @Min(1)
  @Max(100)
  limit: number = 20;

  // Matches part of the title or code.
  @IsOptional()
  @IsString()
  q?: string;

  @IsOptional()
  @IsEnum(ProjectStatusEnum)
  status?: ProjectStatusEnum;

  @IsOptional()
  @IsEnum(ProjectStatusCategory)
  statusCategory?: ProjectStatusCategory;

  @IsOptional()
  @IsString()
  health?: string;

  @IsOptional()
  @Type(() => Number)
  @IsInt()
  orgUnitId?: number;
}
