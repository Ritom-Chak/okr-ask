import { Routes } from '@angular/router';
import { ProjectDetail } from './project-detail';
import { ProjectsList } from './projects-list';
import { UsersList } from './users-list';

export const routes: Routes = [
  { path: '', component: ProjectsList },
  { path: 'projects/:id', component: ProjectDetail },
  { path: 'users', component: UsersList },
  { path: '**', redirectTo: '' },
];
