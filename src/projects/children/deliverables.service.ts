import { BadRequestException, Injectable } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import {
  Deliverable,
  DeliverableStatus,
  Milestone,
  Project,
} from '@app/common';
import {
  CreateDeliverableDto,
  UpdateDeliverableDto,
} from './dto/deliverable.dto';
import { ProjectScopedService } from './project-scoped.service';

@Injectable()
export class DeliverablesService extends ProjectScopedService<Deliverable> {
  constructor(
    @InjectRepository(Deliverable) repo: Repository<Deliverable>,
    @InjectRepository(Project) projects: Repository<Project>,
    @InjectRepository(Milestone)
    private readonly milestones: Repository<Milestone>,
  ) {
    super(repo, projects, 'Deliverable');
  }

  private async checkMilestone(projectId: number, milestoneId?: number) {
    if (!milestoneId) return;
    const found = await this.milestones.findOne({
      where: { id: milestoneId, projectId },
    });
    if (!found) {
      throw new BadRequestException(
        `milestoneId ${milestoneId} is not a milestone of project ${projectId}`,
      );
    }
  }

  async create(projectId: number, dto: CreateDeliverableDto) {
    await this.assertProject(projectId);
    this.checkDates(dto.startDate, dto.endDate);
    await this.checkMilestone(projectId, dto.milestoneId);
    const status = dto.status ?? DeliverableStatus.TO_DO;
    return this.repo.save(this.repo.create({ ...dto, status, projectId }));
  }

  async update(projectId: number, id: number, dto: UpdateDeliverableDto) {
    const row = await this.findOne(projectId, id);
    this.checkDates(dto.startDate ?? row.startDate, dto.endDate ?? row.endDate);
    await this.checkMilestone(projectId, dto.milestoneId);
    return this.repo.save(this.repo.merge(row, dto));
  }
}
