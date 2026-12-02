import { Transform, Type } from 'class-transformer';
import {
  IsBoolean,
  IsEmail,
  IsInt,
  IsNotEmpty,
  IsOptional,
  IsString,
  Max,
  MaxLength,
  Min,
} from 'class-validator';

abstract class UserFieldsDto {
  // Left out, initials are made from the name.
  @IsOptional()
  @IsString()
  @MaxLength(10)
  initials?: string;

  @IsOptional()
  @IsString()
  @MaxLength(100)
  userType?: string;

  @IsOptional()
  @IsBoolean()
  isActive?: boolean;

  // The org unit name is copied from the unit, as on projects.
  @IsOptional()
  @IsInt()
  @Min(1)
  orgUnitId?: number;
}

export class CreateUserDto extends UserFieldsDto {
  @IsString()
  @IsNotEmpty()
  @MaxLength(200)
  name: string;

  @IsEmail()
  @MaxLength(320)
  email: string;
}

export class UpdateUserDto extends UserFieldsDto {
  @IsOptional()
  @IsString()
  @IsNotEmpty()
  @MaxLength(200)
  name?: string;

  @IsOptional()
  @IsEmail()
  @MaxLength(320)
  email?: string;
}

export class ListUsersQuery {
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

  // Matches part of the name or email.
  @IsOptional()
  @IsString()
  q?: string;

  @IsOptional()
  @Transform(({ value }) =>
    value === 'true' ? true : value === 'false' ? false : value,
  )
  @IsBoolean()
  isActive?: boolean;
}
