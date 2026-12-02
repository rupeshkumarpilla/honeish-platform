# Backup and recovery

| Layer | Mechanism | Frequency |
| --- | --- | --- |
| PostgreSQL (k8s) | CloudNativePG continuous WAL archiving + daily base backup to S3-compatible storage (PITR, 30 days) | continuous |
| Logical + media | `services/api/ops/backup.sh`: `pg_dump -Fc`, `storage.tar.gz`, SHA-256 manifest, self-check, optional S3 upload, 14-day local retention | daily CronJob |
| ERPNext | `bench backup --with-files` on the ERPNext host, copied off-site (owner's ERPNext host responsibility) | daily |

Verify a backup (checksums + full restore into a throwaway database + row counts):
```bash
docker run --rm --network host -v "$PWD/services/api/ops:/ops:ro" -v "$PWD/data/backups:/b:ro" postgres:17-alpine \
  sh /ops/verify.sh /b/<STAMP> postgresql://honeish:honeish-local-dev@127.0.0.1:5434/honeish
```
Restore: `ops/restore.sh <dir> <empty-target-db-url> [storage-dir]`, then `alembic upgrade head`, then switch traffic.
Run `verify.sh` against the latest backup at least monthly (disaster-recovery drill) and after every schema change.
Audit-log integrity after restore: `uv run python -m app.cli verify-audit`.
