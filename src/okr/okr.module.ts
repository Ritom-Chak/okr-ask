import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { Initiative, KeyResult, Objective, OrgUnit, Project } from '@app/common';
import {
  HierarchyController,
  InitiativesController,
  KeyResultsController,
  ObjectivesController,
} from './okr.controller';
import { OkrService } from './okr.service';

@Module({
  imports: [TypeOrmModule.forFeature([Objective, KeyResult, Initiative, Project, OrgUnit])],
  controllers: [
    ObjectivesController,
    KeyResultsController,
    InitiativesController,
    HierarchyController,
  ],
  providers: [OkrService],
})
export class OkrModule {}
