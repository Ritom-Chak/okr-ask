import { Routes } from '@angular/router';
import { ProjectDetail } from './project-detail';
import { ProjectsList } from './projects-list';

export const routes: Routes = [
  { path: '', component: ProjectsList },
  { path: 'projects/:id', component: ProjectDetail },
  { path: '**', redirectTo: '' },
];
