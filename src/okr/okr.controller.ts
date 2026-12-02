import {
  Body,
  Controller,
  Delete,
  Get,
  Param,
  ParseIntPipe,
  Post,
  Put,
  Query,
} from '@nestjs/common';
import {
  CreateInitiativeDto,
  CreateKeyResultDto,
  CreateObjectiveDto,
  ListLevelQuery,
  SetInitiativesDto,
  SetKeyResultsDto,
  UpdateInitiativeDto,
  UpdateKeyResultDto,
  UpdateObjectiveDto,
} from './dto/okr.dto';
import { OkrService } from './okr.service';

@Controller('objectives')
export class ObjectivesController {
  constructor(private readonly service: OkrService) {}

  @Get() list(@Query() q: ListLevelQuery) { return this.service.listObjectives(q); }
  @Get(':id') one(@Param('id', ParseIntPipe) id: number) { return this.service.getObjective(id); }
  @Post() create(@Body() dto: CreateObjectiveDto) { return this.service.createObjective(dto); }
  @Put(':id') update(@Param('id', ParseIntPipe) id: number, @Body() dto: UpdateObjectiveDto) {
    return this.service.updateObjective(id, dto);
  }
  @Delete(':id') remove(@Param('id', ParseIntPipe) id: number) { return this.service.removeObjective(id); }
}

@Controller('key-results')
export class KeyResultsController {
  constructor(private readonly service: OkrService) {}

  @Get() list(@Query() q: ListLevelQuery) { return this.service.listKeyResults(q); }
  @Get(':id') one(@Param('id', ParseIntPipe) id: number) { return this.service.getKeyResult(id); }
  @Post() create(@Body() dto: CreateKeyResultDto) { return this.service.createKeyResult(dto); }
  @Put(':id') update(@Param('id', ParseIntPipe) id: number, @Body() dto: UpdateKeyResultDto) {
    return this.service.updateKeyResult(id, dto);
  }
  @Delete(':id') remove(@Param('id', ParseIntPipe) id: number) { return this.service.removeKeyResult(id); }
}

@Controller('initiatives')
export class InitiativesController {
  constructor(private readonly service: OkrService) {}

  @Get() list(@Query() q: ListLevelQuery) { return this.service.listInitiatives(q); }
  @Get(':id') one(@Param('id', ParseIntPipe) id: number) { return this.service.getInitiative(id); }
  @Post() create(@Body() dto: CreateInitiativeDto) { return this.service.createInitiative(dto); }
  @Put(':id') update(@Param('id', ParseIntPipe) id: number, @Body() dto: UpdateInitiativeDto) {
    return this.service.updateInitiative(id, dto);
  }
  @Delete(':id') remove(@Param('id', ParseIntPipe) id: number) { return this.service.removeInitiative(id); }

  // Replaces the key results this initiative serves.
  @Put(':id/key-results')
  setKeyResults(@Param('id', ParseIntPipe) id: number, @Body() dto: SetKeyResultsDto) {
    return this.service.setKeyResults(id, dto.keyResultIds);
  }
}

@Controller()
export class HierarchyController {
  constructor(private readonly service: OkrService) {}

  @Get('hierarchy') tree() { return this.service.hierarchy(); }

  @Get('projects/:id/initiatives')
  projectInitiatives(@Param('id', ParseIntPipe) id: number) {
    return this.service.projectInitiatives(id);
  }

  // Replaces the initiatives this project belongs to.
  @Put('projects/:id/initiatives')
  setProjectInitiatives(@Param('id', ParseIntPipe) id: number, @Body() dto: SetInitiativesDto) {
    return this.service.setProjectInitiatives(id, dto.initiativeIds);
  }
}
