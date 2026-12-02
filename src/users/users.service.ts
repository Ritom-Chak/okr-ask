import {
  BadRequestException,
  ConflictException,
  Injectable,
  NotFoundException,
} from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import { OrgUnit, User } from '@app/common';
import { CreateUserDto, ListUsersQuery, UpdateUserDto } from './dto/user.dto';

function initialsOf(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('');
}

@Injectable()
export class UsersService {
  constructor(
    @InjectRepository(User) private readonly users: Repository<User>,
    @InjectRepository(OrgUnit) private readonly orgUnits: Repository<OrgUnit>,
  ) {}

  async list(query: ListUsersQuery) {
    const qb = this.users.createQueryBuilder('u');
    if (query.q) {
      qb.andWhere('(u.name LIKE :q OR u.email LIKE :q)', {
        q: `%${query.q}%`,
      });
    }
    if (query.isActive !== undefined) {
      qb.andWhere('u.isActive = :active', { active: query.isActive });
    }
    qb.orderBy('u.name', 'ASC')
      .addOrderBy('u.id', 'ASC')
      .skip((query.page - 1) * query.limit)
      .take(query.limit);
    const [data, total] = await qb.getManyAndCount();
    return { data, total, page: query.page, limit: query.limit };
  }

  async findOne(id: number): Promise<User> {
    const user = await this.users.findOne({ where: { id } });
    if (!user) throw new NotFoundException(`User ${id} not found`);
    return user;
  }

  // Email is unique in the table, and a deleted row keeps its email, so check those too.
  private async checkEmail(email: string, exceptId?: number): Promise<void> {
    const taken = await this.users.findOne({
      where: { email },
      withDeleted: true,
    });
    if (taken && taken.id !== exceptId) {
      throw new ConflictException(`Email ${email} is already used`);
    }
  }

  private async orgUnitName(orgUnitId?: number): Promise<string | undefined> {
    if (!orgUnitId) return undefined;
    const unit = await this.orgUnits.findOne({ where: { id: orgUnitId } });
    if (!unit) {
      throw new BadRequestException(`orgUnitId ${orgUnitId} does not exist`);
    }
    return unit.name;
  }

  async create(dto: CreateUserDto): Promise<User> {
    const email = dto.email.trim().toLowerCase();
    await this.checkEmail(email);
    const orgUnitName = await this.orgUnitName(dto.orgUnitId);
    return this.users.save(
      this.users.create({
        ...dto,
        name: dto.name.trim(),
        email,
        initials: dto.initials ?? initialsOf(dto.name),
        userType: dto.userType ?? 'Internal',
        isActive: dto.isActive ?? true,
        orgUnitName,
      }),
    );
  }

  async update(id: number, dto: UpdateUserDto): Promise<User> {
    const user = await this.findOne(id);
    const changes: Partial<User> = { ...dto };
    if (dto.email !== undefined) {
      changes.email = dto.email.trim().toLowerCase();
      await this.checkEmail(changes.email, id);
    }
    if (dto.name !== undefined) {
      changes.name = dto.name.trim();
      if (dto.initials === undefined) changes.initials = initialsOf(dto.name);
    }
    if (dto.orgUnitId !== undefined) {
      changes.orgUnitName = await this.orgUnitName(dto.orgUnitId);
    }
    return this.users.save(this.users.merge(user, changes));
  }

  async remove(id: number): Promise<{ id: number; deleted: true }> {
    const user = await this.findOne(id);
    await this.users.softRemove(user);
    return { id, deleted: true };
  }
}
