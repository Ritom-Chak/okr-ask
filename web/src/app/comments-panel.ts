import { Component, OnInit, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from './api.service';
import { Comment, Deliverable, Milestone, User } from './models';

// Comments on the project, its milestones and its deliverables. The risk notebook reads the same rows.
@Component({
  selector: 'app-comments-panel',
  imports: [FormsModule],
  template: `
    <section class="card">
      <div class="head">
        <h2>Comments <span class="count">{{ comments().length }}</span></h2>
      </div>

      <form class="comment-form" (ngSubmit)="add()">
        <textarea rows="2" name="message" placeholder="Write a comment…" [(ngModel)]="message"></textarea>
        <div class="comment-row">
          <select name="target" [(ngModel)]="target">
            <option value="Project:0">On the project</option>
            @for (m of milestones(); track m.id) {
              <option [value]="'Milestone:' + m.id">Milestone: {{ m.title }}</option>
            }
            @for (d of deliverables(); track d.id) {
              <option [value]="'Deliverable:' + d.id">Deliverable: {{ d.title }}</option>
            }
          </select>
          <select name="author" [(ngModel)]="authorId" (ngModelChange)="rememberAuthor()">
            <option [ngValue]="null">Post as… (demo user)</option>
            @for (u of users(); track u.id) {
              <option [ngValue]="u.id">{{ u.name }}</option>
            }
          </select>
          <button type="submit" class="primary" [disabled]="busy() || !message.trim()">Add comment</button>
        </div>
      </form>
      @if (error()) {
        <p class="error">{{ error() }}</p>
      }

      @for (c of comments(); track c.id) {
        <div class="comment">
          <div class="meta">
            <b>{{ c.name }}</b>
            <span class="badge">{{ where(c) }}</span>
            <span class="muted">{{ (c.createdAt || '').slice(0, 16).replace('T', ' ') }}</span>
            <span class="spacer"></span>
            @if (editingId() !== c.id) {
              <button (click)="startEdit(c)">Edit</button>
              <button class="danger" (click)="remove(c)">Delete</button>
            }
          </div>
          @if (editingId() === c.id) {
            <textarea rows="2" name="edit" [(ngModel)]="editText"></textarea>
            <div class="actions">
              <button class="primary" [disabled]="busy() || !editText.trim()" (click)="saveEdit(c)">Save</button>
              <button (click)="editingId.set(null)">Cancel</button>
            </div>
          } @else {
            <p class="text">{{ c.message }}</p>
          }
        </div>
      } @empty {
        <p class="muted">No comments yet.</p>
      }
    </section>
  `,
})
export class CommentsPanel implements OnInit {
  private readonly api = inject(ApiService);

  readonly projectId = input.required<number>();
  readonly milestones = input<Milestone[]>([]);
  readonly deliverables = input<Deliverable[]>([]);
  readonly users = input<User[]>([]);

  protected readonly comments = signal<Comment[]>([]);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly editingId = signal<number | null>(null);

  protected message = '';
  protected authorId: number | null = this.savedAuthor();
  protected target = 'Project:0';
  protected editText = '';

  // The chosen author is remembered in this browser only, as a light demo convenience.
  private savedAuthor(): number | null {
    try {
      const v = localStorage.getItem('okr-ask.author');
      return v ? Number(v) : null;
    } catch {
      return null;
    }
  }

  protected rememberAuthor(): void {
    try {
      if (this.authorId === null) localStorage.removeItem('okr-ask.author');
      else localStorage.setItem('okr-ask.author', String(this.authorId));
    } catch {
      /* storage unavailable: ignore */
    }
  }

  ngOnInit(): void {
    this.load();
  }

  private load(): void {
    this.api.listComments(this.projectId()).subscribe({
      next: (rows) => this.comments.set(rows),
      error: (err) => this.error.set(this.api.message(err)),
    });
  }

  protected where(c: Comment): string {
    if (c.entityName === 'Milestone') {
      return 'Milestone: ' + (this.milestones().find((m) => m.id === c.entityId)?.title ?? `#${c.entityId}`);
    }
    if (c.entityName === 'Deliverable') {
      return 'Deliverable: ' + (this.deliverables().find((d) => d.id === c.entityId)?.title ?? `#${c.entityId}`);
    }
    return 'Project';
  }

  protected add(): void {
    const [entityName, id] = this.target.split(':');
    const body: Record<string, unknown> = { message: this.message.trim() };
    if (entityName !== 'Project') {
      body['entityName'] = entityName;
      body['entityId'] = Number(id);
    }
    if (this.authorId !== null) body['userId'] = this.authorId;
    this.busy.set(true);
    this.error.set('');
    this.api.createComment(this.projectId(), body).subscribe({
      next: () => {
        this.busy.set(false);
        this.message = '';
        this.load();
      },
      error: (err) => {
        this.busy.set(false);
        this.error.set(this.api.message(err));
      },
    });
  }

  protected startEdit(c: Comment): void {
    this.editText = c.message;
    this.editingId.set(c.id);
  }

  protected saveEdit(c: Comment): void {
    this.busy.set(true);
    this.api.updateComment(this.projectId(), c.id, this.editText.trim()).subscribe({
      next: () => {
        this.busy.set(false);
        this.editingId.set(null);
        this.load();
      },
      error: (err) => {
        this.busy.set(false);
        this.error.set(this.api.message(err));
      },
    });
  }

  protected remove(c: Comment): void {
    if (!confirm('Delete this comment?')) return;
    this.api.deleteComment(this.projectId(), c.id).subscribe({
      next: () => this.load(),
      error: (err) => this.error.set(this.api.message(err)),
    });
  }
}
