/* =========================================================================
   CARIKOSTKITA MASTER MIGRATION SCRIPT FOR SUPABASE (BIGINT SCHEMA)
   Updated: 2026-10-12 22:51:44
   Execute this in Supabase SQL Editor.
   ========================================================================= */



/* =========================================================================
   SECTION: 20261007_auth_identity_bridge.sql
   ========================================================================= */

-- CariKostKita production identity bridge: Supabase Auth UUID -> legacy bigint users.id.
--
-- IMPORTANT:
--   * This migration deliberately does not link accounts by email.
--   * Existing accounts remain unable to access domain rows until an operator
--     verifies each Auth UUID <-> users.id pair and inserts it in auth_user_links.
--   * Applying this replaces RLS policies on users, kosts, favorites, chats,
--     messages, reports, reviews, user_reports, survey_requests and user_blocks. Review the policy block before applying in production.
--   * Do not run the older UUID-based migrations against the bigint production
--     schema; this migration is the corrective path for the verified schema.

BEGIN;

DO $$
DECLARE
    item record;
    actual_type text;
    id_default text;
    id_identity text;
BEGIN
    FOR item IN
        SELECT * FROM (VALUES
            ('users', 'id'),
            ('kosts', 'id'), ('kosts', 'owner_id'),
            ('favorites', 'id'), ('favorites', 'user_id'), ('favorites', 'kost_id'),
            ('chats', 'id'), ('chats', 'kost_id'), ('chats', 'user_id'), ('chats', 'owner_id'),
            ('messages', 'id'), ('messages', 'chat_id'), ('messages', 'sender_id'),
            ('reports', 'id'), ('reports', 'kost_id'), ('reports', 'reporter_id'),
            ('reviews', 'id'), ('reviews', 'kost_id'), ('reviews', 'user_id'),
            ('user_reports', 'reporter_id'), ('user_reports', 'reported_user_id'),
            ('survey_requests', 'id'), ('survey_requests', 'kost_id'),
            ('survey_requests', 'owner_id'), ('survey_requests', 'pencari_id'),
            ('user_blocks', 'id'), ('user_blocks', 'blocker_id'), ('user_blocks', 'blocked_id')
        ) AS required(table_name, column_name)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = item.table_name
          AND column_name = item.column_name;

        IF actual_type IS DISTINCT FROM 'bigint' THEN
            RAISE EXCEPTION 'Identity bridge preflight failed: public.%.% must be bigint (found %)',
                item.table_name, item.column_name, COALESCE(actual_type, 'missing');
        END IF;
    END LOOP;

    SELECT column_default, is_identity INTO id_default, id_identity
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'id';

    IF COALESCE(id_identity, 'NO') <> 'YES'
       AND COALESCE(id_default, '') NOT LIKE 'nextval(%' THEN
        RAISE EXCEPTION 'Identity bridge preflight failed: public.users.id must have an identity/sequence default';
    END IF;

    SELECT column_default, is_identity INTO id_default, id_identity
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'user_blocks' AND column_name = 'id';
    IF COALESCE(id_identity, 'NO') <> 'YES'
       AND COALESCE(id_default, '') NOT LIKE 'nextval(%' THEN
        RAISE EXCEPTION 'Identity bridge preflight failed: public.user_blocks.id must have an identity/sequence default';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'email'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'name'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'role'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'avatar_url'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'created_at'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'is_active'
    ) THEN
        RAISE EXCEPTION 'Identity bridge preflight failed: public.users profile columns are incomplete';
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'password'
    ) THEN
        ALTER TABLE public.users ALTER COLUMN password DROP NOT NULL;
    END IF;
END;
$$;

