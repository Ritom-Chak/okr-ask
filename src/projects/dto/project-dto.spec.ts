import { BadRequestException, ValidationPipe } from '@nestjs/common';
import { CreateProjectDto } from './create-project.dto';
import { UpdateProjectDto } from './update-project.dto';

// Same settings as main.ts.
const pipe = new ValidationPipe({
  transform: true,
  whitelist: true,
  forbidNonWhitelisted: true,
});
const create = (body: unknown) =>
  pipe.transform(body, { type: 'body', metatype: CreateProjectDto });
const update = (body: unknown) =>
  pipe.transform(body, { type: 'body', metatype: UpdateProjectDto });

describe('project DTO validation', () => {
  it('accepts a minimal and a full project', async () => {
    await expect(create({ title: 'Mobile app' })).resolves.toBeDefined();
    const full: any = await create({
      title: 'Mobile app',
      status: 'In Progress',
      totalBudget: 120000.5,
      startDate: '2026-01-05',
      endDate: '2026-09-30',
      progress: 40,
      orgUnitId: 2,
    });
    expect(full.startDate).toBeInstanceOf(Date);
  });

  it('requires a title on create but not on update', async () => {
    await expect(create({})).rejects.toBeInstanceOf(BadRequestException);
    await expect(update({ progress: 10 })).resolves.toBeDefined();
  });

  it('rejects health, unknown fields, bad enums, negatives and bad dates', async () => {
    for (const bad of [
      { title: 'X', health: 'Healthy' },
      { title: 'X', nonsense: 1 },
      { title: 'X', status: 'Maybe' },
      { title: 'X', totalBudget: -5 },
      { title: 'X', progress: 101 },
      { title: 'X', startDate: 'not-a-date' },
    ]) {
      await expect(create(bad)).rejects.toBeInstanceOf(BadRequestException);
    }
  });
});
