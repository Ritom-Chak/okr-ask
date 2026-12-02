import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ApiService } from './api.service';
import { APPROVALS, DELIVERABLES, MILESTONES, PROJECT_FIELDS, toPayload } from './fields';
import { ChildPanel } from './child-panel';
import { CommentsPanel } from './comments-panel';
import { FormCard } from './form-card';
import { InitiativesPanel } from './initiatives-panel';
import { Project, User } from './models';

@Component({
  selector: 'app-project-detail',
  imports: [RouterLink, ChildPanel, CommentsPanel, FormCard, InitiativesPanel],
  template: `
    <p><a routerLink="/">← All projects</a></p>
    @if (error() && !project()) {
      <p class="error">{{ error() }}</p>
    }
    @if (project(); as p) {
      <section class="card">
        <div class="head">
          <div>
            <h1>{{ p.title }}</h1>
            <p class="muted">{{ p.code || 'no code' }} · {{ p.type || 'no type' }} · {{ p.priority || 'no priority' }}</p>
          </div>
          <div class="row-actions">
            <button (click)="editing.set(true)">Edit project</button>
            <button class="danger" (click)="remove(p)">Delete</button>
          </div>
        </div>
        <div class="facts">
          <div><span>Status</span><b class="badge" [class]="slug(p.status)">{{ p.status || '—' }}</b></div>
          <div><span>Health</span><b class="badge" [class]="slug(p.health)">{{ p.health || '—' }}</b></div>
          <div><span>Progress</span><b>{{ p.progress }}%</b></div>
          <div><span>Dates</span><b>{{ (p.startDate || '').slice(0, 10) || '—' }} to {{ (p.endDate || '').slice(0, 10) || '—' }}</b></div>
          <div><span>Budget</span><b>{{ money(p.totalBudget, p.currencyIsoCode) }}</b></div>
          <div><span>Cost to date</span><b>{{ money(p.actualCostToDate, p.currencyIsoCode) }}</b></div>
        </div>
        @if (p.description) {
          <p>{{ p.description }}</p>
        }
      </section>

      @if (editing()) {
        <app-form-card
          heading="Edit project"
          [fields]="projectFields"
          [initial]="p"
          [busy]="busy()"
          [error]="error()"
          (saved)="update($event)"
          (cancelled)="editing.set(false)"
        />
      }

      <app-initiatives-panel [projectId]="p.id" />
      <app-child-panel [config]="milestonesCfg" [projectId]="p.id" [rows]="p.milestones ?? []" (changed)="load()" />
      <app-child-panel
        [config]="deliverablesCfg"
        [projectId]="p.id"
        [rows]="p.deliverables ?? []"
        [milestones]="p.milestones ?? []"
        (changed)="load()"
      />
      <app-child-panel [config]="approvalsCfg" [projectId]="p.id" [rows]="p.approvals ?? []" [users]="users()" (changed)="load()" />
      <app-comments-panel [users]="users()" [projectId]="p.id" [milestones]="p.milestones ?? []" [deliverables]="p.deliverables ?? []" />
    }
  `,
})
export class ProjectDetail implements OnInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  protected readonly projectFields = PROJECT_FIELDS;
  protected readonly milestonesCfg = MILESTONES;
  protected readonly deliverablesCfg = DELIVERABLES;
  protected readonly approvalsCfg = APPROVALS;

  protected readonly project = signal<Project | null>(null);
  protected readonly users = signal<User[]>([]);
  protected readonly editing = signal(false);
  protected readonly busy = signal(false);
  protected readonly error = signal('');

  private id = 0;

  ngOnInit(): void {
    this.api.activeUsers().subscribe({ next: (r) => this.users.set(r.data), error: () => this.users.set([]) });
    this.route.paramMap.subscribe((params) => {
      this.id = Number(params.get('id'));
      this.load();
    });
  }

  protected slug(v?: string): string {
    return 'badge ' + (v ?? 'none').toLowerCase().replace(/[^a-z]+/g, '-');
  }

  protected money(v: number, currency?: string): string {
    return `${currency ?? ''} ${Number(v ?? 0).toLocaleString()}`.trim();
  }

  protected load(): void {
    this.api.getProject(this.id).subscribe({
      next: (p) => {
        this.project.set(p);
        this.error.set('');
      },
      error: (err) => this.error.set(this.api.message(err)),
    });
  }

  protected update(values: Record<string, unknown>): void {
    this.busy.set(true);
    this.error.set('');
    this.api.updateProject(this.id, toPayload(values, PROJECT_FIELDS)).subscribe({
      next: () => {
        this.busy.set(false);
        this.editing.set(false);
        this.load();
      },
      error: (err) => {
        this.busy.set(false);
        this.error.set(this.api.message(err));
      },
    });
  }

  protected remove(p: Project): void {
    if (!confirm(`Delete project "${p.title}" and everything under it?`)) return;
    this.api.deleteProject(p.id).subscribe({
      next: () => this.router.navigate(['/']),
      error: (err) => this.error.set(this.api.message(err)),
    });
  }
}
