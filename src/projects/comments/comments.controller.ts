import {
  Body,
  Controller,
  Delete,
  Get,
  Param,
  ParseIntPipe,
  Post,
  Put,
  Query,
} from '@nestjs/common';
import { CommentsService } from './comments.service';
import {
  CreateCommentDto,
  ListCommentsQuery,
  UpdateCommentDto,
} from './dto/comment.dto';

@Controller('projects/:projectId/comments')
export class CommentsController {
  constructor(private readonly service: CommentsService) {}

  @Get()
  list(
    @Param('projectId', ParseIntPipe) projectId: number,
    @Query() query: ListCommentsQuery,
  ) {
    return this.service.list(projectId, query);
  }

  @Post()
  create(
    @Param('projectId', ParseIntPipe) projectId: number,
    @Body() dto: CreateCommentDto,
  ) {
    return this.service.create(projectId, dto);
  }

  @Put(':id')
  update(
    @Param('projectId', ParseIntPipe) projectId: number,
    @Param('id', ParseIntPipe) id: number,
    @Body() dto: UpdateCommentDto,
  ) {
    return this.service.update(projectId, id, dto);
  }

  @Delete(':id')
  remove(
    @Param('projectId', ParseIntPipe) projectId: number,
    @Param('id', ParseIntPipe) id: number,
  ) {
    return this.service.remove(projectId, id);
  }
}
