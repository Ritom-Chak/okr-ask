import { Component, OnInit, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Field, toForm } from './fields';
import { Milestone, Row, User } from './models';

// One create/edit form, driven by a field list. Used for projects and for the three child lists.
@Component({
  selector: 'app-form-card',
  imports: [FormsModule],
  template: `
    <form class="card form" (ngSubmit)="saved.emit(form)">
      <h3>{{ heading() }}</h3>
      <div class="grid">
        @for (f of fields(); track f.key) {
          <label [class.wide]="f.type === 'textarea'">
            <span>{{ f.label }}@if (f.required) { <b> *</b> }</span>
            @switch (f.type) {
              @case ('textarea') {
                <textarea rows="3" [name]="f.key" [(ngModel)]="form[f.key]"></textarea>
              }
              @case ('select') {
                <select [name]="f.key" [(ngModel)]="form[f.key]">
                  <option value="">(none)</option>
                  @for (o of choices(f); track o) {
                    <option [value]="o">{{ o }}</option>
                  }
                </select>
              }
              @case ('milestone') {
                <select [name]="f.key" [(ngModel)]="form[f.key]">
                  <option [ngValue]="null">(none)</option>
                  @for (m of milestones(); track m.id) {
                    <option [ngValue]="m.id">{{ m.title }}</option>
                  }
                </select>
              }
              @case ('user') {
                <select [name]="f.key" [(ngModel)]="form[f.key]">
                  <option [ngValue]="null">(none)</option>
                  @for (u of users(); track u.id) {
                    <option [ngValue]="u.id">{{ u.name }}</option>
                  }
                </select>
              }
              @case ('ref') {
                <select [name]="f.key" [(ngModel)]="form[f.key]">
                  <option [ngValue]="null">(none)</option>
                  @for (r of f.refs ?? []; track r.id) {
                    <option [ngValue]="r.id">{{ r.label }}</option>
                  }
                </select>
              }
              @case ('bool') {
                <select [name]="f.key" [(ngModel)]="form[f.key]">
                  <option [ngValue]="true">Yes</option>
                  <option [ngValue]="false">No</option>
                </select>
              }
              @case ('number') {
                <input type="number" step="any" min="0" [attr.max]="f.max ?? null" [name]="f.key" [(ngModel)]="form[f.key]" />
              }
              @case ('date') {
                <input type="date" [name]="f.key" [(ngModel)]="form[f.key]" />
              }
              @default {
                <input type="text" [name]="f.key" [required]="!!f.required" [(ngModel)]="form[f.key]" />
              }
            }
          </label>
        }
      </div>
      @if (error()) {
        <p class="error">{{ error() }}</p>
      }
      <div class="actions">
        <button type="submit" class="primary" [disabled]="busy()">{{ busy() ? 'Saving…' : 'Save' }}</button>
        <button type="button" (click)="cancelled.emit()">Cancel</button>
      </div>
    </form>
  `,
})
export class FormCard implements OnInit {
  readonly heading = input.required<string>();
  readonly fields = input.required<Field[]>();
  readonly initial = input<Row>({});
  readonly milestones = input<Milestone[]>([]);
  readonly users = input<User[]>([]);
  readonly busy = input(false);
  readonly error = input('');
  readonly saved = output<Row>();
  readonly cancelled = output<void>();

  protected form: Row = {};

  ngOnInit(): void {
    this.form = toForm(this.initial(), this.fields());
  }

  // Keeps a value that is not in the list (old data) selectable instead of silently blank.
  protected choices(f: Field): string[] {
    const current = this.form[f.key];
    const base = f.options ?? [];
    return current && !base.includes(current) ? [...base, current] : base;
  }
}
