# Deployment

Public deployment needs explicit owner approval. Everything below is prepared and tested locally.

## Images
`docker build -t honeish/api:<v> services/api` and `docker build --build-arg NEXT_PUBLIC_SITE_URL=https://<domain> -t honeish/web:<v> apps/web` (both run as non-root UID 10001; verified locally).

## Kubernetes (provider-independent)
Requires: ingress-nginx, cert-manager, CloudNativePG operator, an RWX storage class (or set `HONEISH_STORAGE_BACKEND=s3`).
1. Create Secrets `honeish-secrets` (see `infra/k8s/base/secret.example.yaml`) and `honeish-backup-s3` from your secret manager.
2. Set the host in the ingress and the S3 backup target in `postgres.yaml`.
3. `kubectl apply -k infra/k8s/overlays/staging` → verify → `kubectl apply -k infra/k8s/overlays/production`.
The `honeish-migrate` Job runs `alembic upgrade head` before rollout. Migrations follow expand → deploy → contract so old pods keep working.

## Configuration
Production refuses to start unless `HONEISH_SECRET_KEY`/`HONEISH_CONNECTOR_KEY` are random (≥32 chars), cookies are secure, CORS is https-only and the database URL is not the local default. Set `HONEISH_TRUSTED_PROXY_COUNT` to the number of proxies in front of the API (ingress + Next.js = 2) so rate limits key on visitors. Set `HONEISH_INDEXABLE=true` on the production web only.

## Rollback
`kubectl rollout undo deploy/honeish-web deploy/honeish-api`. Database: migrations are additive; to reverse one, `alembic downgrade -1` only after restoring a verified backup into staging and testing it.

## CI
`.github/workflows/ci.yml` (lint, tests, migration drift, pip-audit, npm audit, bundle budget, gitleaks, Trivy) — committed only with approval.

## Single-VM alternative
`infra/compose/stack.yaml` with `stack.env` (from `stack.env.example`) behind a TLS reverse proxy.
