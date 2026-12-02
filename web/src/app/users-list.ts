import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from './api.service';
import { USER_FIELDS, toForm, toPayload } from './fields';
import { FormCard } from './form-card';
import { User } from './models';

const PAGE_SIZE = 15;

@Component({
  selector: 'app-users-list',
  imports: [FormsModule, FormCard],
  template: `
    <div class="head">
      <h1>Users</h1>
      <button class="primary" (click)="startAdd()">New user</button>
    </div>

    @if (editing() !== null) {
      @for (e of [editing()!]; track e.key) {
        <app-form-card
          [heading]="e.id ? 'Edit user' : 'New user'"
          [fields]="fields"
          [initial]="e.row"
          [busy]="busy()"
          [error]="error()"
          (saved)="save($event)"
          (cancelled)="editing.set(null)"
        />
      }
    }

    <div class="filters">
      <input type="search" placeholder="Search name or email" [(ngModel)]="q" (ngModelChange)="reload()" />
      <select [(ngModel)]="active" (ngModelChange)="reload()">
        <option value="">Active and inactive</option>
        <option value="true">Active only</option>
        <option value="false">Inactive only</option>
      </select>
    </div>

    @if (error() && editing() === null) {
      <p class="error">{{ error() }}</p>
    }

    <section class="card">
      <table>
        <thead>
          <tr><th>Name</th><th>Email</th><th>Type</th><th>Org unit</th><th>Status</th><th></th></tr>
        </thead>
        <tbody>
          @for (u of users(); track u.id) {
            <tr>
              <td>{{ u.name }}</td>
              <td>{{ u.email }}</td>
              <td>{{ u.userType || '—' }}</td>
              <td>{{ u.orgUnitName || '—' }}</td>
              <td><span class="badge" [class]="u.isActive ? 'badge healthy' : 'badge cancelled'">{{ u.isActive ? 'Active' : 'Inactive' }}</span></td>
              <td class="row-actions">
                <button (click)="startEdit(u)">Edit</button>
                <button class="danger" (click)="remove(u)">Delete</button>
              </td>
            </tr>
          } @empty {
            <tr><td colspan="6" class="muted">{{ loading() ? 'Loading…' : 'No users match.' }}</td></tr>
          }
        </tbody>
      </table>
      <div class="pager">
        <span class="muted">{{ total() }} users</span>
        <button [disabled]="page() <= 1" (click)="go(page() - 1)">Previous</button>
        <span>Page {{ page() }} of {{ pages() }}</span>
        <button [disabled]="page() >= pages()" (click)="go(page() + 1)">Next</button>
      </div>
    </section>
  `,
})
export class UsersList implements OnInit {
  private readonly api = inject(ApiService);

  protected readonly fields = USER_FIELDS;
  protected readonly users = signal<User[]>([]);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly pages = signal(1);
  protected readonly loading = signal(false);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly editing = signal<{ key: number; id?: number; row: Record<string, any> } | null>(null);

  protected q = '';
  protected active = '';
  private seq = 0;

  ngOnInit(): void {
    this.load();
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
      .listUsers({
        page: this.page(),
        limit: PAGE_SIZE,
        q: this.q.trim(),
        isActive: this.active === '' ? undefined : this.active === 'true',
      })
      .subscribe({
        next: (res) => {
          this.users.set(res.data);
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

  protected startAdd(): void {
    this.error.set('');
    this.editing.set({ key: ++this.seq, row: toForm({}, USER_FIELDS) });
  }

  protected startEdit(u: User): void {
    this.error.set('');
    this.editing.set({ key: ++this.seq, id: u.id, row: u as unknown as Record<string, any> });
  }

  protected save(values: Record<string, unknown>): void {
    const e = this.editing();
    if (!e) return;
    const body = toPayload(values, USER_FIELDS);
    const request = e.id ? this.api.updateUser(e.id, body) : this.api.createUser(body);
    this.busy.set(true);
    this.error.set('');
    request.subscribe({
      next: () => {
        this.busy.set(false);
        this.editing.set(null);
        this.load();
      },
      error: (err) => {
        this.busy.set(false);
        this.error.set(this.api.message(err));
      },
    });
  }

  protected remove(u: User): void {
    if (!confirm(`Delete user "${u.name}"? Their old comments keep the name.`)) return;
    this.api.deleteUser(u.id).subscribe({
      next: () => this.load(),
      error: (err) => this.error.set(this.api.message(err)),
    });
  }
}
