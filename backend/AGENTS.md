# Backend

Follow [module ownership](../docs/architecture/backend.md) and [operational logging](../docs/development/logging.md). Routes authorize and validate before calling services. Use public domain interfaces across boundaries. Test migrations on fresh and existing databases with recovery coverage. Use disposable PostgreSQL for integration checks.
