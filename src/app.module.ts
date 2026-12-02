import { Module } from '@nestjs/common';
import { ConfigModule, ConfigService } from '@nestjs/config';
import { TypeOrmModule } from '@nestjs/typeorm';
import { ConfigParameters, ENTITIES } from '@app/common';
import { AppController } from './app.controller';
import { envValidationSchema } from './config/env.validation';
import { OkrModule } from './okr/okr.module';
import { ProjectsModule } from './projects/projects.module';
import { UsersModule } from './users/users.module';

@Module({
  imports: [
    ConfigModule.forRoot({
      isGlobal: true,
      envFilePath: '.env',
      validationSchema: envValidationSchema,
    }),
    TypeOrmModule.forRootAsync({
      inject: [ConfigService],
      useFactory: (config: ConfigService) => ({
        type: 'mysql',
        host: config.get(ConfigParameters.DB_HOST),
        port: config.get<number>(ConfigParameters.DB_PORT),
        username: config.get(ConfigParameters.DB_USERNAME),
        password: config.get(ConfigParameters.DB_PASSWORD),
        database: config.get(ConfigParameters.DB_NAME),
        entities: ENTITIES,
        synchronize: config.get<boolean>(ConfigParameters.DB_SYNCHRONIZE),
        logging: config.get<boolean>(ConfigParameters.DB_LOGGING),
        charset: 'utf8mb4',
        timezone: 'Z',
      }),
    }),
    ProjectsModule,
    UsersModule,
    OkrModule,
  ],
  controllers: [AppController],
})
export class AppModule {}
