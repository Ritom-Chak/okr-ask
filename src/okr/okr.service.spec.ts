import {
  BadRequestException,
  ConflictException,
  NotFoundException,
  ValidationPipe,
} from '@nestjs/common';
import {
  CreateKeyResultDto,
  CreateObjectiveDto,
  SetInitiativesDto,
} from './dto/okr.dto';
import { OkrService } from './okr.service';

const repo = () => ({
  findOne: jest.fn(),
  find: jest.fn(),
  create: jest.fn((x) => x),
  save: jest.fn(async (x) => ({ id: 1, ...x })),
  merge: jest.fn((a, b) => ({ ...a, ...b })),
  softRemove: jest.fn(),
  createQueryBuilder: jest.fn(),
});

function build() {
  const r = {
    objectives: repo(),
    keyResults: repo(),
    initiatives: repo(),
    projects: repo(),
    orgUnits: repo(),
  };
  const svc = new OkrService(
    r.objectives as any,
    r.keyResults as any,
    r.initiatives as any,
    r.projects as any,
    r.orgUnits as any,
  );
  return { svc, ...r };
}

describe('okr levels', () => {
  it('creates an objective with dates turned into Date objects and the org unit name copied', async () => {
    const { svc, objectives, orgUnits } = build();
    orgUnits.findOne.mockResolvedValue({ id: 2, name: 'Finance' });
    await svc.createObjective({ title: 'Grow', startDate: '2027-01-01', orgUnitId: 2 });
    const saved = objectives.save.mock.calls[0][0];
    expect(saved.startDate).toEqual(new Date('2027-01-01'));
    expect(saved.orgUnitName).toBe('Finance');
  });

  it('rejects an unknown org unit', async () => {
    const { svc, orgUnits } = build();
    orgUnits.findOne.mockResolvedValue(null);
    await expect(svc.createObjective({ title: 'x', orgUnitId: 9 })).rejects.toBeInstanceOf(BadRequestException);
  });

  it('refuses to delete an objective that still has key results', async () => {
    const { svc, objectives } = build();
    objectives.findOne.mockResolvedValue({ id: 1, keyResults: [{ id: 3 }] });
    await expect(svc.removeObjective(1)).rejects.toBeInstanceOf(ConflictException);
    expect(objectives.softRemove).not.toHaveBeenCalled();
  });

  it('deletes an objective with no key results', async () => {
    const { svc, objectives } = build();
    objectives.findOne.mockResolvedValue({ id: 1, keyResults: [] });
    await expect(svc.removeObjective(1)).resolves.toEqual({ id: 1, deleted: true });
  });

  it('rejects a key result pointing at a missing objective', async () => {
    const { svc, objectives } = build();
    objectives.findOne.mockResolvedValue(null);
    await expect(svc.createKeyResult({ title: 'k', objectiveId: 7 })).rejects.toBeInstanceOf(BadRequestException);
  });

  it('answers 404 for a missing initiative', async () => {
    const { svc, initiatives } = build();
    initiatives.findOne.mockResolvedValue(null);
    await expect(svc.getInitiative(5)).rejects.toBeInstanceOf(NotFoundException);
  });
});