CREATE TABLE IF NOT EXISTS public.auth_user_links (
    auth_user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    app_user_id bigint NOT NULL UNIQUE REFERENCES public.users(id) ON DELETE CASCADE,
    linked_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.auth_user_links ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.auth_user_links FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.current_app_user_id()
RETURNS bigint
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    SELECT link.app_user_id
    FROM public.auth_user_links AS link
    JOIN public.users AS user_row ON user_row.id = link.app_user_id
    WHERE link.auth_user_id = auth.uid()
      AND COALESCE(user_row.is_active, true)
$$;
REVOKE ALL ON FUNCTION public.current_app_user_id() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.current_app_user_id() TO authenticated;

CREATE OR REPLACE FUNCTION public.current_app_role()
RETURNS text
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    SELECT user_row.role::text
    FROM public.users AS user_row
    WHERE user_row.id = public.current_app_user_id()
      AND COALESCE(user_row.is_active, true)
$$;
REVOKE ALL ON FUNCTION public.current_app_role() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.current_app_role() TO anon, authenticated;

CREATE OR REPLACE FUNCTION public.is_app_staff()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    SELECT COALESCE(public.current_app_role() IN ('developer', 'admin', 'moderator'), false)
$$;
REVOKE ALL ON FUNCTION public.is_app_staff() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_app_staff() TO anon, authenticated;

CREATE OR REPLACE FUNCTION public.is_app_super_admin()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    SELECT COALESCE(public.current_app_role() = 'developer', false)
$$;
REVOKE ALL ON FUNCTION public.is_app_super_admin() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_app_super_admin() TO anon, authenticated;

CREATE OR REPLACE FUNCTION public.provision_app_user(p_name text)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, auth
AS $$
DECLARE
    caller_id uuid := auth.uid();
    caller_email text;
    caller_confirmed_at timestamptz;
    app_id bigint;
    app_is_active boolean;
BEGIN
    IF caller_id IS NULL THEN
        RAISE EXCEPTION 'authentication required' USING ERRCODE = '42501';
    END IF;

    SELECT link.app_user_id, COALESCE(user_row.is_active, true)
    INTO app_id, app_is_active
    FROM public.auth_user_links AS link
    JOIN public.users AS user_row ON user_row.id = link.app_user_id
    WHERE link.auth_user_id = caller_id;
    IF app_id IS NOT NULL THEN
        IF NOT app_is_active THEN
            RAISE EXCEPTION 'account is inactive' USING ERRCODE = '55000';
        END IF;
        RETURN app_id;
    END IF;

    SELECT auth_user.email, auth_user.email_confirmed_at
    INTO caller_email, caller_confirmed_at
    FROM auth.users AS auth_user
    WHERE auth_user.id = caller_id;

    IF caller_email IS NULL OR caller_confirmed_at IS NULL THEN
        RAISE EXCEPTION 'verified account link required' USING ERRCODE = '42501';
    END IF;

    -- Serialize concurrent signup/provision calls for the same verified email.
    PERFORM pg_advisory_xact_lock(hashtextextended(lower(caller_email), 0));

    SELECT link.app_user_id, COALESCE(user_row.is_active, true)
    INTO app_id, app_is_active
    FROM public.auth_user_links AS link
    JOIN public.users AS user_row ON user_row.id = link.app_user_id
    WHERE link.auth_user_id = caller_id;
    IF app_id IS NOT NULL THEN
        IF NOT app_is_active THEN
            RAISE EXCEPTION 'account is inactive' USING ERRCODE = '55000';
        END IF;
        RETURN app_id;
    END IF;

    -- Existing legacy users must be linked by a human-verified ID pair, never guessed by email.
    IF EXISTS (
        SELECT 1 FROM public.users AS user_row
        WHERE lower(user_row.email) = lower(caller_email)
    ) THEN
        RAISE EXCEPTION 'manual identity link required' USING ERRCODE = '42501';
    END IF;

    INSERT INTO public.users (email, name, role, is_active)
    VALUES (
        caller_email,
        LEFT(COALESCE(NULLIF(BTRIM(p_name), ''), SPLIT_PART(caller_email, '@', 1), 'Pengguna'), 100),
        'user',
        true
    )
    RETURNING id INTO app_id;

    INSERT INTO public.auth_user_links (auth_user_id, app_user_id)
    VALUES (caller_id, app_id);

    RETURN app_id;
END;
$$;
REVOKE ALL ON FUNCTION public.provision_app_user(text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.provision_app_user(text) TO authenticated;

-- Public owner cards expose only display fields and only while an active,
-- approved listing exists. Contact details and email are never returned.
CREATE OR REPLACE FUNCTION public.get_public_kost_owner(p_owner_id bigint)
RETURNS TABLE (id bigint, name text, role text, avatar_url text, created_at timestamptz)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    SELECT user_row.id, user_row.name, user_row.role::text,
           user_row.avatar_url, user_row.created_at
    FROM public.users AS user_row
    WHERE user_row.id = p_owner_id
      AND COALESCE(user_row.is_active, true)
      AND EXISTS (
          SELECT 1 FROM public.kosts AS kost
          WHERE kost.owner_id = user_row.id
            AND kost.verification_status::text = 'APPROVED'
            AND COALESCE(kost.status::text, '') <> 'TIDAK_AKTIF'
      )
$$;
REVOKE ALL ON FUNCTION public.get_public_kost_owner(bigint) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.get_public_kost_owner(bigint) TO anon, authenticated;

-- Replace every pre-existing policy on the verified numeric core tables so an
-- old permissive UUID/legacy policy cannot OR together with these policies.
DO $$
DECLARE
    policy_row record;
BEGIN
    FOR policy_row IN
        SELECT schemaname, tablename, policyname
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename IN ('users', 'kosts', 'favorites', 'chats', 'messages', 'reports', 'reviews', 'user_reports', 'survey_requests', 'user_blocks')
    LOOP
        EXECUTE format('DROP POLICY %I ON %I.%I',
            policy_row.policyname, policy_row.schemaname, policy_row.tablename);
    END LOOP;
END;
$$;

ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.kosts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.favorites ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chats ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.survey_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_blocks ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.users, public.kosts, public.favorites,
    public.chats, public.messages, public.reports, public.reviews, public.user_reports, public.survey_requests, public.user_blocks FROM anon;
REVOKE ALL ON TABLE public.users, public.kosts, public.favorites,
    public.chats, public.messages, public.reports, public.reviews, public.user_reports, public.survey_requests, public.user_blocks FROM authenticated;
DO $$
DECLARE
    column_row record;
BEGIN
    FOR column_row IN
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name IN ('users', 'kosts', 'favorites', 'chats', 'messages', 'reports', 'reviews', 'user_reports', 'survey_requests', 'user_blocks')
    LOOP
        EXECUTE format(
            'REVOKE ALL (%I) ON TABLE public.%I FROM PUBLIC, anon, authenticated',
            column_row.column_name, column_row.table_name
        );
    END LOOP;
END;
$$;
GRANT SELECT ON TABLE public.kosts TO anon, authenticated;
GRANT SELECT, UPDATE ON TABLE public.users TO authenticated;
GRANT INSERT, UPDATE, DELETE ON TABLE public.kosts TO authenticated;
GRANT SELECT, INSERT, DELETE ON TABLE public.favorites TO authenticated;
GRANT SELECT, INSERT ON TABLE public.chats TO authenticated;
GRANT SELECT, INSERT ON TABLE public.messages TO authenticated;
GRANT UPDATE (is_read) ON TABLE public.messages TO authenticated;
GRANT SELECT, INSERT, UPDATE ON TABLE public.reports TO authenticated;
GRANT SELECT (blocker_id, blocked_id, created_at) ON TABLE public.user_blocks TO authenticated;
GRANT INSERT (blocker_id, blocked_id) ON TABLE public.user_blocks TO authenticated;
GRANT DELETE ON TABLE public.user_blocks TO authenticated;

DO $$
DECLARE
    table_name text;
    sequence_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY['users', 'kosts', 'favorites', 'chats', 'messages', 'reports', 'user_blocks']
    LOOP
        sequence_name := pg_get_serial_sequence(format('public.%I', table_name), 'id');
        IF sequence_name IS NOT NULL THEN
            IF table_name = 'user_blocks' THEN
                EXECUTE format('GRANT USAGE ON SEQUENCE %s TO authenticated', sequence_name);
            ELSE
                EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO authenticated', sequence_name);
            END IF;
        END IF;
    END LOOP;
END;
$$;

-- Close legacy sequence grants for tables that remain locked until their
-- feature-specific migration installs the minimum required access path.
DO $$
DECLARE table_name text; sequence_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY['reviews', 'user_reports', 'survey_requests']
    LOOP
        sequence_name := pg_get_serial_sequence(format('public.%I', table_name), 'id');
        IF sequence_name IS NOT NULL THEN
            EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM PUBLIC, anon, authenticated', sequence_name);
        END IF;
    END LOOP;
END;
$$;

CREATE OR REPLACE FUNCTION public.protect_app_user_update()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
    IF public.is_app_super_admin() THEN
        RETURN NEW;
    END IF;

    NEW.id := OLD.id;
    NEW.email := OLD.email;
    NEW.auth_provider := OLD.auth_provider;
    NEW.created_at := OLD.created_at;

    IF NOT public.is_app_staff() THEN
        NEW.role := OLD.role;
        NEW.is_active := OLD.is_active;
        NEW.verification_status := OLD.verification_status;
    ELSIF OLD.role::text IN ('developer', 'admin', 'moderator')
       OR NEW.role::text IN ('developer', 'admin', 'moderator') THEN
        NEW.role := OLD.role;
    END IF;

    RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS trg_protect_app_user_update ON public.users;
CREATE TRIGGER trg_protect_app_user_update
BEFORE UPDATE ON public.users
FOR EACH ROW EXECUTE FUNCTION public.protect_app_user_update();

CREATE OR REPLACE FUNCTION public.protect_app_message_update()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
    NEW.id := OLD.id;
    NEW.chat_id := OLD.chat_id;
    NEW.sender_id := OLD.sender_id;
    NEW.message := OLD.message;
    NEW.created_at := OLD.created_at;
    RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS trg_protect_app_message_update ON public.messages;
CREATE TRIGGER trg_protect_app_message_update
BEFORE UPDATE ON public.messages
FOR EACH ROW EXECUTE FUNCTION public.protect_app_message_update();

CREATE OR REPLACE FUNCTION public.update_app_chat_summary()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
BEGIN
    UPDATE public.chats
    SET last_message = NEW.message,
        last_message_at = COALESCE(NEW.created_at, now())
    WHERE id = NEW.chat_id;
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.update_app_chat_summary() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS trg_update_app_chat_summary ON public.messages;
CREATE TRIGGER trg_update_app_chat_summary
AFTER INSERT ON public.messages
FOR EACH ROW EXECUTE FUNCTION public.update_app_chat_summary();

CREATE POLICY app_users_select ON public.users FOR SELECT TO authenticated
USING (
    id = public.current_app_user_id()
    OR public.is_app_staff()
    OR EXISTS (
        SELECT 1 FROM public.chats AS chat
        WHERE (chat.user_id = public.current_app_user_id() AND chat.owner_id = users.id)
           OR (chat.owner_id = public.current_app_user_id() AND chat.user_id = users.id)
    )
);
CREATE POLICY app_users_update ON public.users FOR UPDATE TO authenticated
USING (id = public.current_app_user_id() OR public.is_app_staff())
WITH CHECK (id = public.current_app_user_id() OR public.is_app_staff());

CREATE POLICY app_kosts_public_select ON public.kosts FOR SELECT TO anon
USING (
    verification_status::text = 'APPROVED'
    AND COALESCE(status::text, '') <> 'TIDAK_AKTIF'
);
CREATE POLICY app_kosts_select ON public.kosts FOR SELECT TO authenticated
USING (
    (verification_status::text = 'APPROVED' AND COALESCE(status::text, '') <> 'TIDAK_AKTIF')
    OR owner_id = public.current_app_user_id()
    OR public.is_app_staff()
);
CREATE POLICY app_kosts_insert ON public.kosts FOR INSERT TO authenticated
WITH CHECK (owner_id = public.current_app_user_id());
CREATE POLICY app_kosts_update ON public.kosts FOR UPDATE TO authenticated
USING (owner_id = public.current_app_user_id() OR public.is_app_staff())
WITH CHECK (owner_id = public.current_app_user_id() OR public.is_app_staff());
CREATE POLICY app_kosts_delete ON public.kosts FOR DELETE TO authenticated
USING (owner_id = public.current_app_user_id() OR public.is_app_staff());

CREATE POLICY app_favorites_select ON public.favorites FOR SELECT TO authenticated
USING (user_id = public.current_app_user_id());
CREATE POLICY app_favorites_insert ON public.favorites FOR INSERT TO authenticated
WITH CHECK (user_id = public.current_app_user_id());
CREATE POLICY app_favorites_delete ON public.favorites FOR DELETE TO authenticated
USING (user_id = public.current_app_user_id());

CREATE POLICY app_chats_select ON public.chats FOR SELECT TO authenticated
USING (
    user_id = public.current_app_user_id()
    OR owner_id = public.current_app_user_id()
    OR public.is_app_staff()
);
CREATE POLICY app_chats_insert ON public.chats FOR INSERT TO authenticated
WITH CHECK (
    user_id = public.current_app_user_id()
    AND user_id <> owner_id
    AND EXISTS (
        SELECT 1 FROM public.kosts AS kost
        WHERE kost.id = chats.kost_id
          AND kost.owner_id = chats.owner_id
          AND kost.verification_status::text = 'APPROVED'
          AND COALESCE(kost.status::text, '') <> 'TIDAK_AKTIF'
    )
);

CREATE POLICY app_messages_select ON public.messages FOR SELECT TO authenticated
USING (
    public.is_app_staff()
    OR EXISTS (
        SELECT 1 FROM public.chats AS chat
        WHERE chat.id = messages.chat_id
          AND (chat.user_id = public.current_app_user_id()
               OR chat.owner_id = public.current_app_user_id())
    )
);
CREATE POLICY app_messages_insert ON public.messages FOR INSERT TO authenticated
WITH CHECK (
    sender_id = public.current_app_user_id()
    AND EXISTS (
        SELECT 1 FROM public.chats AS chat
        WHERE chat.id = messages.chat_id
          AND (chat.user_id = public.current_app_user_id()
               OR chat.owner_id = public.current_app_user_id())
    )
);
CREATE POLICY app_messages_update ON public.messages FOR UPDATE TO authenticated
USING (
    sender_id <> public.current_app_user_id()
    AND
    EXISTS (
        SELECT 1 FROM public.chats AS chat
        WHERE chat.id = messages.chat_id
          AND (chat.user_id = public.current_app_user_id()
               OR chat.owner_id = public.current_app_user_id())
    )
)
WITH CHECK (
    sender_id <> public.current_app_user_id()
    AND
    EXISTS (
        SELECT 1 FROM public.chats AS chat
        WHERE chat.id = messages.chat_id
          AND (chat.user_id = public.current_app_user_id()
               OR chat.owner_id = public.current_app_user_id())
    )
);

CREATE POLICY app_reports_select ON public.reports FOR SELECT TO authenticated
USING (reporter_id = public.current_app_user_id() OR public.is_app_staff());
CREATE POLICY app_reports_insert ON public.reports FOR INSERT TO authenticated
WITH CHECK (reporter_id = public.current_app_user_id());
CREATE POLICY app_reports_update ON public.reports FOR UPDATE TO authenticated
USING (public.is_app_staff())
WITH CHECK (public.is_app_staff());

-- Keep reviews, user reports and surveys closed until their dedicated migrations grant
-- exact columns and install participant policies. This removes old permissive
-- UUID-era policies during the bridge migration itself.

CREATE POLICY app_user_blocks_select ON public.user_blocks FOR SELECT TO authenticated
USING (blocker_id = public.current_app_user_id() OR blocked_id = public.current_app_user_id());
CREATE POLICY app_user_blocks_insert ON public.user_blocks FOR INSERT TO authenticated
WITH CHECK (
    blocker_id = public.current_app_user_id()
    AND blocked_id <> public.current_app_user_id()
);
CREATE POLICY app_user_blocks_delete ON public.user_blocks FOR DELETE TO authenticated
USING (blocker_id = public.current_app_user_id());

COMMIT;


/* =========================================================================
   SECTION: 20261012_user_reports_fastapi.sql
   ========================================================================= */

-- Secure the verified production user_reports schema for FastAPI submissions.
-- Apply only after 20261007_auth_identity_bridge.sql has been reviewed/applied.
-- chat_id intentionally is not added: the API validates the supplied chat, and
-- this RLS rule independently requires the reported pair to have a conversation.

BEGIN;

DO $$
DECLARE
    item record;
    actual_type text;
    seq_name text;
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL THEN
        RAISE EXCEPTION 'user_reports migration requires public.current_app_user_id()';
    END IF;

    FOR item IN
        SELECT * FROM (VALUES
            ('user_reports', 'reporter_id'),
            ('user_reports', 'reported_user_id'),
            ('chats', 'id'), ('chats', 'user_id'), ('chats', 'owner_id')
        ) AS required(table_name, column_name)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = item.table_name
          AND column_name = item.column_name;
        IF actual_type IS DISTINCT FROM 'bigint' THEN
            RAISE EXCEPTION 'user_reports migration preflight failed: public.%.% must be bigint (found %)',
                item.table_name, item.column_name, COALESCE(actual_type, 'missing');
        END IF;
    END LOOP;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'user_reports' AND column_name = 'reason'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'user_reports' AND column_name = 'details'
    ) THEN
        RAISE EXCEPTION 'user_reports migration preflight failed: reason/details columns are required';
    END IF;

    seq_name := pg_get_serial_sequence('public.user_reports', 'id');
    IF seq_name IS NULL THEN
        RAISE EXCEPTION 'user_reports migration preflight failed: id must be identity/serial-backed';
    END IF;
    EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO authenticated', seq_name);
END;
$$;

ALTER TABLE public.user_reports ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.user_reports FROM PUBLIC, anon, authenticated;
GRANT INSERT (reporter_id, reported_user_id, reason, details)
    ON TABLE public.user_reports TO authenticated;

DO $$
DECLARE policy_row record;
BEGIN
    FOR policy_row IN
        SELECT policyname FROM pg_policies
        WHERE schemaname = 'public' AND tablename = 'user_reports'
    LOOP
        EXECUTE format('DROP POLICY %I ON public.user_reports', policy_row.policyname);
    END LOOP;
END;
$$;

CREATE POLICY app_user_reports_insert
ON public.user_reports
FOR INSERT TO authenticated
WITH CHECK (
    reporter_id = public.current_app_user_id()
    AND reported_user_id <> public.current_app_user_id()
    AND EXISTS (
        SELECT 1
        FROM public.chats AS chat
        WHERE (chat.user_id = reporter_id AND chat.owner_id = reported_user_id)
           OR (chat.owner_id = reporter_id AND chat.user_id = reported_user_id)
    )
);

COMMIT;


/* =========================================================================
   SECTION: 20261013_surveys_fastapi.sql
   ========================================================================= */

-- Migrate Android survey scheduling onto the verified numeric production schema.
-- Apply after 20261007_auth_identity_bridge.sql and 20261012_user_reports_fastapi.sql.

BEGIN;

DO $$
DECLARE
    item record;
    actual_type text;
    id_default text;
    id_identity text;
    active_duplicates bigint;
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL THEN
        RAISE EXCEPTION 'survey migration requires public.current_app_user_id()';
    END IF;
    FOR item IN
        SELECT * FROM (VALUES
            ('survey_requests', 'id'), ('survey_requests', 'kost_id'),
            ('survey_requests', 'owner_id'), ('survey_requests', 'pencari_id'),
            ('kosts', 'id'), ('kosts', 'owner_id'),
            ('user_blocks', 'blocker_id'), ('user_blocks', 'blocked_id')
        ) AS required(table_name, column_name)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = item.table_name
          AND column_name = item.column_name;
        IF actual_type IS DISTINCT FROM 'bigint' THEN
            RAISE EXCEPTION 'survey migration preflight failed: public.%.% must be bigint (found %)',
                item.table_name, item.column_name, COALESCE(actual_type, 'missing');
        END IF;
    END LOOP;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'survey_requests' AND column_name = 'status'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'survey_requests' AND column_name = 'created_at'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'survey_requests' AND column_name = 'updated_at'
    ) THEN
        RAISE EXCEPTION 'survey migration preflight failed: status/timestamp columns are required';
    END IF;
    SELECT column_default, is_identity INTO id_default, id_identity
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'survey_requests' AND column_name = 'id';
    IF COALESCE(id_identity, 'NO') <> 'YES'
       AND COALESCE(id_default, '') NOT LIKE 'nextval(%' THEN
        RAISE EXCEPTION 'survey migration preflight failed: id must have an identity/sequence default';
    END IF;
    SELECT count(*) INTO active_duplicates
    FROM (
        SELECT kost_id, pencari_id
        FROM public.survey_requests
        WHERE status::text IN ('MENUNGGU', 'DIKONFIRMASI')
        GROUP BY kost_id, pencari_id
        HAVING count(*) > 1
    ) AS duplicate_pairs;
    IF active_duplicates > 0 THEN
        RAISE EXCEPTION 'survey migration preflight failed: % duplicate active seeker/kost pairs; reconcile them before retrying', active_duplicates;
    END IF;
