import {
  BadRequestException,
  ConflictException,
  Injectable,
  NotFoundException,
} from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { In, Repository } from 'typeorm';
import {
  Initiative,
  KeyResult,
  Objective,
  OrgUnit,
  Project,
} from '@app/common';
import { ListLevelQuery } from './dto/okr.dto';

type Level = Objective | KeyResult | Initiative;

// Dates arrive as text; the columns want Date objects.
function withDates<T extends { startDate?: string; endDate?: string }>(
  dto: T,
): Omit<T, 'startDate' | 'endDate'> & { startDate?: Date; endDate?: Date } {
  const { startDate, endDate, ...rest } = dto;
  const out: { startDate?: Date; endDate?: Date } = {};
  if (startDate !== undefined) out.startDate = new Date(startDate);
  if (endDate !== undefined) out.endDate = new Date(endDate);
  return { ...rest, ...out };
}

@Injectable()
export class OkrService {
  constructor(
    @InjectRepository(Objective) private readonly objectives: Repository<Objective>,
    @InjectRepository(KeyResult) private readonly keyResults: Repository<KeyResult>,
    @InjectRepository(Initiative) private readonly initiatives: Repository<Initiative>,
    @InjectRepository(Project) private readonly projects: Repository<Project>,
    @InjectRepository(OrgUnit) private readonly orgUnits: Repository<OrgUnit>,
  ) {}

  // ---- shared pieces

  private async list<T extends Level>(
    repo: Repository<T>,
    alias: string,
    query: ListLevelQuery,
  ) {
    const qb = repo.createQueryBuilder(alias);
    if (query.q) qb.andWhere(`${alias}.title LIKE :q`, { q: `%${query.q}%` });
    if (query.status) {
      qb.andWhere(`${alias}.status = :status`, { status: query.status });
    }
    qb.orderBy(`${alias}.id`, 'DESC')
      .skip((query.page - 1) * query.limit)
      .take(query.limit);
    const [data, total] = await qb.getManyAndCount();
    return { data, total, page: query.page, limit: query.limit };
  }

  private async orgUnitName(orgUnitId?: number): Promise<string | undefined> {
    if (!orgUnitId) return undefined;
    const unit = await this.orgUnits.findOne({ where: { id: orgUnitId } });
    if (!unit) {
      throw new BadRequestException(`orgUnitId ${orgUnitId} does not exist`);
    }
    return unit.name;
  }

  private async found<T>(p: Promise<T | null>, what: string, id: number) {
    const row = await p;
    if (!row) throw new NotFoundException(`${what} ${id} not found`);
    return row;
  }

  // ---- objectives

  listObjectives(query: ListLevelQuery) {
    return this.list(this.objectives, 'o', query);
  }

  getObjective(id: number) {
    return this.found(
      this.objectives.findOne({ where: { id }, relations: { keyResults: true } }),
      'Objective',
      id,
    );
  }

  async createObjective(dto: Record<string, any>) {
    const orgUnitName = await this.orgUnitName(dto.orgUnitId);
    return this.objectives.save(
      this.objectives.create({ ...withDates(dto), orgUnitName } as any),
    );
  }

  async updateObjective(id: number, dto: Record<string, any>) {
    const row = await this.getObjective(id);
    const changes: Record<string, any> = withDates(dto);
    if (dto.orgUnitId !== undefined) {
      changes.orgUnitName = await this.orgUnitName(dto.orgUnitId);
    }
    delete (row as any).keyResults;
    return this.objectives.save(this.objectives.merge(row, changes as any));
  }

  async removeObjective(id: number) {
    const row = await this.getObjective(id);
    if (row.keyResults?.length) {
      throw new ConflictException(
        `Objective ${id} still has ${row.keyResults.length} key result(s). Move or delete them first.`,
      );
    }
    await this.objectives.softRemove(row);
    return { id, deleted: true };
  }

  // ---- key results

  listKeyResults(query: ListLevelQuery) {
    return this.list(this.keyResults, 'k', query);
  }

  getKeyResult(id: number) {
    return this.found(
      this.keyResults.findOne({ where: { id }, relations: { initiatives: true } }),
      'Key result',
      id,
    );
  }

  private async checkObjective(objectiveId?: number) {
    if (objectiveId === undefined) return;
    const o = await this.objectives.findOne({ where: { id: objectiveId } });
    if (!o) throw new BadRequestException(`objectiveId ${objectiveId} does not exist`);
  }

  async createKeyResult(dto: Record<string, any>) {
    await this.checkObjective(dto.objectiveId);
    const orgUnitName = await this.orgUnitName(dto.orgUnitId);
    return this.keyResults.save(
      this.keyResults.create({ ...withDates(dto), orgUnitName } as any),
    );
  }

