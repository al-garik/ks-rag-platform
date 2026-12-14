from alembic import context

from backend.app.schema import VERSION_SCHEMA


if context.is_offline_mode():
    context.configure(
        dialect_name="postgresql", literal_binds=True, version_table_schema=VERSION_SCHEMA,
    )
else:
    connection = context.config.attributes.get("connection")
    if connection is None or not connection.in_transaction():
        raise RuntimeError("use the managed PostgreSQL upgrade command for online migrations")
    context.configure(connection=connection, version_table_schema=VERSION_SCHEMA)

with context.begin_transaction():
    context.run_migrations()