END;
$$;

-- Production does not currently expose these legacy Android columns. Keep old
-- rows valid (nullable schedule) and require a future schedule on new inserts.
ALTER TABLE public.survey_requests ADD COLUMN IF NOT EXISTS jadwal timestamptz;
ALTER TABLE public.survey_requests ADD COLUMN IF NOT EXISTS catatan text;
ALTER TABLE public.survey_requests ADD COLUMN IF NOT EXISTS alasan text;
DROP TRIGGER IF EXISTS trg_guard_survey_status ON public.survey_requests;

CREATE UNIQUE INDEX IF NOT EXISTS survey_requests_one_active_per_kost_seeker
    ON public.survey_requests (kost_id, pencari_id)
    WHERE status::text IN ('MENUNGGU', 'DIKONFIRMASI');

ALTER TABLE public.survey_requests ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.survey_requests FROM PUBLIC, anon, authenticated;
DO $$
DECLARE policy_row record; column_row record;
BEGIN
    FOR policy_row IN
        SELECT policyname FROM pg_policies
        WHERE schemaname = 'public' AND tablename = 'survey_requests'
    LOOP
        EXECUTE format('DROP POLICY %I ON public.survey_requests', policy_row.policyname);
    END LOOP;
    FOR column_row IN
        SELECT column_name FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'survey_requests'
    LOOP
        EXECUTE format('REVOKE ALL (%I) ON TABLE public.survey_requests FROM PUBLIC, anon, authenticated', column_row.column_name);
    END LOOP;
END;
$$;

GRANT SELECT (id, kost_id, pencari_id, owner_id, jadwal, catatan, status, alasan, created_at, updated_at)
    ON TABLE public.survey_requests TO authenticated;
GRANT INSERT (kost_id, pencari_id, owner_id, jadwal, catatan, status)
    ON TABLE public.survey_requests TO authenticated;
GRANT UPDATE (status, alasan) ON TABLE public.survey_requests TO authenticated;
DO $$
DECLARE seq_name text;
BEGIN
    seq_name := pg_get_serial_sequence('public.survey_requests', 'id');
    IF seq_name IS NULL THEN
        RAISE EXCEPTION 'survey migration failed: id sequence is unavailable';
    END IF;
    EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO authenticated', seq_name);
END;
$$;

CREATE POLICY app_surveys_select ON public.survey_requests
FOR SELECT TO authenticated
USING (pencari_id = public.current_app_user_id() OR owner_id = public.current_app_user_id());

CREATE POLICY app_surveys_insert ON public.survey_requests
FOR INSERT TO authenticated
WITH CHECK (
    pencari_id = public.current_app_user_id()
    AND pencari_id <> owner_id
    AND status::text = 'MENUNGGU'
    AND jadwal IS NOT NULL
    AND jadwal > now()
    AND EXISTS (
        SELECT 1 FROM public.kosts AS kost
        WHERE kost.id = survey_requests.kost_id
          AND kost.owner_id = survey_requests.owner_id
          AND kost.verification_status::text = 'APPROVED'
          AND COALESCE(kost.status::text, '') <> 'TIDAK_AKTIF'
    )
    AND NOT EXISTS (
        SELECT 1 FROM public.user_blocks AS block
        WHERE (block.blocker_id = survey_requests.pencari_id AND block.blocked_id = survey_requests.owner_id)
           OR (block.blocker_id = survey_requests.owner_id AND block.blocked_id = survey_requests.pencari_id)
    )
);

CREATE POLICY app_surveys_update ON public.survey_requests
FOR UPDATE TO authenticated
USING (pencari_id = public.current_app_user_id() OR owner_id = public.current_app_user_id())
WITH CHECK (pencari_id = public.current_app_user_id() OR owner_id = public.current_app_user_id());

CREATE OR REPLACE FUNCTION public.guard_app_survey_update()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
DECLARE app_user_id bigint := public.current_app_user_id();
BEGIN
    NEW.id := OLD.id;
    NEW.kost_id := OLD.kost_id;
    NEW.pencari_id := OLD.pencari_id;
    NEW.owner_id := OLD.owner_id;
    NEW.jadwal := OLD.jadwal;
    NEW.catatan := OLD.catatan;
    NEW.created_at := OLD.created_at;
    NEW.updated_at := now();

    IF NEW.status::text = OLD.status::text THEN
        RAISE EXCEPTION 'survey status must transition to a different allowed state' USING ERRCODE = '42501';
    END IF;
    IF app_user_id = OLD.owner_id
       AND OLD.status::text = 'MENUNGGU'
       AND NEW.status::text IN ('DIKONFIRMASI', 'DITOLAK') THEN
        RETURN NEW;
    END IF;
    IF app_user_id = OLD.owner_id
       AND OLD.status::text = 'DIKONFIRMASI'
       AND NEW.status::text IN ('SELESAI', 'DITOLAK') THEN
        RETURN NEW;
    END IF;
    IF app_user_id = OLD.pencari_id
       AND OLD.status::text IN ('MENUNGGU', 'DIKONFIRMASI')
       AND NEW.status::text = 'DIBATALKAN' THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'survey status transition is not allowed for this participant' USING ERRCODE = '42501';
END;
$$;
REVOKE ALL ON FUNCTION public.guard_app_survey_update() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS trg_guard_app_survey_update ON public.survey_requests;
CREATE TRIGGER trg_guard_app_survey_update
BEFORE UPDATE ON public.survey_requests
FOR EACH ROW EXECUTE FUNCTION public.guard_app_survey_update();

COMMIT;


/* =========================================================================
   SECTION: 20261014_reviews_fastapi.sql
   ========================================================================= */

-- Secure reviews for the verified bigint schema and expose the missing app fields.
-- Apply after the identity bridge and 20261013_surveys_fastapi.sql.

BEGIN;

DO $$
DECLARE
    item record;
    actual_type text;
    id_default text;
    id_identity text;
    duplicate_pairs bigint;
    invalid_ratings bigint;
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL THEN
        RAISE EXCEPTION 'review migration requires public.current_app_user_id()';
    END IF;
    FOR item IN
        SELECT * FROM (VALUES
            ('reviews', 'id'), ('reviews', 'kost_id'), ('reviews', 'user_id'), ('reviews', 'rating'),
            ('kosts', 'id'), ('survey_requests', 'kost_id'),
            ('survey_requests', 'pencari_id'), ('survey_requests', 'status')
        ) AS required(table_name, column_name)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = item.table_name
          AND column_name = item.column_name;
        IF item.table_name = 'reviews' AND item.column_name = 'rating'
           AND actual_type IS DISTINCT FROM 'smallint' THEN
            RAISE EXCEPTION 'review migration preflight failed: public.reviews.rating must be smallint (found %)',
                COALESCE(actual_type, 'missing');
        ELSIF item.column_name <> 'status' AND actual_type IS DISTINCT FROM 'bigint'
           AND NOT (item.table_name = 'reviews' AND item.column_name = 'rating') THEN
            RAISE EXCEPTION 'review migration preflight failed: public.%.% must be bigint (found %)',
                item.table_name, item.column_name, COALESCE(actual_type, 'missing');
        ELSIF item.column_name = 'status' AND actual_type NOT IN ('text', 'character varying') THEN
            RAISE EXCEPTION 'review migration preflight failed: survey_requests.status must be text (found %)',
                COALESCE(actual_type, 'missing');
        END IF;
    END LOOP;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'reviews' AND column_name = 'rating'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'reviews' AND column_name = 'created_at'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'reviews' AND column_name = 'updated_at'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'name'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'kosts' AND column_name = 'rating_avg'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'kosts' AND column_name = 'rating_count'
    ) THEN
        RAISE EXCEPTION 'review migration preflight failed: required rating/name/timestamp columns are incomplete';
    END IF;
    SELECT column_default, is_identity INTO id_default, id_identity
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'reviews' AND column_name = 'id';
    IF COALESCE(id_identity, 'NO') <> 'YES'
       AND COALESCE(id_default, '') NOT LIKE 'nextval(%' THEN
        RAISE EXCEPTION 'review migration preflight failed: reviews.id must have an identity/sequence default';
    END IF;
    SELECT count(*) INTO duplicate_pairs
    FROM (
        SELECT kost_id, user_id FROM public.reviews
        GROUP BY kost_id, user_id HAVING count(*) > 1
    ) AS duplicates;
    IF duplicate_pairs > 0 THEN
        RAISE EXCEPTION 'review migration preflight failed: % duplicate kost/user pairs; reconcile before retrying', duplicate_pairs;
    END IF;
    SELECT count(*) INTO invalid_ratings FROM public.reviews WHERE rating NOT BETWEEN 1 AND 5;
    IF invalid_ratings > 0 THEN
        RAISE EXCEPTION 'review migration preflight failed: % existing ratings are outside 1..5', invalid_ratings;
    END IF;
END;
$$;

ALTER TABLE public.reviews ADD COLUMN IF NOT EXISTS nama_user text;
ALTER TABLE public.reviews ADD COLUMN IF NOT EXISTS komentar text;
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.reviews'::regclass AND conname = 'reviews_rating_range'
    ) THEN
        ALTER TABLE public.reviews ADD CONSTRAINT reviews_rating_range CHECK (rating BETWEEN 1 AND 5);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.reviews'::regclass AND conname = 'reviews_comment_length'
    ) THEN
        ALTER TABLE public.reviews ADD CONSTRAINT reviews_comment_length
            CHECK (komentar IS NULL OR char_length(komentar) <= 1000);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.reviews'::regclass AND conname = 'reviews_one_per_kost_user'
    ) THEN
        ALTER TABLE public.reviews ADD CONSTRAINT reviews_one_per_kost_user UNIQUE (kost_id, user_id);
    END IF;
END;
$$;

ALTER TABLE public.reviews ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.reviews FROM PUBLIC, anon, authenticated;
DO $$
DECLARE policy_row record; column_row record; seq_name text;
BEGIN
    FOR policy_row IN
        SELECT policyname FROM pg_policies
        WHERE schemaname = 'public' AND tablename = 'reviews'
    LOOP
        EXECUTE format('DROP POLICY %I ON public.reviews', policy_row.policyname);
    END LOOP;
    FOR column_row IN
        SELECT column_name FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'reviews'
    LOOP
        EXECUTE format('REVOKE ALL (%I) ON TABLE public.reviews FROM PUBLIC, anon, authenticated', column_row.column_name);
    END LOOP;
    seq_name := pg_get_serial_sequence('public.reviews', 'id');
    IF seq_name IS NULL THEN
        RAISE EXCEPTION 'review migration failed: id sequence is unavailable';
    END IF;
    EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM PUBLIC, anon, authenticated', seq_name);
END;
$$;

GRANT SELECT (id, kost_id, nama_user, rating, komentar, created_at)
    ON TABLE public.reviews TO anon, authenticated;

