import { BadRequestException, Injectable } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import { Approval, ApprovalStatus, Project, User } from '@app/common';
import { CreateApprovalDto, UpdateApprovalDto } from './dto/approval.dto';
import { ProjectScopedService } from './project-scoped.service';

@Injectable()
export class ApprovalsService extends ProjectScopedService<Approval> {
  constructor(
    @InjectRepository(Approval) repo: Repository<Approval>,
    @InjectRepository(Project) projects: Repository<Project>,
    @InjectRepository(User) private readonly users: Repository<User>,
  ) {
    super(repo, projects, 'Approval');
  }

  private async checkUser(userId?: number) {
    if (!userId) return;
    const found = await this.users.findOne({ where: { id: userId } });
    if (!found)
      throw new BadRequestException(`requestedById ${userId} does not exist`);
  }

  async create(projectId: number, dto: CreateApprovalDto) {
    await this.assertProject(projectId);
    await this.checkUser(dto.requestedById);
    const status = dto.status ?? ApprovalStatus.PENDING;
    const decidedAt =
      dto.decidedAt ??
      (status === ApprovalStatus.PENDING ? undefined : new Date());
    return this.repo.save(
      this.repo.create({ ...dto, status, decidedAt, projectId }),
    );
  }

  async update(projectId: number, id: number, dto: UpdateApprovalDto) {
    const row = await this.findOne(projectId, id);
    await this.checkUser(dto.requestedById);
    const changes: Partial<Approval> = { ...dto };
    if (dto.status === ApprovalStatus.PENDING) {
      changes.decidedAt = null as any;
    } else if (dto.status && !dto.decidedAt && !row.decidedAt) {
      changes.decidedAt = new Date();
    }
    return this.repo.save(this.repo.merge(row, changes));
  }
}
