# Release Checklist

Status values: `PASS`, `FAIL`, or `NOT RUN` only.

## Before preview deployment

- [ ] `pytest` passes.
- [ ] Secret scan finds no credential in tracked files, docs, logs, or client bundles.
- [ ] Preview uses distinct, minimum-privilege environment variables.
- [ ] `/health` returns only liveness information.
- [ ] No generic table, RPC, Storage, or authentication-compatibility proxy is exposed.

## Before production deployment

- [ ] Supabase Project A schema, Auth, RLS, and policy audit is PASS.
- [ ] Supabase Project B buckets/policies and cross-project file flow audit is PASS.
- [ ] Invalid, expired, missing, cross-user, and cross-role access tests pass.
- [ ] Pagination, request limits, and explicit response fields are tested.
- [ ] Android, landing page, and admin use only tested FastAPI endpoints.
- [ ] Laravel parity and rollback have been tested.
- [ ] Production deployment and monitoring owner are identified.
