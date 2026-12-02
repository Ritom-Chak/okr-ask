import {
  BadRequestException,
  NotFoundException,
  ValidationPipe,
} from '@nestjs/common';
import { EntityName } from '@app/common';
import { CommentsService } from './comments.service';
import { CreateCommentDto } from './dto/comment.dto';

const repo = () => ({
  find: jest.fn(),
  findOne: jest.fn(),
  create: jest.fn((x) => x),
  save: jest.fn(async (x) => ({ id: 1, ...x })),
  merge: jest.fn((a, b) => ({ ...a, ...b })),
  softRemove: jest.fn(),
});

function build(over: Partial<Record<string, any>> = {}) {
  const r = {
    comments: repo(),
    projects: repo(),
    milestones: repo(),
    deliverables: repo(),
    users: repo(),
    ...over,
  };
  r.projects.findOne.mockResolvedValue({ id: 4 });
  const svc = new CommentsService(
    r.comments as any,
    r.projects as any,
    r.milestones as any,
    r.deliverables as any,
    r.users as any,
  );
  return { svc, r };
}

describe('comments', () => {
  it('comments on the project by default, with demo author defaults', async () => {
    const { svc, r } = build();
    await svc.create(4, { message: '  Budget is slipping  ' });
    expect(r.comments.save).toHaveBeenCalledWith(
      expect.objectContaining({
        message: 'Budget is slipping',
        entityName: EntityName.PROJECT,
        entityId: 4,
        name: 'Demo User',
      }),
    );
  });

  it('copies name and email from the chosen user, and rejects a missing or inactive one', async () => {
    const { svc, r } = build();
    r.users.findOne.mockResolvedValueOnce({
      id: 12,
      name: 'Asha Rao',
      email: 'asha@x.com',
      isActive: true,
    });
    await svc.create(4, { message: 'Hi', userId: 12 });
    expect(r.comments.save).toHaveBeenCalledWith(
      expect.objectContaining({
        name: 'Asha Rao',
        email: 'asha@x.com',
        userId: 12,
      }),
    );
    r.users.findOne.mockResolvedValueOnce(null);
    await expect(
      svc.create(4, { message: 'x', userId: 99 }),
    ).rejects.toBeInstanceOf(BadRequestException);
    r.users.findOne.mockResolvedValueOnce({
      id: 3,
      name: 'Off',
      isActive: false,
    });
    await expect(
      svc.create(4, { message: 'x', userId: 3 }),
    ).rejects.toBeInstanceOf(BadRequestException);
  });

  it('returns 404 when the project does not exist', async () => {
    const { svc, r } = build();
    r.projects.findOne.mockResolvedValue(null);
    await expect(svc.create(9, { message: 'x' })).rejects.toBeInstanceOf(
      NotFoundException,
    );
  });

  it('puts a comment on a milestone of the same project', async () => {
    const { svc, r } = build();
    r.milestones.findOne.mockResolvedValue({ id: 7, projectId: 4 });
    await svc.create(4, {
      message: 'Late',
      entityName: EntityName.MILESTONE,
      entityId: 7,
    });
    expect(r.milestones.findOne).toHaveBeenCalledWith({
      where: { id: 7, projectId: 4 },
    });
    expect(r.comments.save).toHaveBeenCalledWith(
      expect.objectContaining({ entityName: 'Milestone', entityId: 7 }),
    );
  });

  it('rejects a deliverable that belongs to another project', async () => {
    const { svc, r } = build();
    r.deliverables.findOne.mockResolvedValue(null);
    await expect(
      svc.create(4, {
        message: 'x',
        entityName: EntityName.DELIVERABLE,
        entityId: 99,
      }),
    ).rejects.toBeInstanceOf(NotFoundException);
  });

  it('needs entityId for a milestone and the project id for a project', async () => {
    const { svc } = build();
    await expect(
      svc.create(4, { message: 'x', entityName: EntityName.MILESTONE }),
    ).rejects.toBeInstanceOf(BadRequestException);
    await expect(
      svc.create(4, {
        message: 'x',
        entityName: EntityName.PROJECT,
        entityId: 5,
      }),
    ).rejects.toBeInstanceOf(BadRequestException);
  });

  it('does not update or delete a comment from another project', async () => {
    const { svc, r } = build();
    r.comments.findOne.mockResolvedValue({
      id: 3,
      entityName: EntityName.MILESTONE,
      entityId: 7,
    });
    r.milestones.findOne.mockResolvedValue(null);
    await expect(svc.update(4, 3, { message: 'y' })).rejects.toBeInstanceOf(
      NotFoundException,
    );
    await expect(svc.remove(4, 3)).rejects.toBeInstanceOf(NotFoundException);
    expect(r.comments.softRemove).not.toHaveBeenCalled();
  });

  it('updates and soft deletes a project comment', async () => {
    const { svc, r } = build();
    r.comments.findOne.mockResolvedValue({
      id: 3,
      entityName: EntityName.PROJECT,
      entityId: 4,
      message: 'old',
    });
    await svc.update(4, 3, { message: ' new ' });
    expect(r.comments.save).toHaveBeenCalledWith(
      expect.objectContaining({ message: 'new' }),
    );
    await expect(svc.remove(4, 3)).resolves.toEqual({ id: 3, deleted: true });
    expect(r.comments.softRemove).toHaveBeenCalled();
  });

  it('validates the body: message required, entity limited, email checked', async () => {
    const pipe = new ValidationPipe({
      transform: true,
      whitelist: true,
      forbidNonWhitelisted: true,
    });
    const meta = { type: 'body', metatype: CreateCommentDto } as const;
    await expect(pipe.transform({}, meta)).rejects.toBeDefined();
    await expect(
      pipe.transform({ message: 'ok', entityName: 'Goal', entityId: 1 }, meta),
    ).rejects.toBeDefined();
    await expect(
      pipe.transform({ message: 'ok', email: 'nope' }, meta),
    ).rejects.toBeDefined();
    await expect(
      pipe.transform(
        { message: 'ok', entityName: 'Milestone', entityId: 2 },
        meta,
      ),
    ).resolves.toBeDefined();
  });
});
