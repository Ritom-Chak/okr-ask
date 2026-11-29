import { Injectable } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import { Milestone, MilestoneStatus, Project } from '@app/common';
import { CreateMilestoneDto, UpdateMilestoneDto } from './dto/milestone.dto';
import { ProjectScopedService } from './project-scoped.service';

@Injectable()
export class MilestonesService extends ProjectScopedService<Milestone> {
  constructor(
    @InjectRepository(Milestone) repo: Repository<Milestone>,
    @InjectRepository(Project) projects: Repository<Project>,
  ) {
    super(repo, projects, 'Milestone');
  }

  async create(projectId: number, dto: CreateMilestoneDto) {
    await this.assertProject(projectId);
    this.checkDates(dto.startDate, dto.endDate);
    const status = dto.status ?? MilestoneStatus.UPCOMING;
    const achievedDate =
      dto.achievedDate ??
      (status === MilestoneStatus.ACHIEVED ? new Date() : undefined);
    return this.repo.save(
      this.repo.create({ ...dto, status, achievedDate, projectId }),
    );
  }

  async update(projectId: number, id: number, dto: UpdateMilestoneDto) {
    const row = await this.findOne(projectId, id);
    this.checkDates(dto.startDate ?? row.startDate, dto.endDate ?? row.endDate);
    const changes: Partial<Milestone> = { ...dto };
    if (
      dto.status === MilestoneStatus.ACHIEVED &&
      !dto.achievedDate &&
      !row.achievedDate
    ) {
      changes.achievedDate = new Date();
    }
    return this.repo.save(this.repo.merge(row, changes));
  }
}
