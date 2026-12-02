import { Component, OnInit, inject, signal } from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { RouterLink } from '@angular/router';
import { ApiService } from './api.service';
import { Field, INITIATIVE_FIELDS, KEY_RESULT_FIELDS, OBJECTIVE_FIELDS, toPayload } from './fields';
import { FormCard } from './form-card';
import { Hierarchy, Level, TreeInitiative } from './models';

interface Editing { key: number; level: Level; id?: number; row: Record<string, any>; fields: Field[] }

const NOUN: Record<Level, string> = { objectives: 'objective', 'key-results': 'key result', initiatives: 'initiative' };

// Objective > key result > initiative > project, with add, edit and delete at each level.
@Component({
  selector: 'app-hierarchy-page',
  imports: [RouterLink, NgTemplateOutlet, FormCard],
  template: `
    <div class="head">
      <h1>Objectives and key results</h1>
      <div class="row-actions">
        <button class="primary" (click)="add('objectives')">New objective</button>
        <button (click)="add('key-results')">New key result</button>
        <button (click)="add('initiatives')">New initiative</button>
      </div>
    </div>
    <p class="muted">Projects are linked to initiatives on the project page. An initiative serves one or more key results.</p>

    @if (editing(); as e) {
      @for (x of [e]; track x.key) {
        <app-form-card
          [heading]="(x.id ? 'Edit ' : 'New ') + noun(x.level)"
          [fields]="x.fields"
          [initial]="x.row"
          [busy]="busy()"
          [error]="error()"
          (saved)="save($event)"
          (cancelled)="editing.set(null)"
        />
      }
    }

    @if (linking(); as l) {
      <section class="card form">
        <h3>Key results served by "{{ l.title }}"</h3>
        <div class="checks">
          @for (k of allKeyResults(); track k.id) {
            <label class="check"><input type="checkbox" [checked]="l.ids.has(k.id)" (change)="toggle(k.id)" /> {{ k.title }}</label>
          } @empty {
            <span class="muted">No key results yet.</span>
          }
        </div>
        @if (error()) {
          <p class="error">{{ error() }}</p>
        }
        <div class="actions">
          <button class="primary" [disabled]="busy()" (click)="saveLinks()">Save</button>
          <button (click)="linking.set(null)">Cancel</button>
        </div>
      </section>
    }

    @if (error() && !editing() && !linking()) {
      <p class="error">{{ error() }}</p>
    }

    @if (tree(); as t) {
      @for (o of t.objectives; track o.id) {
        <section class="card">
          <div class="head">
            <h2>{{ o.title }} <span class="badge">{{ o.status || '—' }}</span></h2>
            <div class="row-actions">
              <button (click)="edit('objectives', o.id)">Edit</button>
              <button class="danger" (click)="remove('objectives', o.id, o.title)">Delete</button>
            </div>
          </div>
          @for (k of o.keyResults; track k.id) {
            <div class="node">
              <div class="head">
                <h3>{{ k.title }} <span class="badge">{{ k.status || '—' }}</span> <span class="muted">{{ k.progress ?? 0 }}%</span></h3>
                <div class="row-actions">
                  <button (click)="edit('key-results', k.id)">Edit</button>
                  <button class="danger" (click)="remove('key-results', k.id, k.title)">Delete</button>
                </div>
              </div>
              @for (i of k.initiatives; track i.id) {
                <ng-container *ngTemplateOutlet="ini; context: { $implicit: i }" />
              } @empty {
                <p class="muted indent">No initiatives serve this key result.</p>
              }
            </div>
          } @empty {
            <p class="muted">No key results under this objective.</p>
          }
        </section>
      } @empty {
        <p class="muted">No objectives yet.</p>
      }

      @if (t.keyResultsWithoutObjective.length) {
        <section class="card">
          <h3>Key results without an objective</h3>
          @for (k of t.keyResultsWithoutObjective; track k.id) {
            <div class="head">
              <span>{{ k.title }} <span class="badge">{{ k.status || '—' }}</span></span>
              <div class="row-actions">
                <button (click)="edit('key-results', k.id)">Edit</button>
                <button class="danger" (click)="remove('key-results', k.id, k.title)">Delete</button>
              </div>
            </div>
          }
        </section>
      }

      @if (t.initiativesWithoutKeyResult.length) {
        <section class="card">
          <h3>Initiatives without a key result</h3>
          @for (i of t.initiativesWithoutKeyResult; track i.id) {
            <ng-container *ngTemplateOutlet="ini; context: { $implicit: i }" />
          }
        </section>
      }
    }

    <ng-template #ini let-i>
      <div class="node indent">
        <div class="head">
          <span><b>{{ i.title }}</b> <span class="badge">{{ i.status || '—' }}</span></span>
          <div class="row-actions">
            <button (click)="startLinks(i)">Key results</button>
            <button (click)="edit('initiatives', i.id)">Edit</button>
            <button class="danger" (click)="remove('initiatives', i.id, i.title)">Delete</button>
          </div>
        </div>
        <ul class="plain">
          @for (p of i.projects; track p.id) {
            <li><a [routerLink]="['/projects', p.id]">{{ p.title }}</a> <span class="muted">{{ p.status }}</span></li>
          } @empty {
            <li class="muted">No projects yet.</li>
          }
        </ul>
      </div>
    </ng-template>
  `,
})
export class HierarchyPage implements OnInit {
  private readonly api = inject(ApiService);

