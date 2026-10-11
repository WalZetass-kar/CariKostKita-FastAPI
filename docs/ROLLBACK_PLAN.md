# Rollback Plan

## Preconditions

- Keep Laravel deployed and its base URL configurable until every migrated client passes acceptance tests.
- Release one endpoint group and one client cohort at a time.
- Record the prior client base URL and Vercel deployment URL before each cutover.

## Trigger rollback

Rollback if authentication/authorization fails, private data is exposed, write operations corrupt data, or error rate materially increases after migration.

## Procedure

1. Stop routing new client traffic to FastAPI by restoring the previously verified Laravel base URL/configuration.
2. Promote the last known-good Vercel deployment only if the incident is isolated to the new deployment; otherwise keep FastAPI out of the path.
3. Preserve request identifiers and sanitized logs. Do not copy tokens, signed URLs, or environment values into incident notes.
4. Disable only the affected new endpoint or client release; do not disable RLS as a workaround.
5. Reproduce against non-production data, patch, run regression/security tests, and repeat a staged rollout.

## Current limitation

This plan is `NOT RUN`: no Vercel account, production Supabase access, or production client deployment access was available during the audit.
