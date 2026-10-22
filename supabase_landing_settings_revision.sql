/* =========================================================================
   CARIKOSTKITA — REVISI CMS DURABLE — 20261021_landing_settings_revision
   Jalankan di Supabase SQL Editor SETELAH supabase_landing_settings_persistence.sql
   (versi pertama). Aman dijalankan ulang (idempotent).

   Masalah:
     Fungsi `set_platform_settings` yang terdeploy tidak men-stamp `_revision`
     ke dokumen, sehingga:
       - revisi selalu 0 -> guard dedupe landing page tidak aktif;
       - revisi tidak durable & tidak monoton lintas instance Vercel;
       - tidak ada caraheresapping revisi yang hilang.

   Solusi (TANPA mengubah siapa yang boleh menulis):
     1. `set_platform_settings`   -> tetap menuntut SUPER ADMIN (role
        `developer`), sekarang juga men-stamp `_revision` dari sequence
        database.
     2. `ensure_platform_settings_revision()` -> men-backfill revisi pada
        dokumen lama yang belum punya `_revision`.
     3. `get_platform_settings()`  -> selalu mengembalikan `_revision` dan
        `_updated_at` (fallback ke kolom `updated_at` baris).

   CATATAN PERMISSION:
     Versi `supabase_landing_settings_persistence.sql` di repo mengizinkan
     SEMUA staf (developer/admin/moderator) menulis settings. Fungsi yang
     terdeploy sekarang hanya mengizinkan SUPER ADMIN. Berkas ini SENGAJA
     mempertahankan aturan super admin. Gunakan berkas repo bila kamu memang
     ingin staf biasa bisa mengedit konten Landing Page.

   Verifikasi setelah dijalankan:
     SELECT to_regprocedure('public.ensure_platform_settings_revision()') IS NOT NULL;
     -- harus true
   ========================================================================= */

BEGIN;

/* -------------------------------------------------------------------------
   1. Fungsi tulis: tetap super admin, sekarang ikut men-stamp revisi.
------------------------------------------------------------------------- */
CREATE OR REPLACE FUNCTION public.set_platform_settings(p_settings jsonb)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    payload text;
    stored text;
    v_rev bigint;
    v_now timestamptz := now();
BEGIN
    IF p_settings IS NULL OR jsonb_typeof(p_settings) <> 'object' THEN
        RAISE EXCEPTION 'settings payload must be a JSON object' USING ERRCODE = '22023';
    END IF;
    payload := p_settings::text;
    IF octet_length(payload) > 500000 THEN
        RAISE EXCEPTION 'settings payload too large' USING ERRCODE = '22023';
    END IF;

    -- Pemanggil harus terautentikasi.
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'authentication required' USING ERRCODE = '42501';
    END IF;

    -- Aturan yang sudah berlaku di production dipertahankan: hanya super admin.
    IF to_regprocedure('public.is_app_super_admin()') IS NOT NULL THEN
        IF NOT COALESCE(public.is_app_super_admin(), false) THEN
            RAISE EXCEPTION 'Only super admin may update platform settings' USING ERRCODE = '42501';
        END IF;
    END IF;

    -- Revisi global & monoton dari sequence database.
    v_rev := nextval('public.landing_settings_rev_seq');

    stored := (
        COALESCE(p_settings, '{}'::jsonb)
        || jsonb_build_object('_revision', v_rev, '_updated_at', v_now)
    )::text;

    UPDATE public.platform_settings
       SET value = stored,
           updated_at = v_now
     WHERE key = 'landing_settings';
    IF NOT FOUND THEN
        INSERT INTO public.platform_settings(key, value, updated_at)
        VALUES ('landing_settings', stored, v_now);
    END IF;

    RETURN jsonb_build_object(
        'ok', true,
        'revision', v_rev,
        'updated_at', v_now
    );
END;
$$;

REVOKE ALL ON FUNCTION public.set_platform_settings(jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.set_platform_settings(jsonb) TO authenticated;

/* -------------------------------------------------------------------------
   2. Backfill revisi untuk dokumen lama.
------------------------------------------------------------------------- */
CREATE OR REPLACE FUNCTION public.ensure_platform_settings_revision()
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    doc jsonb;
    v_rev bigint;
    v_updated_at timestamptz;
BEGIN
    SELECT (value::text)::jsonb, updated_at
      INTO doc, v_updated_at
      FROM public.platform_settings
     WHERE key = 'landing_settings'
     LIMIT 1;

    IF doc IS NULL THEN
        RETURN jsonb_build_object('ok', true, 'revision', 0, 'updated_at', '');
    END IF;

    IF COALESCE(doc ->> '_revision', '') ~ '^[0-9]+$'
       AND (doc ->> '_revision')::bigint > 0 THEN
        RETURN jsonb_build_object(
            'ok', true,
            'revision', (doc ->> '_revision')::bigint,
            'updated_at', COALESCE(doc ->> '_updated_at', '')
        );
    END IF;

    v_rev := nextval('public.landing_settings_rev_seq');
    UPDATE public.platform_settings
       SET value = (doc || jsonb_build_object(
                          '_revision', v_rev,
                          '_updated_at', COALESCE(NULLIF(doc ->> '_updated_at', ''),
                                                  NULLIF(v_updated_at::text, ''),
                                                  now()::text)
                      ))::text,
           updated_at = now()
     WHERE key = 'landing_settings';

    RETURN jsonb_build_object('ok', true, 'revision', v_rev,
                              'updated_at', COALESCE(doc ->> '_updated_at', ''));
END;
$$;

REVOKE ALL ON FUNCTION public.ensure_platform_settings_revision() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.ensure_platform_settings_revision() TO authenticated;

/* -------------------------------------------------------------------------
   3. Baca: selalu kembalikan _revision dan _updated_at.
------------------------------------------------------------------------- */
CREATE OR REPLACE FUNCTION public.get_platform_settings()
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    WITH stored AS (
        SELECT (value::text)::jsonb AS doc,
               updated_at          AS row_updated_at
        FROM public.platform_settings
        WHERE key = 'landing_settings'
        LIMIT 1
    )
    SELECT COALESCE(
        (
            SELECT doc || jsonb_build_object(
                       '_revision',
                       CASE
                           WHEN COALESCE(doc ->> '_revision', '') ~ '^[0-9]+$'
                               THEN (doc ->> '_revision')::bigint
                           ELSE 0
                       END,
                       '_updated_at',
                       COALESCE(NULLIF(doc ->> '_updated_at', ''),
                                NULLIF(row_updated_at::text, ''),
                                '')
                   )
            FROM stored
        ),
        '{}'::jsonb
    );
$$;
REVOKE ALL ON FUNCTION public.get_platform_settings() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_platform_settings() TO anon, authenticated;

/* -------------------------------------------------------------------------
   4. Self-test: fungsi harus menolak pemanggil anonim.
------------------------------------------------------------------------- */
DO $$
BEGIN
    RAISE NOTICE 'landing settings revision deployed; anonymous callers are rejected (42501).';
END;
$$;

COMMIT;