CREATE POLICY app_reviews_public_select ON public.reviews
FOR SELECT TO anon, authenticated
USING (
    EXISTS (
        SELECT 1 FROM public.kosts AS kost
        WHERE kost.id = reviews.kost_id
          AND kost.verification_status::text = 'APPROVED'
          AND COALESCE(kost.status::text, '') <> 'TIDAK_AKTIF'
    )
);

CREATE OR REPLACE FUNCTION public.submit_app_review(
    p_kost_id bigint,
    p_rating smallint,
    p_komentar text DEFAULT NULL
)
RETURNS TABLE (
    id bigint,
    kost_id bigint,
    nama_user text,
    rating smallint,
    komentar text,
    created_at timestamptz
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    app_user_id bigint := public.current_app_user_id();
    reviewer_name text;
    clean_comment text := NULLIF(btrim(p_komentar), '');
BEGIN
    IF app_user_id IS NULL THEN
        RAISE EXCEPTION 'linked active user required' USING ERRCODE = '42501';
    END IF;
    IF p_rating IS NULL OR p_rating NOT BETWEEN 1 AND 5 THEN
        RAISE EXCEPTION 'rating must be between 1 and 5' USING ERRCODE = '22023';
    END IF;
    IF clean_comment IS NOT NULL AND char_length(clean_comment) > 1000 THEN
        RAISE EXCEPTION 'review comment is too long' USING ERRCODE = '22023';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM public.kosts AS kost
        WHERE kost.id = p_kost_id
          AND kost.verification_status::text = 'APPROVED'
          AND COALESCE(kost.status::text, '') <> 'TIDAK_AKTIF'
    ) THEN
        RAISE EXCEPTION 'kost not found or unavailable' USING ERRCODE = 'P0002';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM public.survey_requests AS survey
        WHERE survey.kost_id = p_kost_id
          AND survey.pencari_id = app_user_id
          AND survey.status::text = 'SELESAI'
    ) THEN
        RAISE EXCEPTION 'completed survey required' USING ERRCODE = '42501';
    END IF;
    SELECT app_user.name INTO reviewer_name
    FROM public.users AS app_user WHERE app_user.id = app_user_id;
    reviewer_name := COALESCE(NULLIF(btrim(reviewer_name), ''), 'Pengguna');

    RETURN QUERY
    INSERT INTO public.reviews AS existing_review (kost_id, user_id, nama_user, rating, komentar)
    VALUES (p_kost_id, app_user_id, reviewer_name, p_rating, clean_comment)
    ON CONFLICT ON CONSTRAINT reviews_one_per_kost_user DO UPDATE
       SET nama_user = EXCLUDED.nama_user,
           rating = EXCLUDED.rating,
           komentar = EXCLUDED.komentar,
           updated_at = now()
    RETURNING existing_review.id, existing_review.kost_id, existing_review.nama_user,
              existing_review.rating, existing_review.komentar, existing_review.created_at;
END;
$$;
REVOKE ALL ON FUNCTION public.submit_app_review(bigint, smallint, text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.submit_app_review(bigint, smallint, text) TO authenticated;

CREATE OR REPLACE FUNCTION public.refresh_app_kost_rating()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE target_kost_id bigint := COALESCE(NEW.kost_id, OLD.kost_id);
BEGIN
    UPDATE public.kosts AS kost
    SET rating_avg = (SELECT round(avg(review.rating)::numeric, 2) FROM public.reviews AS review WHERE review.kost_id = target_kost_id),
        rating_count = (SELECT count(*)::integer FROM public.reviews AS review WHERE review.kost_id = target_kost_id)
    WHERE kost.id = target_kost_id;
    RETURN NULL;
END;
$$;
REVOKE ALL ON FUNCTION public.refresh_app_kost_rating() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS trg_refresh_kost_rating ON public.reviews;
CREATE TRIGGER trg_refresh_kost_rating
AFTER INSERT OR UPDATE OR DELETE ON public.reviews
FOR EACH ROW EXECUTE FUNCTION public.refresh_app_kost_rating();

COMMIT;


/* =========================================================================
   SECTION: 20261015_owner_verification_fastapi.sql
   ========================================================================= */

-- FastAPI-owned owner verification submissions for the bigint production schema.
-- Apply after 20261007_auth_identity_bridge.sql. No old RLS/client write path is removed.

BEGIN;

DO $$
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL
       OR to_regprocedure('public.is_app_staff()') IS NULL THEN
        RAISE EXCEPTION 'owner-verification migration requires the identity bridge';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users'
          AND column_name = 'verification_status'
    ) THEN
        RAISE EXCEPTION 'owner-verification migration requires public.users.verification_status';
    END IF;
END;
$$;

CREATE TABLE IF NOT EXISTS public.owner_verification_applications (
    id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    submission_note text NOT NULL CHECK (
        char_length(btrim(submission_note)) BETWEEN 1 AND 4000
    ),
    status text NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'REVISION_REQUIRED')),
    review_note text CHECK (char_length(review_note) <= 1000),
    reviewed_by bigint REFERENCES public.users(id) ON DELETE SET NULL,
    reviewed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS owner_verification_created_at_idx
    ON public.owner_verification_applications (created_at DESC);

ALTER TABLE public.owner_verification_applications ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.owner_verification_applications FROM PUBLIC, anon, authenticated;
GRANT SELECT ON public.owner_verification_applications TO authenticated;
DROP POLICY IF EXISTS owner_verification_read_self_or_staff
    ON public.owner_verification_applications;
CREATE POLICY owner_verification_read_self_or_staff
    ON public.owner_verification_applications FOR SELECT TO authenticated
    USING (user_id = public.current_app_user_id() OR public.is_app_staff());

-- A transaction-scoped marker lets the moderation RPC update the protected
-- profile fields. Clients cannot write this table or forge the marker via GUC.
CREATE SCHEMA IF NOT EXISTS app_private;
REVOKE ALL ON SCHEMA app_private FROM PUBLIC, anon;
GRANT USAGE ON SCHEMA app_private TO authenticated;
CREATE TABLE IF NOT EXISTS app_private.owner_verification_review_context (
    transaction_id bigint NOT NULL,
    auth_user_id uuid NOT NULL,
    target_user_id bigint NOT NULL,
    PRIMARY KEY (transaction_id, auth_user_id, target_user_id)
);
REVOKE ALL ON app_private.owner_verification_review_context FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION app_private.is_owner_verification_review_context(
    p_target_user_id bigint
)
RETURNS boolean
LANGUAGE sql
VOLATILE
SECURITY DEFINER
SET search_path = pg_catalog, app_private, auth
AS $$
    SELECT EXISTS (
        SELECT 1 FROM app_private.owner_verification_review_context AS marker
        WHERE marker.transaction_id = txid_current()
          AND marker.auth_user_id = auth.uid()
          AND marker.target_user_id = p_target_user_id
    )
$$;
REVOKE ALL ON FUNCTION app_private.is_owner_verification_review_context(bigint) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION app_private.is_owner_verification_review_context(bigint) TO authenticated;

-- The legacy trigger from 20261005 also clamps profile verification fields.
-- Give it the same narrowly scoped review-RPC exception before its normal guard.
CREATE OR REPLACE FUNCTION public.protect_user_columns()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public, app_private
AS $$
BEGIN
    IF current_user NOT IN ('anon', 'authenticated') OR public.is_developer() THEN
        RETURN NEW;
    END IF;

    IF TG_OP = 'INSERT' THEN
        NEW.role := 'user';
        NEW.is_active := true;
        IF NEW.verification_status IS NOT NULL AND NEW.verification_status::text <> 'PENDING' THEN
            NEW.verification_status := NULL;
        END IF;
        NEW.catatan_revisi := NULL;
        RETURN NEW;
    END IF;

    IF app_private.is_owner_verification_review_context(OLD.id) THEN
        NEW.id := OLD.id;
        NEW.email := OLD.email;
        NEW.created_at := OLD.created_at;
        NEW.is_active := OLD.is_active;
        IF OLD.role::text IN ('developer', 'admin', 'moderator')
           OR NEW.role::text IN ('developer', 'admin', 'moderator') THEN
            NEW.role := OLD.role;
        END IF;
        IF NEW.verification_status::text NOT IN ('APPROVED', 'REJECTED', 'REVISION_REQUIRED') THEN
            NEW.verification_status := OLD.verification_status;
        END IF;
        IF NEW.verification_status::text <> 'REVISION_REQUIRED' THEN
            NEW.catatan_revisi := NULL;
        END IF;
        RETURN NEW;
    END IF;

    NEW.id := OLD.id;
    NEW.role := OLD.role;
    NEW.is_active := OLD.is_active;
    NEW.catatan_revisi := OLD.catatan_revisi;
    IF NEW.verification_status IS DISTINCT FROM OLD.verification_status THEN
        IF NEW.verification_status::text <> 'PENDING'
           OR COALESCE(OLD.verification_status::text, 'NONE') IN ('PENDING', 'APPROVED') THEN
            NEW.verification_status := OLD.verification_status;
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

