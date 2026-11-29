import {
  BadRequestException,
  Injectable,
  NotFoundException,
} from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import { OrgUnit, Project, ProjectStatusCategory } from '@app/common';
import { CreateProjectDto } from './dto/create-project.dto';
import { ListProjectsQuery } from './dto/list-projects.query';
import { UpdateProjectDto } from './dto/update-project.dto';
import { categoryOf, defaultStatusFor } from './project-status';

@Injectable()
export class ProjectsService {
  constructor(
    @InjectRepository(Project) private readonly projects: Repository<Project>,
    @InjectRepository(OrgUnit) private readonly orgUnits: Repository<OrgUnit>,
  ) {}

  async list(query: ListProjectsQuery) {
    const qb = this.projects.createQueryBuilder('p');
    if (query.q) {
      qb.andWhere('(p.title LIKE :q OR p.code LIKE :q)', {
        q: `%${query.q}%`,
      });
    }
    if (query.status)
      qb.andWhere('p.status = :status', { status: query.status });
    if (query.statusCategory) {
      qb.andWhere('p.statusCategory = :cat', { cat: query.statusCategory });
    }
    if (query.health)
      qb.andWhere('p.health = :health', { health: query.health });
    if (query.orgUnitId) {
      qb.andWhere('p.orgUnitId = :unit', { unit: query.orgUnitId });
    }
    qb.orderBy('p.id', 'DESC')
      .skip((query.page - 1) * query.limit)
      .take(query.limit);

    const [data, total] = await qb.getManyAndCount();
    return { data, total, page: query.page, limit: query.limit };
  }

  async findOne(id: number): Promise<Project> {
    const project = await this.projects.findOne({
      where: { id },
      relations: { milestones: true, deliverables: true, approvals: true },
    });
    if (!project) throw new NotFoundException(`Project ${id} not found`);
    return project;
  }

  async create(dto: CreateProjectDto): Promise<Project> {
    const statusCategory =
      dto.statusCategory ??
      categoryOf(dto.status) ??
      ProjectStatusCategory.NOT_STARTED;
    const status = dto.status ?? defaultStatusFor(statusCategory);
    this.checkDates(dto.startDate, dto.endDate, dto.revisedEndDate);
    const orgUnitName = await this.orgUnitName(dto.orgUnitId);

    const project = this.projects.create({
      ...dto,
      status,
      statusCategory,
      orgUnitName,
    });
    return this.projects.save(project);
  }

  async update(id: number, dto: UpdateProjectDto): Promise<Project> {
    const project = await this.projects.findOne({ where: { id } });
    if (!project) throw new NotFoundException(`Project ${id} not found`);

    const merged = { ...project, ...dto };
    this.checkDates(merged.startDate, merged.endDate, merged.revisedEndDate);

    const changes: Partial<Project> = { ...dto };
    if (dto.status && !dto.statusCategory) {
      const derived = categoryOf(dto.status);
      if (derived) changes.statusCategory = derived;
    }
    if (dto.orgUnitId !== undefined) {
      changes.orgUnitName = await this.orgUnitName(dto.orgUnitId);
    }
    await this.projects.save(this.projects.merge(project, changes));
    return this.findOne(id);
  }

  async remove(id: number): Promise<{ id: number; deleted: true }> {
    const project = await this.projects.findOne({ where: { id } });
    if (!project) throw new NotFoundException(`Project ${id} not found`);
    await this.projects.softRemove(project);
    return { id, deleted: true };
  }

  private checkDates(start?: Date, end?: Date, revisedEnd?: Date): void {
    if (start && end && end < start) {
      throw new BadRequestException('endDate must not be before startDate');
    }
    if (start && revisedEnd && revisedEnd < start) {
      throw new BadRequestException(
        'revisedEndDate must not be before startDate',
      );
    }
  }

  private async orgUnitName(orgUnitId?: number): Promise<string | undefined> {
    if (orgUnitId === undefined) return undefined;
    const unit = await this.orgUnits.findOne({ where: { id: orgUnitId } });
    if (!unit)
      throw new BadRequestException(`orgUnitId ${orgUnitId} does not exist`);
    return unit.name;
  }
}
