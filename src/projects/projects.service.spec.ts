import { BadRequestException, NotFoundException } from '@nestjs/common';
import { ProjectStatusCategory, ProjectStatusEnum } from '@app/common';
import { ProjectsService } from './projects.service';

function makeService() {
  const qb: any = {
    andWhere: jest.fn().mockReturnThis(),
    orderBy: jest.fn().mockReturnThis(),
    skip: jest.fn().mockReturnThis(),
    take: jest.fn().mockReturnThis(),
    getManyAndCount: jest.fn().mockResolvedValue([[{ id: 1 }], 41]),
  };
  const projects: any = {
    createQueryBuilder: jest.fn().mockReturnValue(qb),
    findOne: jest.fn(),
    create: jest.fn((x) => x),
    save: jest.fn(async (x) => ({ id: 7, ...x })),
    merge: jest.fn((a, b) => ({ ...a, ...b })),
    softRemove: jest.fn(),
  };
  const orgUnits: any = { findOne: jest.fn() };
  return {
    service: new ProjectsService(projects, orgUnits),
    projects,
    orgUnits,
    qb,
  };
}

describe('ProjectsService', () => {
  it('creates a project as Not Started when no status is given', async () => {
    const { service, projects } = makeService();
    await service.create({ title: 'New app' } as any);
    expect(projects.save).toHaveBeenCalledWith(
      expect.objectContaining({
        title: 'New app',
        status: ProjectStatusEnum.NOT_STARTED,
        statusCategory: ProjectStatusCategory.NOT_STARTED,
      }),
    );
  });

  it('derives the category from the status', async () => {
    const { service, projects } = makeService();
    await service.create({
      title: 'X',
      status: ProjectStatusEnum.ON_HOLD,
    } as any);
    expect(projects.save).toHaveBeenCalledWith(
      expect.objectContaining({
        statusCategory: ProjectStatusCategory.ON_HOLD,
      }),
    );
  });

  it('never sets health on create', async () => {
    const { service, projects } = makeService();
    await service.create({ title: 'X' } as any);
    expect(projects.save.mock.calls[0][0].health).toBeUndefined();
  });

  it('rejects an end date before the start date', async () => {
    const { service } = makeService();
    await expect(
      service.create({
        title: 'X',
        startDate: new Date('2026-05-01'),
        endDate: new Date('2026-04-01'),
      } as any),
    ).rejects.toBeInstanceOf(BadRequestException);
  });

  it('fills the org unit name and rejects an unknown unit', async () => {
    const { service, projects, orgUnits } = makeService();
    orgUnits.findOne.mockResolvedValueOnce({ id: 3, name: 'Finance' });
    await service.create({ title: 'X', orgUnitId: 3 } as any);
    expect(projects.save).toHaveBeenCalledWith(
      expect.objectContaining({ orgUnitName: 'Finance' }),
    );
    orgUnits.findOne.mockResolvedValueOnce(null);
    await expect(
      service.create({ title: 'X', orgUnitId: 99 } as any),
    ).rejects.toBeInstanceOf(BadRequestException);
  });

  it('returns 404 for a missing project', async () => {
    const { service, projects } = makeService();
    projects.findOne.mockResolvedValue(null);
    await expect(service.findOne(5)).rejects.toBeInstanceOf(NotFoundException);
    await expect(service.update(5, {})).rejects.toBeInstanceOf(
      NotFoundException,
    );
    await expect(service.remove(5)).rejects.toBeInstanceOf(NotFoundException);
  });

  it('updates the category when the status changes', async () => {
    const { service, projects } = makeService();
    projects.findOne.mockResolvedValue({ id: 2, title: 'A' });
    await service.update(2, { status: ProjectStatusEnum.COMPLETED });
    expect(projects.merge).toHaveBeenCalledWith(
      expect.anything(),
      expect.objectContaining({
        statusCategory: ProjectStatusCategory.COMPLETED,
      }),
    );
  });

  it('soft deletes', async () => {
    const { service, projects } = makeService();
    projects.findOne.mockResolvedValue({ id: 2 });
    await expect(service.remove(2)).resolves.toEqual({ id: 2, deleted: true });
    expect(projects.softRemove).toHaveBeenCalled();
  });

  it('lists with filters and paging', async () => {
    const { service, qb } = makeService();
    const result = await service.list({
      page: 3,
      limit: 10,
      health: 'At Risk',
      q: 'app',
    } as any);
    expect(qb.skip).toHaveBeenCalledWith(20);
    expect(qb.take).toHaveBeenCalledWith(10);
    expect(qb.andWhere).toHaveBeenCalledTimes(2);
    expect(result).toEqual({
      data: [{ id: 1 }],
      total: 41,
      page: 3,
      limit: 10,
    });
  });
});