describe('okr links', () => {
  it('sets the key results of an initiative, replacing the old ones', async () => {
    const { svc, initiatives, keyResults } = build();
    initiatives.findOne.mockResolvedValue({ id: 4, keyResults: [{ id: 1 }], projects: [] });
    keyResults.find.mockResolvedValue([{ id: 2 }, { id: 3 }]);
    await svc.setKeyResults(4, [2, 3]);
    expect(initiatives.save.mock.calls[0][0].keyResults).toEqual([{ id: 2 }, { id: 3 }]);
  });

  it('rejects unknown key result ids and saves nothing', async () => {
    const { svc, initiatives, keyResults } = build();
    initiatives.findOne.mockResolvedValue({ id: 4, keyResults: [] });
    keyResults.find.mockResolvedValue([{ id: 2 }]);
    await expect(svc.setKeyResults(4, [2, 99])).rejects.toThrow('99');
    expect(initiatives.save).not.toHaveBeenCalled();
  });

  it('can clear every link with an empty list', async () => {
    const { svc, initiatives, keyResults } = build();
    initiatives.findOne.mockResolvedValue({ id: 4, keyResults: [{ id: 1 }] });
    await svc.setKeyResults(4, []);
    expect(keyResults.find).not.toHaveBeenCalled();
    expect(initiatives.save.mock.calls[0][0].keyResults).toEqual([]);
  });

  it('sets the initiatives of a project and 404s for a missing project', async () => {
    const { svc, projects, initiatives } = build();
    projects.findOne.mockResolvedValueOnce({ id: 1, initiatives: [] });
    initiatives.find.mockResolvedValue([{ id: 8, title: 'I', status: 'Planned', extra: 1 }]);
    await expect(svc.setProjectInitiatives(1, [8])).resolves.toEqual([{ id: 8, title: 'I', status: 'Planned' }]);
    projects.findOne.mockResolvedValueOnce(null);
    await expect(svc.setProjectInitiatives(2, [])).rejects.toBeInstanceOf(NotFoundException);
  });

  it('builds the tree and lists what is not yet placed', async () => {
    const { svc, objectives, keyResults, initiatives } = build();
    objectives.find.mockResolvedValue([
      {
        id: 1, title: 'O', status: 'Draft',
        keyResults: [{ id: 2, title: 'K', status: 'On Track', progress: 10,
          initiatives: [{ id: 3, title: 'I', status: 'Planned', projects: [{ id: 4, title: 'P', status: 'Live', health: 'Healthy' }] }] }],
      },
    ]);
    keyResults.createQueryBuilder.mockReturnValue({
      where: () => ({ getMany: async () => [{ id: 9, title: 'Loose', status: 'On Track' }] }),
    });
    initiatives.find.mockResolvedValue([
      { id: 3, title: 'I', keyResults: [{ id: 2 }], projects: [] },
      { id: 6, title: 'Free', status: 'Planned', keyResults: [], projects: [{ id: 4, title: 'P' }] },
    ]);
    const tree = await svc.hierarchy();
    expect(tree.objectives[0].keyResults[0].initiatives[0].projects[0].title).toBe('P');
    expect(tree.keyResultsWithoutObjective).toEqual([{ id: 9, title: 'Loose', status: 'On Track' }]);
    expect(tree.initiativesWithoutKeyResult.map((i) => i.id)).toEqual([6]);
  });
});

describe('okr request checks', () => {
  const pipe = new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true });
  const check = (value: unknown, metatype: any) => pipe.transform(value, { type: 'body', metatype });

  it('accepts a good objective and rejects a bad status or empty title', async () => {
    await expect(check({ title: 'Grow', status: 'Draft', startDate: '2027-01-01' }, CreateObjectiveDto)).resolves.toBeDefined();
    await expect(check({ title: 'Grow', status: 'Nope' }, CreateObjectiveDto)).rejects.toBeDefined();
    await expect(check({ title: '' }, CreateObjectiveDto)).rejects.toBeDefined();
  });

  it('rejects progress over 100 and unknown fields on a key result', async () => {
    await expect(check({ title: 'k', progress: 101 }, CreateKeyResultDto)).rejects.toBeDefined();
    await expect(check({ title: 'k', surprise: 1 }, CreateKeyResultDto)).rejects.toBeDefined();
  });

  it('rejects repeated or non-numeric ids when setting links', async () => {
    await expect(check({ initiativeIds: [1, 1] }, SetInitiativesDto)).rejects.toBeDefined();
    await expect(check({ initiativeIds: ['a'] }, SetInitiativesDto)).rejects.toBeDefined();
    await expect(check({ initiativeIds: [] }, SetInitiativesDto)).resolves.toBeDefined();
  });
});
