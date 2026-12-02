import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import {
  Approval,
  Comment,
  Deliverable,
  Milestone,
  OrgUnit,
  Project,
  User,
} from '@app/common';
import { ApprovalsController } from './children/approvals.controller';
import { ApprovalsService } from './children/approvals.service';
import { DeliverablesController } from './children/deliverables.controller';
import { DeliverablesService } from './children/deliverables.service';
import { CommentsController } from './comments/comments.controller';
import { CommentsService } from './comments/comments.service';
import { MilestonesController } from './children/milestones.controller';
import { MilestonesService } from './children/milestones.service';
import { ProjectsController } from './projects.controller';
import { ProjectsService } from './projects.service';

@Module({
  imports: [
    TypeOrmModule.forFeature([
      Project,
      OrgUnit,
      Milestone,
      Deliverable,
      Approval,
      Comment,
      User,
    ]),
  ],
  controllers: [
    ProjectsController,
    MilestonesController,
    DeliverablesController,
    ApprovalsController,
    CommentsController,
  ],
  providers: [
    ProjectsService,
    MilestonesService,
    DeliverablesService,
    ApprovalsService,
    CommentsService,
  ],
})
export class ProjectsModule {}
