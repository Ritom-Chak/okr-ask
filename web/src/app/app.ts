import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink, RouterOutlet } from '@angular/router';
import { ApiService } from './api.service';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink],
  template: `
    <header>
      <a routerLink="/" class="brand">okr-ask</a>
      <a routerLink="/">Projects</a>
      <a routerLink="/okr">Objectives</a>
      <a routerLink="/users">Users</a>
      <span class="spacer"></span>
      <span class="muted"><span class="dot" [class.ok]="up() === true" [class.bad]="up() === false"></span>{{ label() }}</span>
    </header>
    <main><router-outlet /></main>
  `,
})
export class App implements OnInit {
  private readonly api = inject(ApiService);
  protected readonly up = signal<boolean | null>(null);
  protected readonly label = signal('checking API');

  ngOnInit(): void {
    this.api.health().subscribe({
      next: (h) => {
        this.up.set(h.status === 'ok' && h.database === 'up');
        this.label.set(this.up() ? 'API and database up' : 'API up, database down');
      },
      error: () => {
        this.up.set(false);
        this.label.set('API not reachable');
      },
    });
  }
}
