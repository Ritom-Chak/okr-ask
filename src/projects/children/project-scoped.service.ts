import { BadRequestException, NotFoundException } from '@nestjs/common';
import { Repository } from 'typeorm';
import { Project } from '@app/common';

type Scoped = { id: number; projectId: number };

// Shared by milestones, deliverables and approvals: every row belongs to one project.
export abstract class ProjectScopedService<T extends Scoped> {
  protected constructor(
    protected readonly repo: Repository<T>,
    protected readonly projects: Repository<Project>,
    private readonly label: string,
  ) {}

  protected async assertProject(projectId: number): Promise<void> {
    const found = await this.projects.findOne({ where: { id: projectId } });
    if (!found) throw new NotFoundException(`Project ${projectId} not found`);
  }

  protected checkDates(start?: Date | null, end?: Date | null): void {
    if (start && end && end < start) {
      throw new BadRequestException('endDate must not be before startDate');
    }
  }

  async list(projectId: number): Promise<T[]> {
    await this.assertProject(projectId);
    return this.repo.find({
      where: { projectId } as any,
      order: { id: 'ASC' } as any,
    });
  }

  async findOne(projectId: number, id: number): Promise<T> {
    await this.assertProject(projectId);
    const row = await this.repo.findOne({ where: { id, projectId } as any });
    if (!row) {
      throw new NotFoundException(
        `${this.label} ${id} not found on project ${projectId}`,
      );
    }
    return row;
  }

  async remove(projectId: number, id: number) {
    const row = await this.findOne(projectId, id);
    await this.repo.softRemove(row);
    return { id, deleted: true as const };
  }
}
