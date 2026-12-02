import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService } from './api.service';
import { PROJECT_FIELDS, toPayload } from './fields';
import { FormCard } from './form-card';
import { Project } from './models';

const PAGE_SIZE = 10;

@Component({
  selector: 'app-projects-list',
  imports: [FormsModule, RouterLink, FormCard],
  template: `
    <div class="head">
      <h1>Projects</h1>
      <button class="primary" (click)="adding.set(true)">New project</button>
    </div>

    @if (adding()) {
      <app-form-card
        heading="New project"
        [fields]="fields"
        [busy]="busy()"
        [error]="error()"
        (saved)="create($event)"
        (cancelled)="adding.set(false)"
      />
    }

    <div class="filters">
      <input type="search" placeholder="Search title or code" [(ngModel)]="q" (ngModelChange)="reload()" />
      <select [(ngModel)]="status" (ngModelChange)="reload()">
        <option value="">Any status</option>
        @for (s of statuses; track s) {
          <option [value]="s">{{ s }}</option>
        }
      </select>
      <select [(ngModel)]="health" (ngModelChange)="reload()">
        <option value="">Any health</option>
        @for (h of healths; track h) {
          <option [value]="h">{{ h }}</option>
        }
      </select>
    </div>

    @if (error() && !adding()) {
      <p class="error">{{ error() }}</p>
    }

    <section class="card">
      <table>
        <thead>
          <tr><th>Code</th><th>Title</th><th>Status</th><th>Health</th><th>Progress</th><th>Ends</th><th></th></tr>
        </thead>
        <tbody>
          @for (p of projects(); track p.id) {
            <tr>
              <td>{{ p.code || '—' }}</td>
              <td><a [routerLink]="['/projects', p.id]">{{ p.title }}</a></td>
              <td><span class="badge" [class]="slug(p.status)">{{ p.status || '—' }}</span></td>
              <td><span class="badge" [class]="slug(p.health)">{{ p.health || '—' }}</span></td>
              <td>
                <div class="bar"><div [style.width.%]="p.progress"></div></div>
                <small>{{ p.progress }}%</small>
              </td>
              <td>{{ (p.endDate || '').slice(0, 10) || '—' }}</td>
              <td class="row-actions">
                <button (click)="open(p)">Open</button>
                <button class="danger" (click)="remove(p)">Delete</button>
              </td>
            </tr>
          } @empty {
            <tr><td colspan="7" class="muted">{{ loading() ? 'Loading…' : 'No projects match.' }}</td></tr>
          }
        </tbody>
      </table>
      <div class="pager">
        <span class="muted">{{ total() }} projects</span>
        <button [disabled]="page() <= 1" (click)="go(page() - 1)">Previous</button>
        <span>Page {{ page() }} of {{ pages() }}</span>
        <button [disabled]="page() >= pages()" (click)="go(page() + 1)">Next</button>
      </div>
    </section>
  `,
})
export class ProjectsList implements OnInit {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);

  protected readonly fields = PROJECT_FIELDS;
  protected readonly statuses = PROJECT_FIELDS.find((f) => f.key === 'status')!.options!;
  protected readonly healths = ['Healthy', 'Needs Attention', 'At Risk'];

  protected readonly projects = signal<Project[]>([]);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly pages = signal(1);
  protected readonly loading = signal(false);
  protected readonly adding = signal(false);
  protected readonly busy = signal(false);
  protected readonly error = signal('');

  protected q = '';
  protected status = '';
  protected health = '';

  ngOnInit(): void {
    this.load();
  }

  protected slug(v?: string): string {
    return 'badge ' + (v ?? 'none').toLowerCase().replace(/[^a-z]+/g, '-');
  }

  protected reload(): void {
    this.page.set(1);
    this.load();
  }

  protected go(p: number): void {
    this.page.set(p);
    this.load();
  }

  private load(): void {
    this.loading.set(true);
    this.api
      .listProjects({ page: this.page(), limit: PAGE_SIZE, q: this.q.trim(), status: this.status, health: this.health })
      .subscribe({
        next: (res) => {
          this.projects.set(res.data);
          this.total.set(res.total);
          this.pages.set(Math.max(1, Math.ceil(res.total / res.limit)));
          this.loading.set(false);
          this.error.set('');
        },
        error: (err) => {
          this.loading.set(false);
          this.error.set(this.api.message(err));
        },
      });
  }

  protected open(p: Project): void {
    this.router.navigate(['/projects', p.id]);
  }

  protected create(values: Record<string, unknown>): void {
    this.busy.set(true);
    this.error.set('');
    this.api.createProject(toPayload(values, PROJECT_FIELDS)).subscribe({
      next: (p) => {
        this.busy.set(false);
        this.adding.set(false);
        this.router.navigate(['/projects', p.id]);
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
      next: () => this.load(),
      error: (err) => this.error.set(this.api.message(err)),
    });
  }
}
