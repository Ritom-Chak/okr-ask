import { Component, OnInit, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from './api.service';
import { InitiativeRef } from './models';

// The initiatives a project belongs to: remove one, or add another from the list of all initiatives.
@Component({
  selector: 'app-initiatives-panel',
  imports: [FormsModule],
  template: `
    <section class="card">
      <h3>Initiatives</h3>
      <p class="muted">The initiatives this project delivers. They roll up to key results and objectives.</p>
      @if (error()) {
        <p class="error">{{ error() }}</p>
      }
      <div class="chips">
        @for (i of linked(); track i.id) {
          <span class="badge">{{ i.title }} <button class="link" (click)="remove(i)" title="Remove from this project">×</button></span>
        } @empty {
          <span class="muted">Not linked to any initiative.</span>
        }
      </div>
      <div class="filters">
        <select [(ngModel)]="pick">
          <option [ngValue]="null">Add an initiative…</option>
          @for (i of available(); track i.id) {
            <option [ngValue]="i.id">{{ i.title }}</option>
          }
        </select>
        <button class="primary" [disabled]="pick === null || busy()" (click)="add()">Add</button>
      </div>
    </section>
  `,
})
export class InitiativesPanel implements OnInit {
  private readonly api = inject(ApiService);
  readonly projectId = input.required<number>();

  protected readonly linked = signal<InitiativeRef[]>([]);
  protected readonly all = signal<InitiativeRef[]>([]);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected pick: number | null = null;

  ngOnInit(): void {
    this.api.projectInitiatives(this.projectId()).subscribe({
      next: (r) => this.linked.set(r),
      error: (e) => this.error.set(this.api.message(e)),
    });
    this.api.listLevel('initiatives').subscribe({
      next: (r) => this.all.set(r.data as InitiativeRef[]),
      error: (e) => this.error.set(this.api.message(e)),
    });
  }

  protected available(): InitiativeRef[] {
    const have = new Set(this.linked().map((i) => i.id));
    return this.all().filter((i) => !have.has(i.id));
  }

  protected add(): void {
    if (this.pick === null) return;
    this.save([...this.linked().map((i) => i.id), this.pick]);
    this.pick = null;
  }

  protected remove(i: InitiativeRef): void {
    this.save(this.linked().filter((x) => x.id !== i.id).map((x) => x.id));
  }

  private save(ids: number[]): void {
    this.busy.set(true);
    this.error.set('');
    this.api.setProjectInitiatives(this.projectId(), ids).subscribe({
      next: (r) => {
        this.linked.set(r);
        this.busy.set(false);
      },
      error: (e) => {
        this.busy.set(false);
        this.error.set(this.api.message(e));
      },
    });
  }
}
