import { Component, inject, input, output, signal } from '@angular/core';
import { ApiService } from './api.service';
import { Field, PanelConfig, toPayload } from './fields';
import { FormCard } from './form-card';
import { Milestone, Row, User } from './models';

// A list of rows that belong to a project (milestones, deliverables or approvals) with add, edit, delete.
@Component({
  selector: 'app-child-panel',
  imports: [FormCard],
  template: `
    <section class="card">
      <div class="head">
        <h2>{{ config().title }} <span class="count">{{ rows().length }}</span></h2>
        <button class="primary" (click)="startAdd()">Add {{ config().noun }}</button>
      </div>

      @if (editing() !== null) {
        <app-form-card
          [heading]="editing()!.id ? 'Edit ' + config().noun : 'New ' + config().noun"
          [fields]="config().fields"
          [initial]="editing()!.row"
          [milestones]="milestones()"
          [users]="users()"
          [busy]="busy()"
          [error]="error()"
          (saved)="save($event)"
          (cancelled)="editing.set(null)"
        />
      }

      @if (rows().length === 0) {
        <p class="muted">No {{ config().title.toLowerCase() }} yet.</p>
      } @else {
        <table>
          <thead>
            <tr>
              @for (c of config().columns; track c) {
                <th>{{ label(c) }}</th>
              }
              <th></th>
            </tr>
          </thead>
          <tbody>
            @for (r of rows(); track r['id']) {
              <tr>
                @for (c of config().columns; track c) {
                  <td>
                    @if (c === 'status') {
                      <span class="badge" [class]="badgeClass(r[c])">{{ r[c] || '—' }}</span>
                    } @else {
                      {{ show(r, c) }}
                    }
                  </td>
                }
                <td class="row-actions">
                  <button (click)="startEdit(r)">Edit</button>
                  <button class="danger" (click)="remove(r)">Delete</button>
                </td>
              </tr>
            }
          </tbody>
        </table>
      }
      @if (editing() === null && error()) {
        <p class="error">{{ error() }}</p>
      }
    </section>
  `,
})
export class ChildPanel {
  private readonly api = inject(ApiService);

  readonly config = input.required<PanelConfig>();
  readonly projectId = input.required<number>();
  readonly rows = input.required<Row[]>();
  readonly milestones = input<Milestone[]>([]);
  readonly users = input<User[]>([]);
  readonly changed = output<void>();

  protected readonly editing = signal<{ id?: number; row: Row } | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');

  protected label(key: string): string {
    return this.config().fields.find((f: Field) => f.key === key)?.label ?? key;
  }

  protected show(row: Row, key: string): string {
    const v = row[key];
    if (v === null || v === undefined || v === '') return '—';
    const type = this.config().fields.find((f: Field) => f.key === key)?.type;
    if (type === 'date') return String(v).slice(0, 10);
    if (type === 'milestone') return this.milestones().find((m) => m.id === v)?.title ?? `#${v}`;
    if (type === 'user') return this.users().find((u) => u.id === v)?.name ?? `User #${v}`;
    if (key === 'progress') return `${v}%`;
    return String(v);
  }

  protected badgeClass(status?: string): string {
    return 'badge ' + (status ?? 'none').toLowerCase().replace(/[^a-z]+/g, '-');
  }

  protected startAdd(): void {
    this.error.set('');
    this.editing.set({ row: {} });
  }

  protected startEdit(row: Row): void {
    this.error.set('');
    this.editing.set({ id: row['id'], row });
  }

  protected save(values: Row): void {
    const e = this.editing();
    if (!e) return;
    const body = toPayload(values, this.config().fields);
    const request = e.id
      ? this.api.updateChild(this.projectId(), this.config().path, e.id, body)
      : this.api.createChild(this.projectId(), this.config().path, body);
    this.busy.set(true);
    this.error.set('');
    request.subscribe({
      next: () => {
        this.busy.set(false);
        this.editing.set(null);
        this.changed.emit();
      },
      error: (err) => {
        this.busy.set(false);
        this.error.set(this.api.message(err));
      },
    });
  }

  protected remove(row: Row): void {
    if (!confirm(`Delete this ${this.config().noun}: "${row['title']}"?`)) return;
    this.error.set('');
    this.api.deleteChild(this.projectId(), this.config().path, row['id']).subscribe({
      next: () => this.changed.emit(),
      error: (err) => this.error.set(this.api.message(err)),
    });
  }
}