  protected readonly tree = signal<Hierarchy | null>(null);
  protected readonly editing = signal<Editing | null>(null);
  protected readonly linking = signal<{ id: number; title: string; ids: Set<number> } | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  private seq = 0;
  private linkedBefore = new Map<number, number[]>();

  ngOnInit(): void {
    this.load();
  }

  protected noun(l: Level): string {
    return NOUN[l];
  }

  protected allKeyResults(): { id: number; title: string }[] {
    const t = this.tree();
    if (!t) return [];
    return [...t.objectives.flatMap((o) => o.keyResults), ...t.keyResultsWithoutObjective];
  }

  private load(): void {
    this.api.hierarchy().subscribe({
      next: (t) => {
        this.tree.set(t);
        this.linkedBefore.clear();
        const visit = (kId: number, i: TreeInitiative) => this.linkedBefore.set(i.id, [...(this.linkedBefore.get(i.id) ?? []), kId]);
        t.objectives.forEach((o) => o.keyResults.forEach((k) => k.initiatives.forEach((i) => visit(k.id, i))));
        this.error.set('');
      },
      error: (e) => this.error.set(this.api.message(e)),
    });
  }

  private fieldsFor(level: Level): Field[] {
    if (level === 'objectives') return OBJECTIVE_FIELDS;
    if (level === 'initiatives') return INITIATIVE_FIELDS;
    const refs = (this.tree()?.objectives ?? []).map((o) => ({ id: o.id, label: o.title }));
    return KEY_RESULT_FIELDS.map((f) => (f.key === 'objectiveId' ? { ...f, refs } : f));
  }

  protected add(level: Level): void {
    this.error.set('');
    this.linking.set(null);
    this.editing.set({ key: ++this.seq, level, row: {}, fields: this.fieldsFor(level) });
  }

  protected edit(level: Level, id: number): void {
    this.error.set('');
    this.linking.set(null);
    this.api.getLevel(level, id).subscribe({
      next: (row) => this.editing.set({ key: ++this.seq, level, id, row, fields: this.fieldsFor(level) }),
      error: (e) => this.error.set(this.api.message(e)),
    });
  }

  protected save(values: Record<string, unknown>): void {
    const e = this.editing();
    if (!e) return;
    const body = toPayload(values, e.fields);
    const req = e.id ? this.api.updateLevel(e.level, e.id, body) : this.api.createLevel(e.level, body);
    this.busy.set(true);
    this.error.set('');
    req.subscribe({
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

  protected remove(level: Level, id: number, title: string): void {
    if (!confirm(`Delete ${NOUN[level]} "${title}"?`)) return;
    this.error.set('');
    this.api.deleteLevel(level, id).subscribe({
      next: () => this.load(),
      error: (err) => this.error.set(this.api.message(err)),
    });
  }

  protected startLinks(i: { id: number; title: string }): void {
    this.error.set('');
    this.editing.set(null);
    this.linking.set({ id: i.id, title: i.title, ids: new Set(this.linkedBefore.get(i.id) ?? []) });
  }

  protected toggle(krId: number): void {
    const l = this.linking();
    if (!l) return;
    const ids = new Set(l.ids);
    if (ids.has(krId)) ids.delete(krId);
    else ids.add(krId);
    this.linking.set({ ...l, ids });
  }

  protected saveLinks(): void {
    const l = this.linking();
    if (!l) return;
    this.busy.set(true);
    this.error.set('');
    this.api.setInitiativeKeyResults(l.id, [...l.ids]).subscribe({
      next: () => {
        this.busy.set(false);
        this.linking.set(null);
        this.load();
      },
      error: (err) => {
        this.busy.set(false);
        this.error.set(this.api.message(err));
      },
    });
  }
}
