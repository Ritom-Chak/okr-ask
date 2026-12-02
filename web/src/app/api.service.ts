import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { ChildPath, Comment, Hierarchy, InitiativeRef, Level, Page, Project, Row, User } from './models';

// The API prefix is /nlq. The dev server proxies it to the NestJS app (see proxy.conf.json).
const BASE = '/nlq';

export interface ListQuery {
  page: number;
  limit: number;
  q?: string;
  status?: string;
  health?: string;
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);

  health(): Observable<{ status: string; database: string }> {
    return this.http.get<{ status: string; database: string }>(`${BASE}/health`);
  }

  listProjects(query: ListQuery): Observable<Page<Project>> {
    let params = new HttpParams().set('page', query.page).set('limit', query.limit);
    if (query.q) params = params.set('q', query.q);
    if (query.status) params = params.set('status', query.status);
    if (query.health) params = params.set('health', query.health);
    return this.http.get<Page<Project>>(`${BASE}/projects`, { params });
  }

  getProject(id: number): Observable<Project> {
    return this.http.get<Project>(`${BASE}/projects/${id}`);
  }

  createProject(body: Row): Observable<Project> {
    return this.http.post<Project>(`${BASE}/projects`, body);
  }

  updateProject(id: number, body: Row): Observable<Project> {
    return this.http.put<Project>(`${BASE}/projects/${id}`, body);
  }

  deleteProject(id: number): Observable<unknown> {
    return this.http.delete(`${BASE}/projects/${id}`);
  }

  createChild(projectId: number, path: ChildPath, body: Row): Observable<Row> {
    return this.http.post<Row>(`${BASE}/projects/${projectId}/${path}`, body);
  }

  updateChild(projectId: number, path: ChildPath, id: number, body: Row): Observable<Row> {
    return this.http.put<Row>(`${BASE}/projects/${projectId}/${path}/${id}`, body);
  }

  deleteChild(projectId: number, path: ChildPath, id: number): Observable<unknown> {
    return this.http.delete(`${BASE}/projects/${projectId}/${path}/${id}`);
  }

  listUsers(query: { page: number; limit: number; q?: string; isActive?: boolean }): Observable<Page<User>> {
    let params = new HttpParams().set('page', query.page).set('limit', query.limit);
    if (query.q) params = params.set('q', query.q);
    if (query.isActive !== undefined) params = params.set('isActive', query.isActive);
    return this.http.get<Page<User>>(`${BASE}/users`, { params });
  }

  // Active users for the dropdowns (author, requested by).
  activeUsers(): Observable<Page<User>> {
    return this.listUsers({ page: 1, limit: 200, isActive: true });
  }

  createUser(body: Row): Observable<User> {
    return this.http.post<User>(`${BASE}/users`, body);
  }

  updateUser(id: number, body: Row): Observable<User> {
    return this.http.put<User>(`${BASE}/users/${id}`, body);
  }

  deleteUser(id: number): Observable<unknown> {
    return this.http.delete(`${BASE}/users/${id}`);
  }

  // All comments on the project, its milestones and its deliverables (newest first).
  listComments(projectId: number): Observable<Comment[]> {
    return this.http.get<Comment[]>(`${BASE}/projects/${projectId}/comments`);
  }

  createComment(projectId: number, body: Row): Observable<Comment> {
    return this.http.post<Comment>(`${BASE}/projects/${projectId}/comments`, body);
  }

  updateComment(projectId: number, id: number, message: string): Observable<Comment> {
    return this.http.put<Comment>(`${BASE}/projects/${projectId}/comments/${id}`, { message });
  }

  deleteComment(projectId: number, id: number): Observable<unknown> {
    return this.http.delete(`${BASE}/projects/${projectId}/comments/${id}`);
  }

  hierarchy(): Observable<Hierarchy> {
    return this.http.get<Hierarchy>(`${BASE}/hierarchy`);
  }

  listLevel(level: Level, limit = 200): Observable<Page<Row>> {
    return this.http.get<Page<Row>>(`${BASE}/${level}`, { params: new HttpParams().set('limit', limit) });
  }

  getLevel(level: Level, id: number): Observable<Row> {
    return this.http.get<Row>(`${BASE}/${level}/${id}`);
  }

  createLevel(level: Level, body: Row): Observable<Row> {
    return this.http.post<Row>(`${BASE}/${level}`, body);
  }

  updateLevel(level: Level, id: number, body: Row): Observable<Row> {
    return this.http.put<Row>(`${BASE}/${level}/${id}`, body);
  }

  deleteLevel(level: Level, id: number): Observable<unknown> {
    return this.http.delete(`${BASE}/${level}/${id}`);
  }

  setInitiativeKeyResults(initiativeId: number, keyResultIds: number[]): Observable<Row> {
    return this.http.put<Row>(`${BASE}/initiatives/${initiativeId}/key-results`, { keyResultIds });
  }

  projectInitiatives(projectId: number): Observable<InitiativeRef[]> {
    return this.http.get<InitiativeRef[]>(`${BASE}/projects/${projectId}/initiatives`);
  }

  setProjectInitiatives(projectId: number, initiativeIds: number[]): Observable<InitiativeRef[]> {
    return this.http.put<InitiativeRef[]>(`${BASE}/projects/${projectId}/initiatives`, { initiativeIds });
  }

  // Turns an HTTP error into one readable line (Nest sends message as text or a list).
  message(err: unknown): string {
    if (err instanceof HttpErrorResponse) {
      if (err.status === 0) return 'Cannot reach the API. Is it running on port 3100?';
      const m = err.error?.message;
      if (Array.isArray(m)) return m.join('; ');
      if (typeof m === 'string') return m;
      return `${err.status} ${err.statusText}`;
    }
    return 'Something went wrong';
  }
}
