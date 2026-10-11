import { AppDataSource } from './data-source';

// Prints the SQL that would create the schema, without changing the database.
// Run: npm run db:schema
async function main() {
  await AppDataSource.initialize();
  const sql = await AppDataSource.driver.createSchemaBuilder().log();
  console.log(sql.upQueries.map((q) => `${q.query};`).join('\n\n'));
  await AppDataSource.destroy();
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
