import 'reflect-metadata';
import 'dotenv/config';
import { DataSource } from 'typeorm';
import { ENTITIES } from '@app/common';

// Standalone data source for scripts (synthetic data generator, schema export).
// The Nest app builds its own connection in AppModule from the same settings.
export const AppDataSource = new DataSource({
  type: 'mysql',
  host: process.env.DB_HOST ?? 'localhost',
  port: Number(process.env.DB_PORT ?? 3307),
  username: process.env.DB_USERNAME,
  password: process.env.DB_PASSWORD,
  database: process.env.DB_NAME,
  entities: ENTITIES,
  synchronize: false,
  charset: 'utf8mb4',
  timezone: 'Z',
});
