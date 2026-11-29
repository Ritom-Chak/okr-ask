import { IsNotEmpty, IsString, MaxLength } from 'class-validator';
import { ProjectFieldsDto } from './project-fields.dto';

export class CreateProjectDto extends ProjectFieldsDto {
  @IsString()
  @IsNotEmpty()
  @MaxLength(255)
  title: string;
}