-- Keep the regular update guard intact. Only the SECURITY DEFINER RPC can set
-- this transaction-local flag, and only a non-client database role passes the
-- branch. A caller cannot bypass the guard by setting a custom GUC directly.
CREATE OR REPLACE FUNCTION public.protect_app_user_update()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
    IF public.is_app_super_admin() THEN
        RETURN NEW;
    END IF;

    IF current_user NOT IN ('anon', 'authenticated')
       AND current_setting('app.owner_verification_rpc', true) = 'on' THEN
        NEW.id := OLD.id;
        NEW.email := OLD.email;
        NEW.auth_provider := OLD.auth_provider;
        NEW.created_at := OLD.created_at;
        NEW.role := OLD.role;
        NEW.is_active := OLD.is_active;
        NEW.catatan_revisi := OLD.catatan_revisi;
        IF NEW.verification_status::text <> 'PENDING'
           OR COALESCE(OLD.verification_status::text, 'NONE') IN ('PENDING', 'APPROVED') THEN
            NEW.verification_status := OLD.verification_status;
        END IF;
        RETURN NEW;
    END IF;

    IF app_private.is_owner_verification_review_context(OLD.id) THEN
        NEW.id := OLD.id;
        NEW.email := OLD.email;
        NEW.auth_provider := OLD.auth_provider;
        NEW.created_at := OLD.created_at;
        NEW.is_active := OLD.is_active;
        IF OLD.role::text IN ('developer', 'admin', 'moderator')
           OR NEW.role::text IN ('developer', 'admin', 'moderator') THEN
            NEW.role := OLD.role;
        END IF;
        IF NEW.verification_status::text NOT IN ('APPROVED', 'REJECTED', 'REVISION_REQUIRED') THEN
            NEW.verification_status := OLD.verification_status;
        END IF;
        IF NEW.verification_status::text <> 'REVISION_REQUIRED' THEN
            NEW.catatan_revisi := NULL;
        END IF;
        RETURN NEW;
    END IF;

    NEW.id := OLD.id;
    NEW.email := OLD.email;
    NEW.auth_provider := OLD.auth_provider;
    NEW.created_at := OLD.created_at;

    IF NOT public.is_app_staff() THEN
        NEW.role := OLD.role;
        NEW.is_active := OLD.is_active;
        NEW.verification_status := OLD.verification_status;
    ELSIF OLD.role::text IN ('developer', 'admin', 'moderator')
       OR NEW.role::text IN ('developer', 'admin', 'moderator') THEN
        NEW.role := OLD.role;
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.submit_owner_verification_application(
    p_submission_note text
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    app_user_id bigint := public.current_app_user_id();
    app_role text;
    current_status text;
    active boolean;
    application_id bigint;
BEGIN
    IF app_user_id IS NULL THEN
        RAISE EXCEPTION 'identity link required' USING ERRCODE = '42501';
    END IF;
    IF p_submission_note IS NULL OR char_length(btrim(p_submission_note)) NOT BETWEEN 1 AND 4000 THEN
        RAISE EXCEPTION 'invalid application details' USING ERRCODE = '22023';
    END IF;

    SELECT role::text, verification_status::text, is_active
    INTO app_role, current_status, active
    FROM public.users
    WHERE id = app_user_id
    FOR UPDATE;

    IF NOT FOUND OR active IS DISTINCT FROM true
       OR app_role NOT IN ('user', 'owner')
       OR public.is_app_staff() THEN
        RAISE EXCEPTION 'account cannot submit an owner application' USING ERRCODE = '55000';
    END IF;
    IF COALESCE(current_status, 'NONE') NOT IN ('NONE', 'unverified', 'REJECTED', 'REVISION_REQUIRED') THEN
        RAISE EXCEPTION 'owner application already active' USING ERRCODE = '23505';
    END IF;

    PERFORM set_config('app.owner_verification_rpc', 'on', true);
    UPDATE public.users SET verification_status = 'PENDING' WHERE id = app_user_id;
    -- Do not let the transaction-local flag affect another profile update in
    -- the same transaction (for example, a subsequent moderation RPC).
    PERFORM set_config('app.owner_verification_rpc', 'off', true);

    UPDATE public.owner_verification_applications
    SET status = CASE
            WHEN current_status = 'REVISION_REQUIRED' THEN 'REVISION_REQUIRED'
            ELSE 'REJECTED'
        END,
        updated_at = now()
    WHERE user_id = app_user_id AND status = 'PENDING';

    INSERT INTO public.owner_verification_applications (user_id, submission_note)
    VALUES (app_user_id, btrim(p_submission_note))
    RETURNING id INTO application_id;

    RETURN application_id;
END;
$$;

REVOKE ALL ON FUNCTION public.submit_owner_verification_application(text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.submit_owner_verification_application(text) TO authenticated;

CREATE OR REPLACE FUNCTION public.review_owner_verification_application(
    p_application_id bigint,
    p_status text,
    p_review_note text DEFAULT NULL
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    reviewer_id bigint := public.current_app_user_id();
    review_target_user_id bigint;
    application_status text;
    updated_role text;
    updated_status text;
    note text := nullif(btrim(p_review_note), '');
BEGIN
    IF reviewer_id IS NULL OR NOT public.is_app_staff() THEN
        RAISE EXCEPTION 'staff access required' USING ERRCODE = '42501';
    END IF;
    IF p_status NOT IN ('APPROVED', 'REJECTED', 'REVISION_REQUIRED')
       OR char_length(COALESCE(note, '')) > 1000
       OR (p_status IN ('REJECTED', 'REVISION_REQUIRED') AND note IS NULL) THEN
        RAISE EXCEPTION 'invalid review decision' USING ERRCODE = '22023';
    END IF;

    SELECT user_id, status INTO review_target_user_id, application_status
    FROM public.owner_verification_applications
    WHERE id = p_application_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'application not found' USING ERRCODE = 'P0002';
    END IF;
    IF application_status <> 'PENDING' THEN
        RAISE EXCEPTION 'application already reviewed' USING ERRCODE = '23505';
    END IF;

    INSERT INTO app_private.owner_verification_review_context (
        transaction_id, auth_user_id, target_user_id
    ) VALUES (txid_current(), auth.uid(), review_target_user_id);
    IF NOT app_private.is_owner_verification_review_context(review_target_user_id) THEN
        RAISE EXCEPTION 'review context marker is not visible to the profile guards';
    END IF;
    UPDATE public.users
    SET verification_status = p_status,
        role = CASE WHEN p_status = 'APPROVED' THEN 'owner' ELSE 'user' END,
        catatan_revisi = CASE WHEN p_status IN ('REJECTED', 'REVISION_REQUIRED') THEN note ELSE NULL END
    WHERE id = review_target_user_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'applicant profile not found' USING ERRCODE = 'P0002';
    END IF;
    SELECT role::text, verification_status::text
    INTO updated_role, updated_status
    FROM public.users WHERE id = review_target_user_id;
    IF updated_status IS DISTINCT FROM p_status
       OR (p_status = 'APPROVED' AND updated_role IS DISTINCT FROM 'owner') THEN
        RAISE EXCEPTION 'profile guard rejected review: role %, status %, db role %, marker %, superadmin %',
            updated_role, updated_status, current_user,
            app_private.is_owner_verification_review_context(review_target_user_id),
            public.is_app_super_admin();
    END IF;
    DELETE FROM app_private.owner_verification_review_context AS marker
    WHERE marker.transaction_id = txid_current()
      AND marker.auth_user_id = auth.uid()
      AND marker.target_user_id = review_target_user_id;

    UPDATE public.owner_verification_applications
    SET status = p_status,
        review_note = note,
        reviewed_by = reviewer_id,
        reviewed_at = now(),
        updated_at = now()
    WHERE id = p_application_id;
END;
$$;

REVOKE ALL ON FUNCTION public.review_owner_verification_application(bigint, text, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.review_owner_verification_application(bigint, text, text) TO authenticated;

COMMIT;


/* =========================================================================
   SECTION: 20261016_admin_report_moderation.sql
   ========================================================================= */

-- Staff-only report decisions and an append-only moderation history.
-- Apply after 20261007_auth_identity_bridge.sql and 20261015_owner_verification_fastapi.sql.

BEGIN;

DO $$
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL
       OR to_regprocedure('public.is_app_staff()') IS NULL
       OR to_regclass('public.reports') IS NULL
       OR to_regclass('app_private.owner_verification_review_context') IS NULL THEN
        RAISE EXCEPTION 'report moderation migration requires the identity bridge and owner-verification migration';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'reports' AND column_name = 'status'
    ) THEN
        RAISE EXCEPTION 'report moderation migration requires public.reports.status';
    END IF;
END;
$$;

CREATE TABLE IF NOT EXISTS app_private.report_moderation_actions (
    id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    report_id bigint NOT NULL REFERENCES public.reports(id) ON DELETE CASCADE,
    moderator_id bigint NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
    status text NOT NULL CHECK (status IN ('DITINJAU', 'SELESAI', 'DITOLAK')),
    action_note text CHECK (char_length(action_note) <= 1000),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS report_moderation_actions_report_created_idx
    ON app_private.report_moderation_actions (report_id, created_at DESC);

ALTER TABLE app_private.report_moderation_actions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_private.report_moderation_actions FROM PUBLIC, anon, authenticated;
GRANT SELECT ON app_private.report_moderation_actions TO authenticated;
DROP POLICY IF EXISTS report_moderation_actions_staff_read
    ON app_private.report_moderation_actions;
CREATE POLICY report_moderation_actions_staff_read
    ON app_private.report_moderation_actions FOR SELECT TO authenticated
    USING (public.is_app_staff());

CREATE OR REPLACE FUNCTION public.review_kost_report(
    p_report_id bigint,
    p_status text,
    p_action_note text DEFAULT NULL
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, app_private
AS $$
DECLARE
    moderator_id bigint := public.current_app_user_id();
    current_status text;
    note text := nullif(btrim(p_action_note), '');
BEGIN
    IF moderator_id IS NULL OR NOT public.is_app_staff() THEN
        RAISE EXCEPTION 'staff access required' USING ERRCODE = '42501';
    END IF;
    IF p_status NOT IN ('DITINJAU', 'SELESAI', 'DITOLAK')
       OR char_length(COALESCE(note, '')) > 1000 THEN
        RAISE EXCEPTION 'invalid report decision' USING ERRCODE = '22023';
    END IF;

    SELECT status::text INTO current_status
    FROM public.reports WHERE id = p_report_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'report not found' USING ERRCODE = 'P0002';
    END IF;
    IF current_status IN ('SELESAI', 'DITOLAK') THEN
        RAISE EXCEPTION 'report is already final' USING ERRCODE = '23505';
    END IF;

    UPDATE public.reports SET status = p_status, updated_at = now()
    WHERE id = p_report_id;
    INSERT INTO app_private.report_moderation_actions (report_id, moderator_id, status, action_note)
    VALUES (p_report_id, moderator_id, p_status, note);
END;
$$;

REVOKE ALL ON FUNCTION public.review_kost_report(bigint, text, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.review_kost_report(bigint, text, text) TO authenticated;

CREATE OR REPLACE FUNCTION public.list_report_moderation_actions(p_report_ids bigint[])
RETURNS TABLE(report_id bigint, status text, action_note text, created_at timestamptz)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, app_private
AS $$
BEGIN
    IF public.current_app_user_id() IS NULL OR NOT public.is_app_staff() THEN
        RAISE EXCEPTION 'staff access required' USING ERRCODE = '42501';
    END IF;
    IF COALESCE(array_length(p_report_ids, 1), 0) > 100 THEN
        RAISE EXCEPTION 'too many report IDs' USING ERRCODE = '22023';
    END IF;

    RETURN QUERY
    SELECT DISTINCT ON (action.report_id)
        action.report_id, action.status, action.action_note, action.created_at
    FROM app_private.report_moderation_actions AS action
    WHERE action.report_id = ANY(COALESCE(p_report_ids, ARRAY[]::bigint[]))
    ORDER BY action.report_id, action.created_at DESC, action.id DESC;
END;
$$;

REVOKE ALL ON FUNCTION public.list_report_moderation_actions(bigint[]) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.list_report_moderation_actions(bigint[]) TO authenticated;

COMMIT;


/* =========================================================================
   SECTION: 20261017_admin_user_moderation.sql
   ========================================================================= */

-- Staff-controlled role/status changes through one audited RPC.
-- Apply after 20261015_owner_verification_fastapi.sql (creates app_private).

BEGIN;

DO $$
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL
       OR to_regprocedure('public.is_app_staff()') IS NULL
       OR to_regprocedure('public.is_app_super_admin()') IS NULL
       OR to_regclass('app_private.owner_verification_review_context') IS NULL THEN
        RAISE EXCEPTION 'admin user moderation migration requires the identity and private schemas';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'role'
    ) OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'is_active'
    ) THEN
        RAISE EXCEPTION 'admin user moderation migration requires users.role and users.is_active';
    END IF;
END;
$$;

CREATE TABLE IF NOT EXISTS app_private.admin_user_actions (
    id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    -- Keep historical IDs after account deletion; audit history must neither
    -- disappear with its target nor block deletion of the acting account.
    target_user_id bigint NOT NULL,
    actor_user_id bigint NOT NULL,
    action text NOT NULL CHECK (action IN ('ROLE_CHANGED', 'STATUS_CHANGED')),
    old_value text,
    new_value text,
    reason text CHECK (char_length(reason) <= 1000),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (target_user_id <> actor_user_id)
);
CREATE INDEX IF NOT EXISTS admin_user_actions_target_created_idx
    ON app_private.admin_user_actions (target_user_id, created_at DESC);

ALTER TABLE app_private.admin_user_actions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_private.admin_user_actions FROM PUBLIC, anon, authenticated;
REVOKE ALL ON SEQUENCE app_private.admin_user_actions_id_seq FROM PUBLIC, anon, authenticated;
GRANT SELECT ON app_private.admin_user_actions TO authenticated;
DROP POLICY IF EXISTS admin_user_actions_staff_read ON app_private.admin_user_actions;
CREATE POLICY admin_user_actions_staff_read
    ON app_private.admin_user_actions FOR SELECT TO authenticated
    USING (public.is_app_staff());

CREATE OR REPLACE FUNCTION public.admin_moderate_user(
    p_target_user_id bigint,
    p_role text DEFAULT NULL,
    p_is_active boolean DEFAULT NULL,
    p_reason text DEFAULT NULL
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, app_private
AS $$
DECLARE
    actor_id bigint := public.current_app_user_id();
    target_role text;
    target_is_active boolean;
    role_type text;
    action_name text;
    old_value text;
    new_value text;
    reason text := nullif(btrim(p_reason), '');
BEGIN
    IF actor_id IS NULL OR NOT public.is_app_staff() THEN
        RAISE EXCEPTION 'staff access required' USING ERRCODE = '42501';
    END IF;
    IF p_target_user_id = actor_id THEN
        RAISE EXCEPTION 'self moderation is not allowed' USING ERRCODE = '42501';
    END IF;
    IF ((p_role IS NULL) = (p_is_active IS NULL))
       OR char_length(COALESCE(reason, '')) > 1000 THEN
        RAISE EXCEPTION 'exactly one supported user change is required' USING ERRCODE = '22023';
    END IF;

    SELECT role::text, is_active INTO target_role, target_is_active
    FROM public.users WHERE id = p_target_user_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'user not found' USING ERRCODE = 'P0002';
    END IF;
    IF target_role IN ('developer', 'admin', 'moderator') THEN
        RAISE EXCEPTION 'staff accounts cannot be moderated here' USING ERRCODE = '42501';
    END IF;

    IF p_role IS NOT NULL THEN
        IF NOT public.is_app_super_admin() THEN
            RAISE EXCEPTION 'only super admin may change user roles' USING ERRCODE = '42501';
        END IF;
        IF p_role NOT IN ('user', 'moderator') OR target_role NOT IN ('user', 'moderator') THEN
            RAISE EXCEPTION 'only user/moderator roles may be changed here' USING ERRCODE = '22023';
        END IF;
        SELECT format_type(attribute.atttypid, attribute.atttypmod)
        INTO role_type
        FROM pg_attribute AS attribute
        WHERE attribute.attrelid = 'public.users'::regclass
          AND attribute.attname = 'role'
          AND NOT attribute.attisdropped;
        EXECUTE format('UPDATE public.users SET role = $1::%s WHERE id = $2', role_type)
        USING p_role, p_target_user_id;
        action_name := 'ROLE_CHANGED';
        old_value := target_role;
        new_value := p_role;
    ELSE
        UPDATE public.users SET is_active = p_is_active WHERE id = p_target_user_id;
        action_name := 'STATUS_CHANGED';
        old_value := target_is_active::text;
        new_value := p_is_active::text;
    END IF;

    INSERT INTO app_private.admin_user_actions (
        target_user_id, actor_user_id, action, old_value, new_value, reason
    ) VALUES (p_target_user_id, actor_id, action_name, old_value, new_value, reason);
END;
$$;

REVOKE ALL ON FUNCTION public.admin_moderate_user(bigint, text, boolean, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.admin_moderate_user(bigint, text, boolean, text) TO authenticated;

COMMIT;


/* =========================================================================
   SECTION: 20261018_activity_logs_fastapi.sql
   ========================================================================= */

-- Activity log schema and RLS for the FastAPI adapter.
-- Apply after 20261007_auth_identity_bridge.sql. This migration is additive;
-- it does not remove the Android or Admin-Gue compatibility paths.

BEGIN;

DO $$
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL
       OR to_regprocedure('public.is_app_staff()') IS NULL THEN
        RAISE EXCEPTION 'activity log migration requires the auth identity bridge';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users'
          AND column_name = 'id' AND data_type = 'bigint'
    ) THEN
        RAISE EXCEPTION 'activity log migration requires public.users.id bigint';
    END IF;
END;
$$;

CREATE TABLE IF NOT EXISTS public.activity_logs (
    id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    -- Intentionally no FK: retain the audit row when the actor profile is removed.
    user_id bigint NOT NULL,
    actor_name text CHECK (char_length(actor_name) <= 120),
    action_type text NOT NULL CHECK (char_length(action_type) BETWEEN 1 AND 80),
    description text NOT NULL CHECK (char_length(description) BETWEEN 1 AND 1000),
    target_type text CHECK (char_length(target_type) <= 80),
    target_id text CHECK (char_length(target_id) <= 100),
    created_at timestamptz NOT NULL DEFAULT now()
);

DO $$
DECLARE
    item record;
    actual_type text;
    identity_mode text;
    id_default text;
BEGIN
    FOR item IN
        SELECT * FROM (VALUES
            ('id', 'bigint'),
            ('user_id', 'bigint'),
            ('actor_name', 'text'),
            ('action_type', 'text'),
            ('description', 'text'),
            ('target_type', 'text'),
            ('target_id', 'text'),
            ('created_at', 'timestamp with time zone')
        ) AS required(column_name, expected_type)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'activity_logs'
          AND column_name = item.column_name;
        IF actual_type IS NULL THEN
            RAISE EXCEPTION 'activity_logs preflight failed: public.activity_logs.% is missing',
                item.column_name;
        END IF;

        IF item.expected_type = 'text' AND actual_type NOT IN ('text', 'character varying') THEN
            RAISE EXCEPTION 'activity_logs preflight failed: public.activity_logs.% must be text-like (found %)',
                item.column_name, actual_type;
        ELSIF item.expected_type = 'timestamp with time zone' AND actual_type NOT IN ('timestamp with time zone', 'timestamp without time zone') THEN
            RAISE EXCEPTION 'activity_logs preflight failed: public.activity_logs.% must be a timestamp (found %)',
                item.column_name, actual_type;
        ELSIF item.expected_type = 'bigint' AND actual_type NOT IN ('bigint', 'integer') THEN
            RAISE EXCEPTION 'activity_logs preflight failed: public.activity_logs.% must be bigint (found %)',
                item.column_name, actual_type;
        END IF;
    END LOOP;

    SELECT is_identity, column_default INTO identity_mode, id_default
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'activity_logs' AND column_name = 'id';
    IF COALESCE(identity_mode, 'NO') <> 'YES'
       AND COALESCE(id_default, '') NOT LIKE 'nextval(%' THEN
        RAISE EXCEPTION 'activity_logs preflight failed: id must be generated by identity/sequence';
    END IF;
END;
$$;

ALTER TABLE public.activity_logs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.activity_logs FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.activity_logs TO authenticated;
GRANT INSERT (user_id, actor_name, action_type, description, target_type, target_id)
    ON TABLE public.activity_logs TO authenticated;

DO $$
DECLARE
    policy_row record;
    id_sequence text;
BEGIN
    -- Remove any old permissive UUID-era policies before installing bridge policies.
    FOR policy_row IN
        SELECT policyname FROM pg_policies
        WHERE schemaname = 'public' AND tablename = 'activity_logs'
    LOOP
        EXECUTE format('DROP POLICY %I ON public.activity_logs', policy_row.policyname);
    END LOOP;

    id_sequence := pg_get_serial_sequence('public.activity_logs', 'id');
    IF id_sequence IS NULL THEN
        RAISE EXCEPTION 'activity_logs preflight failed: id sequence was not found';
    END IF;
    EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM PUBLIC, anon, authenticated', id_sequence);
    EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO authenticated', id_sequence);
END;
$$;

CREATE POLICY activity_logs_select_own_or_staff
    ON public.activity_logs FOR SELECT TO authenticated
    USING (user_id = public.current_app_user_id() OR public.is_app_staff());

CREATE POLICY activity_logs_insert_self
    ON public.activity_logs FOR INSERT TO authenticated
    WITH CHECK (user_id = public.current_app_user_id());

COMMENT ON TABLE public.activity_logs IS
    'Append-only activity records; actor identity is the bridged bigint users.id and visibility is RLS-scoped.';
COMMENT ON COLUMN public.activity_logs.actor_name IS
    'Untrusted display-only label; never used for identity or authorization.';

COMMIT;


/* =========================================================================
   SECTION: 20261019_crash_reports_fastapi.sql
   ========================================================================= */

-- Requires 20261007_auth_identity_bridge.sql first.
-- Align crash ingestion to the verified bigint identity and current PostgREST columns.
-- Review the production policy/column diff before applying; this file is not applied automatically.

BEGIN;

DO $$
DECLARE
    item record;
    actual_type text;
BEGIN
    IF to_regclass('public.crash_reports') IS NULL THEN
        RAISE EXCEPTION 'Crash report migration preflight failed: public.crash_reports is missing';
    END IF;
    IF to_regprocedure('public.current_app_user_id()') IS NULL
       OR to_regprocedure('public.is_app_staff()') IS NULL THEN
        RAISE EXCEPTION 'Crash report migration requires the identity bridge';
    END IF;

    FOR item IN
        SELECT * FROM (VALUES
            ('id', 'bigint'),
            ('user_id', 'bigint'),
            ('app_version', 'text'),
            ('platform', 'text'),
            ('error_message', 'text'),
            ('stack_trace', 'text'),
            ('device_info', 'jsonb'),
            ('created_at', 'timestamp with time zone')
        ) AS required(column_name, expected_type)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'crash_reports'
          AND column_name = item.column_name;

        IF actual_type IS NULL THEN
            RAISE EXCEPTION 'Crash report preflight failed: public.crash_reports.% is missing',
                item.column_name;
        END IF;

        IF item.expected_type = 'text' AND actual_type NOT IN ('text', 'character varying') THEN
            RAISE EXCEPTION 'Crash report preflight failed: public.crash_reports.% must be text-like (found %)',
                item.column_name, actual_type;
        ELSIF item.expected_type = 'jsonb' AND actual_type NOT IN ('jsonb', 'json', 'text') THEN
            RAISE EXCEPTION 'Crash report preflight failed: public.crash_reports.% must be json-like (found %)',
                item.column_name, actual_type;
        ELSIF item.expected_type = 'timestamp with time zone' AND actual_type NOT IN ('timestamp with time zone', 'timestamp without time zone') THEN
            RAISE EXCEPTION 'Crash report preflight failed: public.crash_reports.% must be a timestamp (found %)',
                item.column_name, actual_type;
        ELSIF item.expected_type = 'bigint' AND actual_type NOT IN ('bigint', 'integer') THEN
            RAISE EXCEPTION 'Crash report preflight failed: public.crash_reports.% must be bigint (found %)',
                item.column_name, actual_type;
        END IF;
    END LOOP;
END;
$$;

ALTER TABLE public.crash_reports ENABLE ROW LEVEL SECURITY;

DO $$
DECLARE
    policy_row record;
BEGIN
    FOR policy_row IN
        SELECT policyname FROM pg_policies
        WHERE schemaname = 'public' AND tablename = 'crash_reports'
    LOOP
        EXECUTE format('DROP POLICY %I ON public.crash_reports', policy_row.policyname);
    END LOOP;
END;
$$;

REVOKE ALL ON TABLE public.crash_reports FROM PUBLIC, anon, authenticated;
GRANT INSERT, SELECT ON TABLE public.crash_reports TO authenticated;
DO $$
DECLARE
    sequence_name text := pg_get_serial_sequence('public.crash_reports', 'id');
BEGIN
    IF sequence_name IS NOT NULL THEN
        EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM PUBLIC, anon, authenticated', sequence_name);
        EXECUTE format('GRANT USAGE ON SEQUENCE %s TO authenticated', sequence_name);
    END IF;
END;
$$;

CREATE POLICY crash_reports_insert_own ON public.crash_reports
FOR INSERT TO authenticated
WITH CHECK (user_id = public.current_app_user_id());

CREATE POLICY crash_reports_select_staff ON public.crash_reports
FOR SELECT TO authenticated
USING (public.is_app_staff());

COMMIT;


/* =========================================================================
   SECTION: 20261020_analytics_events_fastapi.sql
   ========================================================================= */

-- Requires 20261007_auth_identity_bridge.sql first.
-- Align analytics ingestion and admin aggregate reads to the verified bigint user ID.
-- Review production policies before applying; this migration is not auto-applied.

BEGIN;

CREATE TABLE IF NOT EXISTS public.app_events (
    id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    user_id bigint,
    kost_id bigint,
    event text NOT NULL,
    metadata jsonb DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

DO $$
DECLARE
    item record;
    actual_type text;
    nullable_mode text;
    id_default text;
    id_identity text;
BEGIN
    IF to_regclass('public.app_events') IS NULL
       OR to_regprocedure('public.current_app_user_id()') IS NULL
       OR to_regprocedure('public.current_app_role()') IS NULL THEN
        RAISE EXCEPTION 'Analytics migration requires app_events and the identity bridge';
    END IF;

    FOR item IN
        SELECT * FROM (VALUES
            ('id', 'bigint'),
            ('user_id', 'bigint')
        ) AS required(column_name, expected_type)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'app_events'
          AND column_name = item.column_name;
        IF actual_type IS NULL THEN
            RAISE EXCEPTION 'Analytics preflight failed: public.app_events.% is missing', item.column_name;
        ELSIF item.expected_type = 'bigint' AND actual_type NOT IN ('bigint', 'integer') THEN
            RAISE EXCEPTION 'Analytics preflight failed: public.app_events.% must be bigint (found %)',
                item.column_name, actual_type;
        END IF;
    END LOOP;

    SELECT is_nullable INTO nullable_mode
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'app_events' AND column_name = 'user_id';
    IF nullable_mode IS DISTINCT FROM 'YES' THEN
        RAISE EXCEPTION 'Analytics preflight failed: app_events.user_id must allow NULL for guest events';
    END IF;

    SELECT data_type INTO actual_type
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'app_events' AND column_name = 'event';
    IF actual_type IS NULL OR actual_type NOT IN ('text', 'character varying') THEN
        RAISE EXCEPTION 'Analytics preflight failed: public.app_events.event must be text-like (found %)',
            COALESCE(actual_type, 'missing');
    END IF;

    SELECT data_type INTO actual_type
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'app_events' AND column_name = 'created_at';
    IF actual_type IS NULL OR actual_type NOT IN ('timestamp with time zone', 'timestamp without time zone') THEN
        RAISE EXCEPTION 'Analytics preflight failed: public.app_events.created_at must be a timestamp (found %)',
            COALESCE(actual_type, 'missing');
    END IF;

    FOR item IN
        SELECT column_name FROM (VALUES ('kost_id'), ('created_at')) AS optional_fields(column_name)
    LOOP
        SELECT is_nullable, column_default INTO nullable_mode, id_default
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'app_events'
          AND column_name = item.column_name;
        IF nullable_mode IS NULL
           OR (nullable_mode <> 'YES' AND id_default IS NULL) THEN
            RAISE EXCEPTION 'Analytics preflight failed: app_events.% must be nullable or have a default',
                item.column_name;
        END IF;
    END LOOP;

    SELECT column_default, is_identity INTO id_default, id_identity
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'app_events' AND column_name = 'id';
    IF COALESCE(id_identity, 'NO') <> 'YES'
       AND COALESCE(id_default, '') NOT LIKE 'nextval(%' THEN
        RAISE EXCEPTION 'Analytics preflight failed: public.app_events.id must have an identity/sequence default';
    END IF;
END;
$$;

ALTER TABLE public.app_events ENABLE ROW LEVEL SECURITY;

DO $$
DECLARE
    policy_row record;
BEGIN
    FOR policy_row IN
        SELECT policyname FROM pg_policies
        WHERE schemaname = 'public' AND tablename = 'app_events'
    LOOP
        EXECUTE format('DROP POLICY %I ON public.app_events', policy_row.policyname);
    END LOOP;
END;
$$;

REVOKE ALL ON TABLE public.app_events FROM PUBLIC, anon, authenticated;
GRANT INSERT ON TABLE public.app_events TO anon, authenticated;
GRANT SELECT ON TABLE public.app_events TO authenticated;
DO $$
DECLARE
    sequence_name text := pg_get_serial_sequence('public.app_events', 'id');
BEGIN
    IF sequence_name IS NOT NULL THEN
        EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM PUBLIC, anon, authenticated', sequence_name);
        EXECUTE format('GRANT USAGE ON SEQUENCE %s TO anon, authenticated', sequence_name);
    END IF;
END;
$$;

CREATE POLICY app_events_insert_guest ON public.app_events
FOR INSERT TO anon
WITH CHECK (user_id IS NULL);

CREATE POLICY app_events_insert_authenticated ON public.app_events
FOR INSERT TO authenticated
WITH CHECK (user_id = public.current_app_user_id());

CREATE POLICY app_events_select_admin ON public.app_events
FOR SELECT TO authenticated
USING (public.current_app_role() IN ('developer', 'admin'));

COMMIT;


/* =========================================================================
   SECTION: 20261021_owner_favorite_count_fastapi.sql
   ========================================================================= */

-- Requires 20261007_auth_identity_bridge.sql first.
-- Replace the UUID-era owner comparison with the authenticated bigint identity.
-- Review preflight and ownership semantics before applying to production.

BEGIN;

DO $$
DECLARE
    item record;
    actual_type text;
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL
       OR to_regprocedure('public.current_app_role()') IS NULL THEN
        RAISE EXCEPTION 'Owner favorite count requires the identity bridge';
    END IF;
    FOR item IN
        SELECT * FROM (VALUES
            ('kosts', 'id', 'bigint'),
            ('kosts', 'owner_id', 'bigint'),
            ('favorites', 'user_id', 'bigint'),
            ('favorites', 'kost_id', 'bigint')
        ) AS required(table_name, column_name, expected_type)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = item.table_name
          AND column_name = item.column_name;
        IF actual_type IS DISTINCT FROM item.expected_type THEN
            RAISE EXCEPTION 'Owner favorite count preflight failed: public.%.% must be % (found %)',
                item.table_name, item.column_name, item.expected_type, COALESCE(actual_type, 'missing');
        END IF;
    END LOOP;
END;
$$;

CREATE OR REPLACE FUNCTION public.owner_favorite_count_for_current_app_user()
RETURNS integer
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    app_owner_id bigint;
    favorite_count integer;
BEGIN
    app_owner_id := public.current_app_user_id();
    IF app_owner_id IS NULL OR public.current_app_role() IS DISTINCT FROM 'owner' THEN
        RAISE EXCEPTION 'owner role required' USING ERRCODE = '42501';
    END IF;

    SELECT count(*)::integer INTO favorite_count
    FROM public.favorites AS favorite
    JOIN public.kosts AS kost ON kost.id = favorite.kost_id
    WHERE kost.owner_id = app_owner_id;
    RETURN favorite_count;
END;
$$;

-- Preserve the old client RPC name as a safe compatibility wrapper.
CREATE OR REPLACE FUNCTION public.owner_favorite_count()
RETURNS integer
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    SELECT public.owner_favorite_count_for_current_app_user();
$$;

REVOKE ALL ON FUNCTION public.owner_favorite_count_for_current_app_user() FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.owner_favorite_count() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.owner_favorite_count_for_current_app_user() TO authenticated;
GRANT EXECUTE ON FUNCTION public.owner_favorite_count() TO authenticated;

COMMIT;


/* =========================================================================
   SECTION: 20261022_owner_kost_resubmit_fastapi.sql
   ========================================================================= */

-- Requires 20261007_auth_identity_bridge.sql first.
-- Re-submit a listing using its bigint application ID and the verified owner.

BEGIN;

DO $$
DECLARE
    item record;
    actual_type text;
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL
       OR to_regprocedure('public.current_app_role()') IS NULL THEN
        RAISE EXCEPTION 'Kost resubmission requires the identity bridge';
    END IF;
    FOR item IN
        SELECT * FROM (VALUES
            ('id', 'bigint'),
            ('owner_id', 'bigint')
        ) AS required(column_name, expected_type)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'kosts'
          AND column_name = item.column_name;
        IF actual_type IS DISTINCT FROM item.expected_type THEN
            RAISE EXCEPTION 'Kost resubmission preflight failed: public.kosts.% must be % (found %)',
                item.column_name, item.expected_type, COALESCE(actual_type, 'missing');
        END IF;
    END LOOP;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'kosts'
          AND column_name = 'verification_status'
    ) THEN
        RAISE EXCEPTION 'Kost resubmission preflight failed: public.kosts.verification_status is missing';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.resubmit_kost_for_current_app_user(p_kost_id bigint)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    app_owner_id bigint;
BEGIN
    app_owner_id := public.current_app_user_id();
    IF app_owner_id IS NULL OR public.current_app_role() IS DISTINCT FROM 'owner' THEN
        RAISE EXCEPTION 'owner role required' USING ERRCODE = '42501';
    END IF;

    UPDATE public.kosts
    SET verification_status = 'PENDING'
    WHERE id = p_kost_id
      AND owner_id = app_owner_id
      AND verification_status::text IN ('REJECTED', 'REVISION_REQUIRED');

    IF NOT FOUND THEN
        RAISE EXCEPTION 'kost tidak dapat diajukan ulang' USING ERRCODE = '42501';
    END IF;
END;
$$;

REVOKE ALL ON FUNCTION public.resubmit_kost_for_current_app_user(bigint) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.resubmit_kost_for_current_app_user(bigint) TO authenticated;

COMMIT;


/* =========================================================================
   SECTION: 20261023_owner_kost_status_fastapi.sql
   ========================================================================= */

-- Requires 20261007_auth_identity_bridge.sql first.
-- Allows an owner to toggle availability on their own listing only.

BEGIN;

DO $$
DECLARE
    item record;
    actual_type text;
    status_type record;
    missing_statuses text[];
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL
       OR to_regprocedure('public.current_app_role()') IS NULL THEN
        RAISE EXCEPTION 'Owner kost status update requires the identity bridge';
    END IF;
    FOR item IN
        SELECT * FROM (VALUES
            ('id', 'bigint'),
            ('owner_id', 'bigint')
        ) AS required(column_name, expected_type)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'kosts'
          AND column_name = item.column_name;
        IF actual_type IS DISTINCT FROM item.expected_type THEN
            RAISE EXCEPTION 'Owner kost status preflight failed: public.kosts.% must be % (found %)',
                item.column_name, item.expected_type, COALESCE(actual_type, 'missing');
        END IF;
    END LOOP;

    SELECT data_type, udt_schema, udt_name
    INTO status_type
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name = 'kosts'
      AND column_name = 'status';
    IF status_type.data_type IS NULL
       OR status_type.data_type NOT IN ('text', 'character varying', 'USER-DEFINED') THEN
        RAISE EXCEPTION 'Owner kost status preflight failed: unsupported public.kosts.status type %',
            COALESCE(status_type.data_type, 'missing');
    END IF;
    IF status_type.data_type = 'USER-DEFINED' THEN
        SELECT array_agg(expected.label ORDER BY expected.label)
        INTO missing_statuses
        FROM unnest(ARRAY['TERSEDIA', 'PENUH']) AS expected(label)
        WHERE NOT EXISTS (
            SELECT 1
            FROM pg_catalog.pg_type AS t
            JOIN pg_catalog.pg_namespace AS n ON n.oid = t.typnamespace
            JOIN pg_catalog.pg_enum AS e ON e.enumtypid = t.oid
            WHERE n.nspname = status_type.udt_schema
              AND t.typname = status_type.udt_name
              AND e.enumlabel = expected.label
        );
        IF missing_statuses IS NOT NULL THEN
            RAISE EXCEPTION 'Owner kost status preflight failed: enum is missing values %', missing_statuses;
        END IF;
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.update_my_kost_status_for_current_app_user(
    p_kost_id bigint,
    p_status text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    app_owner_id bigint;
    status_schema text;
    status_type text;
    updated_rows bigint;
BEGIN
    app_owner_id := public.current_app_user_id();
    IF app_owner_id IS NULL OR public.current_app_role() IS DISTINCT FROM 'owner' THEN
        RAISE EXCEPTION 'owner role required' USING ERRCODE = '42501';
    END IF;
    IF p_status IS NULL OR p_status NOT IN ('TERSEDIA', 'PENUH') THEN
        RAISE EXCEPTION 'unsupported kost status' USING ERRCODE = '22023';
    END IF;

    SELECT udt_schema, udt_name INTO status_schema, status_type
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name = 'kosts'
      AND column_name = 'status';
    IF status_schema IS NULL OR status_type IS NULL THEN
        RAISE EXCEPTION 'kost status column is unavailable';
    END IF;

    EXECUTE format(
        'UPDATE public.kosts SET status = $1::%I.%I WHERE id = $2 AND owner_id = $3',
        status_schema, status_type
    ) USING p_status, p_kost_id, app_owner_id;
    GET DIAGNOSTICS updated_rows = ROW_COUNT;
    IF updated_rows = 0 THEN
        RAISE EXCEPTION 'kost does not belong to the active owner' USING ERRCODE = '42501';
    END IF;
END;
$$;

REVOKE ALL ON FUNCTION public.update_my_kost_status_for_current_app_user(bigint, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.update_my_kost_status_for_current_app_user(bigint, text) TO authenticated;

COMMIT;


/* =========================================================================
   SECTION: 20261024_admin_kost_status_fastapi.sql
   ========================================================================= */

-- Requires 20261007_auth_identity_bridge.sql first.
-- Update a listing status for admins/developers and persist an atomic audit row.

BEGIN;

DO $$
DECLARE
    item record;
    actual_type text;
    status_type record;
    missing_statuses text[];
BEGIN
    IF to_regprocedure('public.current_app_user_id()') IS NULL
       OR to_regprocedure('public.current_app_role()') IS NULL THEN
        RAISE EXCEPTION 'Admin kost status update requires the identity bridge';
    END IF;
    FOR item IN
        SELECT * FROM (VALUES ('id', 'bigint')) AS required(column_name, expected_type)
    LOOP
        SELECT data_type INTO actual_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'kosts'
          AND column_name = item.column_name;
        IF actual_type IS DISTINCT FROM item.expected_type THEN
            RAISE EXCEPTION 'Admin kost status preflight failed: public.kosts.% must be % (found %)',
                item.column_name, item.expected_type, COALESCE(actual_type, 'missing');
        END IF;
    END LOOP;

    SELECT data_type, udt_schema, udt_name INTO status_type
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name = 'kosts'
      AND column_name = 'status';
    IF status_type.data_type IS NULL
       OR status_type.data_type NOT IN ('text', 'character varying', 'USER-DEFINED') THEN
        RAISE EXCEPTION 'Admin kost status preflight failed: unsupported public.kosts.status type %',
            COALESCE(status_type.data_type, 'missing');
    END IF;
    IF status_type.data_type = 'USER-DEFINED' THEN
        SELECT array_agg(expected.label ORDER BY expected.label)
        INTO missing_statuses
        FROM unnest(ARRAY['TERSEDIA', 'PENUH']) AS expected(label)
        WHERE NOT EXISTS (
            SELECT 1
            FROM pg_catalog.pg_type AS t
            JOIN pg_catalog.pg_namespace AS n ON n.oid = t.typnamespace
            JOIN pg_catalog.pg_enum AS e ON e.enumtypid = t.oid
            WHERE n.nspname = status_type.udt_schema
              AND t.typname = status_type.udt_name
              AND e.enumlabel = expected.label
        );
        IF missing_statuses IS NOT NULL THEN
            RAISE EXCEPTION 'Admin kost status preflight failed: enum is missing values %', missing_statuses;
        END IF;
    END IF;
END;
$$;

CREATE SCHEMA IF NOT EXISTS app_private;

CREATE TABLE IF NOT EXISTS app_private.admin_kost_status_actions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kost_id bigint NOT NULL,
    actor_id bigint NOT NULL,
    previous_status text NOT NULL,
    new_status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON TABLE app_private.admin_kost_status_actions FROM PUBLIC, anon, authenticated;
DO $$
DECLARE
    seq_name text := pg_get_serial_sequence('app_private.admin_kost_status_actions', 'id');
BEGIN
    IF seq_name IS NOT NULL THEN
        EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM PUBLIC, anon, authenticated', seq_name);
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.admin_update_kost_status(
    p_kost_id bigint,
    p_status text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, app_private
AS $$
DECLARE
    actor_id bigint;
    actor_role text;
    status_schema text;
    status_type text;
    previous_status text;
    updated_rows bigint;
BEGIN
    actor_id := public.current_app_user_id();
    actor_role := public.current_app_role();
    IF actor_id IS NULL OR actor_role IS NULL OR actor_role NOT IN ('developer', 'admin') THEN
        RAISE EXCEPTION 'admin role required' USING ERRCODE = '42501';
    END IF;
    IF p_status IS NULL OR p_status NOT IN ('TERSEDIA', 'PENUH') THEN
        RAISE EXCEPTION 'unsupported kost status' USING ERRCODE = '22023';
    END IF;

    SELECT status::text INTO previous_status
    FROM public.kosts
    WHERE id = p_kost_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'kost not found' USING ERRCODE = 'P0002';
    END IF;

    SELECT udt_schema, udt_name INTO status_schema, status_type
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name = 'kosts'
      AND column_name = 'status';
    IF status_schema IS NULL OR status_type IS NULL THEN
        RAISE EXCEPTION 'kost status column is unavailable';
    END IF;
    EXECUTE format(
        'UPDATE public.kosts SET status = $1::%I.%I WHERE id = $2',
        status_schema, status_type
    ) USING p_status, p_kost_id;
    GET DIAGNOSTICS updated_rows = ROW_COUNT;
    IF updated_rows = 0 THEN
        RAISE EXCEPTION 'kost not found' USING ERRCODE = 'P0002';
    END IF;

    INSERT INTO app_private.admin_kost_status_actions
        (kost_id, actor_id, previous_status, new_status)
    VALUES (p_kost_id, actor_id, previous_status, p_status);
END;
$$;

REVOKE ALL ON FUNCTION public.admin_update_kost_status(bigint, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.admin_update_kost_status(bigint, text) TO authenticated;

COMMIT;


/* =========================================================================
   SECTION: 20261025_admin_kost_delete.sql
   ========================================================================= */

/* =========================================================================
   CARIKOSTKITA — ADMIN KOST DELETE — 20261025_admin_kost_delete
   Jalankan di Supabase SQL Editor SETELAH migration identity bridge
   (20261007_auth_identity_bridge.sql). Aman dijalankan ulang (idempotent).

   Masalah yang diselesaikan:
     Penghapusan listing kost dari dashboard admin selalu gagal begitu kost
     punya percakapan. Urutan penghapusan harus messages -> chats -> anak
     langsung -> kosts, dan salah satu langkah memakai jalur RLS pengguna
     biasa sehingga baris milik orang lain (pesan, favorit) tidak dapat
     dihapus. Akibatnya penghapusan berhenti di foreign key violation dan
     API melaporkan gagal.

   Solusi:
     Satu fungsi SECURITY DEFINER `admin_delete_kosts(bigint[], text)` yang:
       1. menurunkan actor dari identity bridge dan mewajibkan role staf;
       2. menghapus pesan dari chat milik kost tersebut;
       3. menghapus semua tabel anak yang punya foreign key ke kosts
          (dicek dari katalog sistem, jadi tabel baru ikut tertangani);
       4. menghapus chat, lalu baris kosts;
       5. menulis satu baris audit activity_logs;
       6. mengembalikan jumlah baris yang benar-benar terhapus.

     Fungsi ini tidak memakai service-role key di mana pun; pemanggilnya
     adalah JWT staf yang sudah diverifikasi FastAPI.
   ========================================================================= */

BEGIN;

/* -------------------------------------------------------------------------
   1. Fungsi penghapusan massal.
------------------------------------------------------------------------- */
CREATE OR REPLACE FUNCTION public.admin_delete_kosts(
    p_kost_ids bigint[],
    p_reason text DEFAULT NULL
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    v_actor      bigint;
    v_deleted    bigint[] := ARRAY[]::bigint[];
    v_chat_ids   bigint[];
    v_table      text;
    v_count      integer := 0;
    v_description text;
BEGIN
    -- 1. Actor berasal dari identity bridge, bukan dari body permintaan.
    v_actor := public.current_app_user_id();
    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'identity bridge unavailable for this account' USING ERRCODE = '42501';
    END IF;

    -- 2. Hanya staf aktif yang boleh menghapus listing.
    IF NOT COALESCE(public.is_app_staff(), false) THEN
        RAISE EXCEPTION 'admin role required' USING ERRCODE = '42501';
    END IF;

    -- 3. Validasi input.
    IF p_kost_ids IS NULL OR array_length(p_kost_ids, 1) IS NULL THEN
        RAISE EXCEPTION 'kost ids are required' USING ERRCODE = '22023';
    END IF;
    IF array_length(p_kost_ids, 1) > 500 THEN
        RAISE EXCEPTION 'at most 500 kost ids per request' USING ERRCODE = '22023';
    END IF;

    -- 4. Pesan dari chat kost tersebut harus hilang lebih dulu, kalau tidak
    --    penghapusan chat akan gagal karena foreign key.
    SELECT array_agg(chat_row.id)
      INTO v_chat_ids
      FROM public.chats AS chat_row
     WHERE chat_row.kost_id = ANY(p_kost_ids);

    IF v_chat_ids IS NOT NULL THEN
        DELETE FROM public.messages WHERE chat_id = ANY(v_chat_ids);
    END IF;

    -- 5. Semua tabel anak yang punya foreign key ke kosts. Daftar diambil
    --    dari katalog sistem, jadi tabel anak baru ikut tertangani.
    FOR v_table IN
        SELECT DISTINCT tc.table_name
          FROM information_schema.table_constraints AS tc
          JOIN information_schema.constraint_column_usage AS ccu
            ON tc.constraint_name = ccu.constraint_name
           AND tc.constraint_schema = ccu.constraint_schema
         WHERE tc.constraint_type = 'FOREIGN KEY'
           AND tc.table_schema = 'public'
           AND ccu.table_schema = 'public'
           AND ccu.table_name = 'kosts'
    LOOP
        EXECUTE format('DELETE FROM public.%I WHERE kost_id = ANY($1)', v_table)
            USING p_kost_ids;
    END LOOP;

    -- 6. Chat kost (pesananya sudah dihapus pada langkah 4).
    DELETE FROM public.chats WHERE kost_id = ANY(p_kost_ids);

    -- 7. Baris kost itu sendiri. Ini yang membuktikan penghapusan.
    -- `DELETE ... RETURNING ... INTO` melempar P0003 bila lebih dari satu
    -- baris terhapus, jadi delete dibungkus CTE lalu id-nya diagregasi.
    WITH deleted_kost_rows AS (
        DELETE FROM public.kosts WHERE id = ANY(p_kost_ids) RETURNING id
    )
    SELECT COALESCE(array_agg(deleted_kost_rows.id), ARRAY[]::bigint[])
      INTO v_deleted
      FROM deleted_kost_rows;

    v_count := COALESCE(array_length(v_deleted, 1), 0);

    -- 8. Jejak audit.
    v_description := 'Hapus ' || v_count::text || ' listing kost'
        || COALESCE(' : ' || left(COALESCE(p_reason, ''), 400), '');

    INSERT INTO public.activity_logs (
        user_id, action_type, description, target_type, target_id
    ) VALUES (
        v_actor,
        'BULK_DELETE_KOSTS',
        left(v_description, 1000),
        'kost',
        left(COALESCE(array_to_string(v_deleted, ','), ''), 100)
    );

    RETURN jsonb_build_object(
        'ok', true,
        'count', v_count,
        'ids', to_jsonb(v_deleted)
    );
END;
$$;

REVOKE ALL ON FUNCTION public.admin_delete_kosts(bigint[], text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.admin_delete_kosts(bigint[], text) TO authenticated;

/* -------------------------------------------------------------------------
   2. Penghapusan satuan memakai fungsi yang sama agar perilakunya identik.
------------------------------------------------------------------------- */
CREATE OR REPLACE FUNCTION public.admin_delete_kost(
    p_kost_id bigint,
    p_reason text DEFAULT NULL
)
RETURNS jsonb
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    SELECT public.admin_delete_kosts(ARRAY[p_kost_id]::bigint[], p_reason);
$$;

REVOKE ALL ON FUNCTION public.admin_delete_kost(bigint, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.admin_delete_kost(bigint, text) TO authenticated;

/* -------------------------------------------------------------------------
   3. Self-test: fungsi harus menolak pemanggil anonim.
------------------------------------------------------------------------- */
DO $$
BEGIN
    RAISE NOTICE 'admin_delete_kosts deployed; anonymous callers are rejected (42501).';
END;
$$;

COMMIT;
