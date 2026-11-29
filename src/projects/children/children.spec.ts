import {
  BadRequestException,
  NotFoundException,
  ValidationPipe,
} from '@nestjs/common';
import {
  ApprovalStatus,
  DeliverableStatus,
  MilestoneStatus,
} from '@app/common';
import { ApprovalsService } from './approvals.service';
import { DeliverablesService } from './deliverables.service';
import { CreateApprovalDto } from './dto/approval.dto';
import { CreateMilestoneDto } from './dto/milestone.dto';
import { MilestonesService } from './milestones.service';

const repo = () => ({
  find: jest.fn(),
  findOne: jest.fn(),
  create: jest.fn((x) => x),
  save: jest.fn(async (x) => ({ id: 1, ...x })),
  merge: jest.fn((a, b) => ({ ...a, ...b })),
  softRemove: jest.fn(),
});

describe('project children', () => {
  it('returns 404 when the project does not exist', async () => {
    const projects: any = { findOne: jest.fn().mockResolvedValue(null) };
    const svc = new MilestonesService(repo() as any, projects);
    await expect(svc.create(9, { title: 'M' })).rejects.toBeInstanceOf(
      NotFoundException,
    );
    await expect(svc.list(9)).rejects.toBeInstanceOf(NotFoundException);
  });

  it('creates a milestone as Upcoming and stamps projectId', async () => {
    const r = repo();
    const projects: any = { findOne: jest.fn().mockResolvedValue({ id: 4 }) };
    await new MilestonesService(r as any, projects).create(4, {
      title: 'Go live',
    });
    expect(r.save).toHaveBeenCalledWith(
      expect.objectContaining({
        projectId: 4,
        status: MilestoneStatus.UPCOMING,
      }),
    );
  });

  it('stamps achievedDate when a milestone is marked Achieved', async () => {
    const r = repo();
    r.findOne.mockResolvedValue({ id: 1, projectId: 4 });
    const projects: any = { findOne: jest.fn().mockResolvedValue({ id: 4 }) };
    await new MilestonesService(r as any, projects).update(4, 1, {
      status: MilestoneStatus.ACHIEVED,
    });
    expect(r.merge.mock.calls[0][1].achievedDate).toBeInstanceOf(Date);
  });

  it('rejects an end date before the start date', async () => {
    const projects: any = { findOne: jest.fn().mockResolvedValue({ id: 4 }) };
    await expect(
      new MilestonesService(repo() as any, projects).create(4, {
        title: 'M',
        startDate: new Date('2026-05-01'),
        endDate: new Date('2026-04-01'),
      }),
    ).rejects.toBeInstanceOf(BadRequestException);
  });

  it('only accepts a milestone from the same project for a deliverable', async () => {
    const r = repo();
    const milestones: any = { findOne: jest.fn().mockResolvedValue(null) };
    const projects: any = { findOne: jest.fn().mockResolvedValue({ id: 4 }) };
    const svc = new DeliverablesService(r as any, projects, milestones);
    await expect(
      svc.create(4, { title: 'D', milestoneId: 77 }),
    ).rejects.toBeInstanceOf(BadRequestException);
    expect(milestones.findOne).toHaveBeenCalledWith({
      where: { id: 77, projectId: 4 },
    });

    milestones.findOne.mockResolvedValue({ id: 5 });
    await svc.create(4, { title: 'D', milestoneId: 5 });
    expect(r.save).toHaveBeenCalledWith(
      expect.objectContaining({
        status: DeliverableStatus.TO_DO,
        projectId: 4,
      }),
    );
  });

  it('creates approvals as Pending, and sets decidedAt when decided', async () => {
    const r = repo();
    const projects: any = { findOne: jest.fn().mockResolvedValue({ id: 4 }) };
    const users: any = { findOne: jest.fn().mockResolvedValue({ id: 2 }) };
    const svc = new ApprovalsService(r as any, projects, users);
    await svc.create(4, { title: 'Budget sign-off' });
    expect(r.save.mock.calls[0][0]).toMatchObject({
      status: ApprovalStatus.PENDING,
    });
    expect(r.save.mock.calls[0][0].decidedAt).toBeUndefined();

    r.findOne.mockResolvedValue({ id: 1, projectId: 4, decidedAt: null });
    await svc.update(4, 1, { status: ApprovalStatus.APPROVED });
    expect(r.merge.mock.calls[0][1].decidedAt).toBeInstanceOf(Date);

    users.findOne.mockResolvedValue(null);
    await expect(
      svc.create(4, { title: 'x', requestedById: 999 }),
    ).rejects.toBeInstanceOf(BadRequestException);
  });

  it('validates child DTOs (title required, enums checked)', async () => {
    const pipe = new ValidationPipe({
      transform: true,
      whitelist: true,
      forbidNonWhitelisted: true,
    });
    const check = (metatype: any, body: unknown) =>
      pipe.transform(body, { type: 'body', metatype });
    await expect(
      check(CreateMilestoneDto, { title: 'ok', dueDate: '2027-02-01' }),
    ).resolves.toBeDefined();
    await expect(check(CreateMilestoneDto, {})).rejects.toBeInstanceOf(
      BadRequestException,
    );
    await expect(
      check(CreateMilestoneDto, { title: 'x', status: 'Done' }),
    ).rejects.toBeInstanceOf(BadRequestException);
    await expect(
      check(CreateApprovalDto, { title: 'x', status: 'Pending', health: 1 }),
    ).rejects.toBeInstanceOf(BadRequestException);
  });
});
