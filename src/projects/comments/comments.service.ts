import {
  BadRequestException,
  Injectable,
  NotFoundException,
} from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Brackets, Repository } from 'typeorm';
import {
  Comment,
  Deliverable,
  EntityName,
  Milestone,
  Project,
  User,
} from '@app/common';
import {
  CreateCommentDto,
  ListCommentsQuery,
  UpdateCommentDto,
} from './dto/comment.dto';

const DEFAULT_NAME = 'Demo User';
const DEFAULT_EMAIL = 'demo.user@okr-ask.local';

// Comments on a project, its milestones and its deliverables. The risk pipeline reads the same
// rows (entityName + entityId), so a comment added here is picked up on its next run.
@Injectable()
export class CommentsService {
  constructor(
    @InjectRepository(Comment) private readonly comments: Repository<Comment>,
    @InjectRepository(Project) private readonly projects: Repository<Project>,
    @InjectRepository(Milestone)
    private readonly milestones: Repository<Milestone>,
    @InjectRepository(Deliverable)
    private readonly deliverables: Repository<Deliverable>,
    @InjectRepository(User) private readonly users: Repository<User>,
  ) {}

  private async assertProject(projectId: number): Promise<void> {
    const found = await this.projects.findOne({ where: { id: projectId } });
    if (!found) throw new NotFoundException(`Project ${projectId} not found`);
  }

  // Checks that the target belongs to this project and returns its entity pair.
  private async resolveTarget(
    projectId: number,
    entityName?: EntityName,
    entityId?: number,
  ): Promise<{ entityName: EntityName; entityId: number }> {
    const name = entityName ?? EntityName.PROJECT;
    if (name === EntityName.PROJECT) {
      if (entityId !== undefined && entityId !== projectId) {
        throw new BadRequestException(
          'entityId must be the project id for a project comment',
        );
      }
      return { entityName: name, entityId: projectId };
    }
    if (entityId === undefined) {
      throw new BadRequestException(`entityId is required for ${name}`);
    }
    const repo: Repository<{ id: number; projectId: number }> =
      name === EntityName.MILESTONE
        ? (this.milestones as any)
        : (this.deliverables as any);
    const target = await repo.findOne({ where: { id: entityId, projectId } });
    if (!target) {
      throw new NotFoundException(
        `${name} ${entityId} not found on project ${projectId}`,
      );
    }
    return { entityName: name, entityId };
  }

  async list(projectId: number, query: ListCommentsQuery): Promise<Comment[]> {
    await this.assertProject(projectId);
    if (query.entityName || query.entityId !== undefined) {
      const target = await this.resolveTarget(
        projectId,
        query.entityName,
        query.entityId,
      );
      return this.comments.find({
        where: target,
        order: { createdAt: 'DESC', id: 'DESC' },
      });
    }

    const [ms, ds] = await Promise.all([
      this.milestones.find({ where: { projectId }, select: { id: true } }),
      this.deliverables.find({ where: { projectId }, select: { id: true } }),
    ]);
    const qb = this.comments.createQueryBuilder('c');
    qb.where(
      new Brackets((w) => {
        w.where('c.entityName = :project AND c.entityId = :pid', {
          project: EntityName.PROJECT,
          pid: projectId,
        });
        if (ms.length) {
          w.orWhere('c.entityName = :ms AND c.entityId IN (:...mids)', {
            ms: EntityName.MILESTONE,
            mids: ms.map((m) => m.id),
          });
        }
        if (ds.length) {
          w.orWhere('c.entityName = :ds AND c.entityId IN (:...dids)', {
            ds: EntityName.DELIVERABLE,
            dids: ds.map((d) => d.id),
          });
        }
      }),
    );
    return qb
      .orderBy('c.createdAt', 'DESC')
      .addOrderBy('c.id', 'DESC')
      .getMany();
  }

  // The author is a user when userId is given, otherwise the typed name or the demo default.
  private async resolveAuthor(dto: CreateCommentDto) {
    if (dto.userId === undefined) {
      return {
        name: dto.name?.trim() || DEFAULT_NAME,
        email: dto.email ?? DEFAULT_EMAIL,
        userId: undefined,
      };
    }
    const user = await this.users.findOne({ where: { id: dto.userId } });
    if (!user) {
      throw new BadRequestException(`userId ${dto.userId} does not exist`);
    }
    if (!user.isActive) {
      throw new BadRequestException(`User ${user.name} is not active`);
    }
    return { name: user.name, email: user.email, userId: user.id };
  }

  async create(projectId: number, dto: CreateCommentDto): Promise<Comment> {
    await this.assertProject(projectId);
    const target = await this.resolveTarget(
      projectId,
      dto.entityName,
      dto.entityId,
    );
    const author = await this.resolveAuthor(dto);
    return this.comments.save(
      this.comments.create({
        message: dto.message.trim(),
        ...author,
        ...target,
      }),
    );
  }

  // Finds a comment and checks that it belongs to this project.
  private async findInProject(projectId: number, id: number): Promise<Comment> {
    await this.assertProject(projectId);
    const row = await this.comments.findOne({ where: { id } });
    if (!row) throw new NotFoundException(`Comment ${id} not found`);
    await this.resolveTarget(projectId, row.entityName, row.entityId).catch(
      () => {
        throw new NotFoundException(
          `Comment ${id} not found on project ${projectId}`,
        );
      },
    );
    return row;
  }

  async update(
    projectId: number,
    id: number,
    dto: UpdateCommentDto,
  ): Promise<Comment> {
    const row = await this.findInProject(projectId, id);
    return this.comments.save(
      this.comments.merge(row, { message: dto.message.trim() }),
    );
  }

  async remove(
    projectId: number,
    id: number,
  ): Promise<{ id: number; deleted: true }> {
    const row = await this.findInProject(projectId, id);
    await this.comments.softRemove(row);
    return { id, deleted: true };
  }
}