  async updateKeyResult(id: number, dto: Record<string, any>) {
    const row = await this.getKeyResult(id);
    await this.checkObjective(dto.objectiveId);
    const changes: Record<string, any> = withDates(dto);
    if (dto.orgUnitId !== undefined) {
      changes.orgUnitName = await this.orgUnitName(dto.orgUnitId);
    }
    delete (row as any).initiatives;
    return this.keyResults.save(this.keyResults.merge(row, changes as any));
  }

  async removeKeyResult(id: number) {
    const row = await this.getKeyResult(id);
    await this.keyResults.softRemove(row);
    return { id, deleted: true };
  }

  // ---- initiatives

  listInitiatives(query: ListLevelQuery) {
    return this.list(this.initiatives, 'i', query);
  }

  getInitiative(id: number) {
    return this.found(
      this.initiatives.findOne({
        where: { id },
        relations: { keyResults: true, projects: true },
      }),
      'Initiative',
      id,
    );
  }

  async createInitiative(dto: Record<string, any>) {
    const orgUnitName = await this.orgUnitName(dto.orgUnitId);
    return this.initiatives.save(
      this.initiatives.create({ ...withDates(dto), orgUnitName } as any),
    );
  }

  async updateInitiative(id: number, dto: Record<string, any>) {
    const row = await this.getInitiative(id);
    const changes: Record<string, any> = withDates(dto);
    if (dto.orgUnitId !== undefined) {
      changes.orgUnitName = await this.orgUnitName(dto.orgUnitId);
    }
    delete (row as any).keyResults;
    delete (row as any).projects;
    return this.initiatives.save(this.initiatives.merge(row, changes as any));
  }

  async removeInitiative(id: number) {
    const row = await this.getInitiative(id);
    await this.initiatives.softRemove(row);
    return { id, deleted: true };
  }

  // ---- links

  // Sets which key results an initiative serves. The initiative owns the join table.
  async setKeyResults(initiativeId: number, keyResultIds: number[]) {
    const initiative = await this.getInitiative(initiativeId);
    const found = keyResultIds.length
      ? await this.keyResults.find({ where: { id: In(keyResultIds) } })
      : [];
    const missing = keyResultIds.filter((id) => !found.some((k) => k.id === id));
    if (missing.length) {
      throw new BadRequestException(`Unknown key result id(s): ${missing.join(', ')}`);
    }
    initiative.keyResults = found;
    delete (initiative as any).projects;
    await this.initiatives.save(initiative);
    return this.getInitiative(initiativeId);
  }

  // Sets which initiatives a project belongs to. The project owns the join table.
  async setProjectInitiatives(projectId: number, initiativeIds: number[]) {
    const project = await this.found(
      this.projects.findOne({ where: { id: projectId }, relations: { initiatives: true } }),
      'Project',
      projectId,
    );
    const found = initiativeIds.length
      ? await this.initiatives.find({ where: { id: In(initiativeIds) } })
      : [];
    const missing = initiativeIds.filter((id) => !found.some((i) => i.id === id));
    if (missing.length) {
      throw new BadRequestException(`Unknown initiative id(s): ${missing.join(', ')}`);
    }
    project.initiatives = found;
    await this.projects.save(project);
    return found.map(({ id, title, status }) => ({ id, title, status }));
  }

  async projectInitiatives(projectId: number) {
    const project = await this.found(
      this.projects.findOne({ where: { id: projectId }, relations: { initiatives: true } }),
      'Project',
      projectId,
    );
    return project.initiatives.map(({ id, title, status }) => ({ id, title, status }));
  }

  // ---- the tree

  // Objective > key result > initiative > project. Things not yet placed are listed beside the tree.
  async hierarchy() {
    const objectives = await this.objectives.find({
      relations: { keyResults: { initiatives: { projects: true } } },
      order: { id: 'ASC' },
    });
    const slim = (p: Project) => ({ id: p.id, title: p.title, status: p.status, health: p.health });
    const ini = (i: Initiative) => ({
      id: i.id,
      title: i.title,
      status: i.status,
      projects: (i.projects ?? []).map(slim),
    });
    const tree = objectives.map((o) => ({
      id: o.id,
      title: o.title,
      status: o.status,
      keyResults: (o.keyResults ?? []).map((k) => ({
        id: k.id,
        title: k.title,
        status: k.status,
        progress: k.progress,
        initiatives: (k.initiatives ?? []).map(ini),
      })),
    }));

    const looseKeyResults = await this.keyResults
      .createQueryBuilder('k')
      .where('k.objectiveId IS NULL')
      .getMany();
    const allInitiatives = await this.initiatives.find({
      relations: { keyResults: true, projects: true },
    });
    return {
      objectives: tree,
      keyResultsWithoutObjective: looseKeyResults.map(({ id, title, status }) => ({ id, title, status })),
      initiativesWithoutKeyResult: allInitiatives
        .filter((i) => !i.keyResults?.length)
        .map(ini),
    };
  }
}
