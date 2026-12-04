# Backup and recovery

| Layer | Mechanism | Frequency |
| --- | --- | --- |
| PostgreSQL (k8s) | CloudNativePG continuous WAL archiving + daily base backup to S3-compatible storage (PITR, 30 days) | continuous |
| Logical + media | `services/api/ops/backup.sh`: `pg_dump -Fc`, `storage.tar.gz`, SHA-256 manifest, self-check, optional S3 upload, 14-day local retention | daily CronJob |
| ERPNext | `bench backup --with-files` on the ERPNext host, copied off-site (owner's ERPNext host responsibility) | daily |
| ERPNext (local docker, now) | `infra/erpnext/backup.sh`: both sites (DB + files + site config), copied to `data/secrets/backups/erpnext/<stamp>/` (git-ignored, owner-only), gzip/tar/table checks + SHA-256, keeps 14 runs | manual, not scheduled yet |

ERPNext restore check (done 2026-12-04, both sites): load `database.sql.gz` into a throwaway `mariadb:11.8` container on
tmpfs and compare row counts with the live site (795 tables; demo 218 customers / 318 sales orders matched live). The config
backup contains the site's DB password and encryption key: keep it only under `data/secrets/`. No off-site copy yet.

Verify a backup (checksums + full restore into a throwaway database + row counts):
```bash
docker run --rm --network host -v "$PWD/services/api/ops:/ops:ro" -v "$PWD/data/backups:/b:ro" postgres:17-alpine \
  sh /ops/verify.sh /b/<STAMP> postgresql://honeish:honeish-local-dev@127.0.0.1:5434/honeish
```
Restore: `ops/restore.sh <dir> <empty-target-db-url> [storage-dir]`, then `alembic upgrade head`, then switch traffic.
Run `verify.sh` against the latest backup at least monthly (disaster-recovery drill) and after every schema change.
Audit-log integrity after restore: `uv run python -m app.cli verify-audit`.
