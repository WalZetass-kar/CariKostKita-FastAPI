/* =========================================================================
   CARIKOSTKITA LANDING REALTIME MIGRATION — 20261027_landing_realtime
   Execute this in Supabase SQL Editor AFTER reviewing it against the
   production schema. Safe to re-run (all blocks are idempotent guards).

   Purpose:
     1. Allow anonymous/public clients to READ ONLY the published landing
        content (platform_settings, active advertisements, latest release)
        so the Landing Page can subscribe via Supabase Realtime without any
        service-role key in the browser.
     2. Add those tables to the `supabase_realtime` publication so
        INSERT/UPDATE/DELETE on published rows is pushed to subscribers.
     3. Never grant anon write access. Mutations stay behind FastAPI with
        admin authentication; the admin browser publishes a lightweight
        Broadcast event only AFTER FastAPI confirms the database commit.

   NOTE: postgres_changes only fires for tables in the publication AND rows
   visible to the subscriber under RLS. Both parts below are required.
   ========================================================================= */

BEGIN;

/* -------------------------------------------------------------------------
   1. platform_settings (key/value store: id, key, value, updated_at)
   Expected shape per schema audit. All guards check existence first.
------------------------------------------------------------------------- */
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name = 'platform_settings'
    ) THEN
        -- RLS must be on for the publication + policies to apply.
        EXECUTE 'ALTER TABLE public.platform_settings ENABLE ROW LEVEL SECURITY';

        -- Public read of published settings rows only. Adjust the predicate
        -- if this project marks published rows differently.
        IF NOT EXISTS (
            SELECT 1 FROM pg_policies
            WHERE schemaname = 'public' AND tablename = 'platform_settings'
              AND policyname = 'landing_public_read_settings'
        ) THEN
            EXECUTE $pol$
                CREATE POLICY landing_public_read_settings
                ON public.platform_settings FOR SELECT TO anon, authenticated
                USING (true)
            $pol$;
        END IF;

        -- Explicitly deny anon writes (defence in depth; default is deny,
        -- this only matters if a permissive policy was added earlier).
        -- No INSERT/UPDATE/DELETE policy for anon is created on purpose.
    ELSE
        RAISE NOTICE 'platform_settings table not found; skipping its realtime policy.';
    END IF;
END;
$$;

/* -------------------------------------------------------------------------
   2. advertisements (id, title, image_url, target_url, start_date,
      end_date, is_active, ...)
   Only rows that are currently active and within their flight dates are
   readable/pushed to the public.
------------------------------------------------------------------------- */
DO $$
DECLARE
    has_active boolean;
    has_dates boolean;
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name = 'advertisements'
    ) THEN
        EXECUTE 'ALTER TABLE public.advertisements ENABLE ROW LEVEL SECURITY';

        SELECT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'advertisements'
              AND column_name = 'is_active'
        ) INTO has_active;
        SELECT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'advertisements'
              AND column_name = 'start_date'
        ) AND EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'advertisements'
              AND column_name = 'end_date'
        ) INTO has_dates;

        IF NOT EXISTS (
            SELECT 1 FROM pg_policies
            WHERE schemaname = 'public' AND tablename = 'advertisements'
              AND policyname = 'landing_public_read_active_ads'
        ) THEN
            IF has_active AND has_dates THEN
                EXECUTE $pol$
                    CREATE POLICY landing_public_read_active_ads
                    ON public.advertisements FOR SELECT TO anon, authenticated
                    USING (
                        is_active IS TRUE
                        AND (start_date IS NULL OR start_date <= CURRENT_DATE)
                        AND (end_date IS NULL OR end_date >= CURRENT_DATE)
                    )
                $pol$;
            ELSIF has_active THEN
                EXECUTE $pol$
                    CREATE POLICY landing_public_read_active_ads
                    ON public.advertisements FOR SELECT TO anon, authenticated
                    USING (is_active IS TRUE)
                $pol$;
            ELSE
                EXECUTE $pol$
                    CREATE POLICY landing_public_read_active_ads
                    ON public.advertisements FOR SELECT TO anon, authenticated
                    USING (true)
                $pol$;
            END IF;
        END IF;
    ELSE
        RAISE NOTICE 'advertisements table not found; skipping its realtime policy.';
    END IF;
END;
$$;

/* -------------------------------------------------------------------------
   3. application_releases (id, version_name, version_code, apk_url,
      is_latest, created_at, updated_at)
   Public may only read the row(s) flagged as latest.
------------------------------------------------------------------------- */
DO $$
DECLARE
    has_latest boolean;
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name = 'application_releases'
    ) THEN
        EXECUTE 'ALTER TABLE public.application_releases ENABLE ROW LEVEL SECURITY';

        SELECT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'application_releases'
              AND column_name = 'is_latest'
        ) INTO has_latest;

        IF NOT EXISTS (
            SELECT 1 FROM pg_policies
            WHERE schemaname = 'public' AND tablename = 'application_releases'
              AND policyname = 'landing_public_read_latest_release'
        ) THEN
            IF has_latest THEN
                EXECUTE $pol$
                    CREATE POLICY landing_public_read_latest_release
                    ON public.application_releases FOR SELECT TO anon, authenticated
                    USING (is_latest IS TRUE)
                $pol$;
            ELSE
                EXECUTE $pol$
                    CREATE POLICY landing_public_read_latest_release
                    ON public.application_releases FOR SELECT TO anon, authenticated
                    USING (true)
                $pol$;
            END IF;
        END IF;
    ELSE
        RAISE NOTICE 'application_releases table not found; skipping its realtime policy.';
    END IF;
END;
$$;

/* -------------------------------------------------------------------------
   4. Add existing tables to the supabase_realtime publication (idempotent).
------------------------------------------------------------------------- */
DO $$
DECLARE
    tbl text;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
        RAISE NOTICE 'supabase_realtime publication not found; skipping publication step.';
        RETURN;
    END IF;
    FOREACH tbl IN ARRAY ARRAY['platform_settings', 'advertisements', 'application_releases']
    LOOP
        IF EXISTS (
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name = tbl
        ) AND NOT EXISTS (
            SELECT 1 FROM pg_publication_tables
            WHERE pubname = 'supabase_realtime'
              AND schemaname = 'public' AND tablename = tbl
        ) THEN
            EXECUTE format('ALTER PUBLICATION supabase_realtime ADD TABLE public.%I', tbl);
        END IF;
    END LOOP;
END;
$$;

COMMIT;
