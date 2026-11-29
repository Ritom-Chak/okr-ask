import { IsNotEmpty, IsOptional, IsString, MaxLength } from 'class-validator';
import { ProjectFieldsDto } from './project-fields.dto';

// PUT in this API behaves like a partial update: send only the fields to change.
export class UpdateProjectDto extends ProjectFieldsDto {
  @IsOptional()
  @IsString()
  @IsNotEmpty()
  @MaxLength(255)
  title?: string;
}
