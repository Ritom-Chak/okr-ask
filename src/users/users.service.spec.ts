import {
  BadRequestException,
  ConflictException,
  NotFoundException,
  ValidationPipe,
} from '@nestjs/common';
import { CreateUserDto, ListUsersQuery } from './dto/user.dto';
import { UsersService } from './users.service';

const repo = () => ({
  findOne: jest.fn(),
  create: jest.fn((x) => x),
  save: jest.fn(async (x) => ({ id: 1, ...x })),
  merge: jest.fn((a, b) => ({ ...a, ...b })),
  softRemove: jest.fn(),
});

function build() {
  const users = repo();
  const orgUnits = repo();
  return {
    users,
    orgUnits,
    svc: new UsersService(users as any, orgUnits as any),
  };
}

describe('users', () => {
  it('creates a user with lower-case email, initials and defaults', async () => {
    const { svc, users } = build();
    users.findOne.mockResolvedValue(null);
    await svc.create({ name: ' Asha Rao ', email: 'Asha.Rao@Example.com' });
    expect(users.save).toHaveBeenCalledWith(
      expect.objectContaining({
        name: 'Asha Rao',
        email: 'asha.rao@example.com',
        initials: 'AR',
        userType: 'Internal',
        isActive: true,
      }),
    );
  });

  it('rejects an email that is already used, also by a deleted user', async () => {
    const { svc, users } = build();
    users.findOne.mockResolvedValue({ id: 5 });
    await expect(
      svc.create({ name: 'A B', email: 'a@b.com' }),
    ).rejects.toBeInstanceOf(ConflictException);
    expect(users.findOne).toHaveBeenCalledWith({
      where: { email: 'a@b.com' },
      withDeleted: true,
    });
  });

  it('copies the org unit name and rejects an unknown unit', async () => {
    const { svc, users, orgUnits } = build();
    users.findOne.mockResolvedValue(null);
    orgUnits.findOne.mockResolvedValueOnce({ id: 3, name: 'Finance' });
    await svc.create({ name: 'A B', email: 'a@b.com', orgUnitId: 3 });
    expect(users.save).toHaveBeenCalledWith(
      expect.objectContaining({ orgUnitName: 'Finance' }),
    );
    orgUnits.findOne.mockResolvedValueOnce(null);
    await expect(
      svc.create({ name: 'C D', email: 'c@d.com', orgUnitId: 99 }),
    ).rejects.toBeInstanceOf(BadRequestException);
  });

  it('lets a user keep their own email on update, but not take another one', async () => {
    const { svc, users } = build();
    users.findOne
      .mockResolvedValueOnce({ id: 2, name: 'Old', email: 'o@x.com' })
      .mockResolvedValueOnce({ id: 2 });
    await expect(svc.update(2, { email: 'o@x.com' })).resolves.toBeDefined();
    users.findOne
      .mockResolvedValueOnce({ id: 2, name: 'Old', email: 'o@x.com' })
      .mockResolvedValueOnce({ id: 7 });
    await expect(svc.update(2, { email: 'n@x.com' })).rejects.toBeInstanceOf(
      ConflictException,
    );
  });

  it('returns 404 for a missing user and soft deletes an existing one', async () => {
    const { svc, users } = build();
    users.findOne.mockResolvedValueOnce(null);
    await expect(svc.remove(9)).rejects.toBeInstanceOf(NotFoundException);
    users.findOne.mockResolvedValueOnce({ id: 3 });
    await expect(svc.remove(3)).resolves.toEqual({ id: 3, deleted: true });
    expect(users.softRemove).toHaveBeenCalled();
  });

  it('validates the body and the isActive query', async () => {
    const pipe = new ValidationPipe({
      transform: true,
      whitelist: true,
      forbidNonWhitelisted: true,
    });
    await expect(
      pipe.transform(
        { name: 'A', email: 'bad' },
        { type: 'body', metatype: CreateUserDto },
      ),
    ).rejects.toBeDefined();
    const q: any = await pipe.transform(
      { isActive: 'false', limit: '5' },
      { type: 'query', metatype: ListUsersQuery },
    );
    expect(q.isActive).toBe(false);
    expect(q.limit).toBe(5);
    await expect(
      pipe.transform(
        { limit: '500' },
        { type: 'query', metatype: ListUsersQuery },
      ),
    ).rejects.toBeDefined();
  });
});
