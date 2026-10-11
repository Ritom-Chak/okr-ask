import 'reflect-metadata';
import { DataSource } from 'typeorm';
import { ENTITIES } from './index';

// Checks that every entity and relation is defined correctly without a database.
describe('entity metadata', () => {
  let dataSource: DataSource;

  beforeAll(async () => {
    dataSource = new DataSource({
      type: 'mysql',
      database: 'metadata_check',
      entities: ENTITIES,
    });
    // buildMetadatas is protected; it validates relations without connecting.
    await (dataSource as any).buildMetadatas();
  });

  it('registers all entities', () => {
    const realTables = dataSource.entityMetadatas.filter((m) => !m.isJunction);
    expect(realTables).toHaveLength(ENTITIES.length);
  });

  it('links a goal to its objectives and key results to their objective', () => {
    const goal = dataSource.getMetadata('Goal');
    const keyResult = dataSource.getMetadata('KeyResult');
    expect(goal.findRelationWithPropertyPath('objectives')).toBeDefined();
    expect(keyResult.findRelationWithPropertyPath('objective')).toBeDefined();
  });

  it('uses a polymorphic link for comments and assignees', () => {
    const comment = dataSource.getMetadata('Comment');
    const assignee = dataSource.getMetadata('Assignee');
    expect(comment.findColumnWithPropertyName('entityName')).toBeDefined();
    expect(comment.findColumnWithPropertyName('entityId')).toBeDefined();
    expect(assignee.findColumnWithPropertyName('entityName')).toBeDefined();
    expect(assignee.findColumnWithPropertyName('entityId')).toBeDefined();
  });

  it('creates join tables for the many-to-many links', () => {
    const tables = dataSource.entityMetadatas.map((m) => m.tableName);
    expect(tables).toEqual(
      expect.arrayContaining([
        'initiative_strategies_strategy',
        'initiative_key_results_key_result',
        'project_initiatives_initiative',
      ]),
    );
  });
});
