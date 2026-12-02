import { Type } from 'class-transformer';
import {
  ArrayUnique,
  IsArray,
  IsDateString,
  IsEnum,
  IsInt,
  IsNotEmpty,
  IsNumber,
  IsOptional,
  IsString,
  Max,
  MaxLength,
  Min,
} from 'class-validator';
import {
  InitiativeStatus,
  KeyResultStatus,
  ObjectiveStatus,
} from '@app/common';

// Fields every level shares. Org unit name is copied from the unit, as on projects and users.
abstract class LevelFieldsDto {
  @IsOptional()
  @IsString()
  description?: string;

  @IsOptional()
  @IsString()
  @MaxLength(20)
  period?: string;

  @IsOptional()
  @IsString()
  @MaxLength(100)
  health?: string;

  @IsOptional()
  @IsDateString()
  startDate?: string;

  @IsOptional()
  @IsDateString()
  endDate?: string;

  @IsOptional()
  @IsInt()
  @Min(1)
  orgUnitId?: number;
}

export class CreateObjectiveDto extends LevelFieldsDto {
  @IsString()
  @IsNotEmpty()
  @MaxLength(500)
  title: string;

  @IsOptional()
  @IsEnum(ObjectiveStatus)
  status?: ObjectiveStatus;
}

export class UpdateObjectiveDto extends LevelFieldsDto {
  @IsOptional()
  @IsString()
  @IsNotEmpty()
  @MaxLength(500)
  title?: string;

  @IsOptional()
  @IsEnum(ObjectiveStatus)
  status?: ObjectiveStatus;
}

abstract class KeyResultFieldsDto extends LevelFieldsDto {
  @IsOptional()
  @IsEnum(KeyResultStatus)
  status?: KeyResultStatus;

  @IsOptional()
  @IsInt()
  @Min(1)
  objectiveId?: number;

  @IsOptional()
  @IsString()
  @MaxLength(100)
  measurementType?: string;

  @IsOptional()
  @IsString()
  @MaxLength(50)
  unitOfMeasure?: string;

  @IsOptional()
  @IsNumber()
  baselineValue?: number;

  @IsOptional()
  @IsNumber()
  targetValue?: number;

  @IsOptional()
  @IsNumber()
  currentValue?: number;

  @IsOptional()
  @IsInt()
  @Min(0)
  @Max(100)
  progress?: number;
}

export class CreateKeyResultDto extends KeyResultFieldsDto {
  @IsString()
  @IsNotEmpty()
  @MaxLength(500)
  title: string;
}

export class UpdateKeyResultDto extends KeyResultFieldsDto {
  @IsOptional()
  @IsString()
  @IsNotEmpty()
  @MaxLength(500)
  title?: string;
}

abstract class InitiativeFieldsDto extends LevelFieldsDto {
  @IsOptional()
  @IsEnum(InitiativeStatus)
  status?: InitiativeStatus;

  @IsOptional()
  @IsString()
  @MaxLength(100)
  priority?: string;

  @IsOptional()
  @IsString()
  @MaxLength(100)
  phase?: string;

  @IsOptional()
  @IsString()
  @MaxLength(100)
  domain?: string;
}

export class CreateInitiativeDto extends InitiativeFieldsDto {
  @IsString()
  @IsNotEmpty()
  @MaxLength(255)
  title: string;
}

export class UpdateInitiativeDto extends InitiativeFieldsDto {
  @IsOptional()
  @IsString()
  @IsNotEmpty()
  @MaxLength(255)
  title?: string;
}

export class ListLevelQuery {
  @IsOptional()
  @Type(() => Number)
  @IsInt()
  @Min(1)
  page: number = 1;

  @IsOptional()
  @Type(() => Number)
  @IsInt()
  @Min(1)
  @Max(200)
  limit: number = 20;

  @IsOptional()
  @IsString()
  q?: string;

  @IsOptional()
  @IsString()
  status?: string;
}

// The whole list of links is sent each time, so repeating the call changes nothing.
export class SetKeyResultsDto {
  @IsArray()
  @ArrayUnique()
  @IsInt({ each: true })
  @Min(1, { each: true })
  keyResultIds: number[];
}

export class SetInitiativesDto {
  @IsArray()
  @ArrayUnique()
  @IsInt({ each: true })
  @Min(1, { each: true })
  initiativeIds: number[];
}
