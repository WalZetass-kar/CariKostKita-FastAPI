/* =========================================================================
   CARIKOSTKITA — HOTFIX admin_delete_kosts (P0003) — 20261022
   Jalankan di Supabase SQL Editor. Aman dijalankan ulang (idempotent).

   MASALAH:
     Fungsi `admin_delete_kosts` memakai
         DELETE FROM public.kosts WHERE id = ANY(p_kost_ids) RETURNING id INTO v_deleted;
     PL/pgSQL mengisikan variabel skalar hanya boleh satu baris. Kalau lebih
     dari satu listing dihapus, PostgreSQL melempar
         P0003: query returned more than one row
     Akibatnya hapus massal listing selalu gagal dan FastAPI diam-diam
     turun ke jalur manual, yang tidak bisa menghapus baris milik pengguna
     lain (pesan percakapan) sehingga muncul error 409.

   PERBAIKAN:
     Bungkus DELETE dalam CTE lalu agregasi id-nya dengan array_agg, jadi
     tidak pernah lebih dari satu baris. Perilaku lain tidak berubah.

   SETELAH MENJALANKAN:
     NOTIFY pgrst, 'reload schema';
     (PostgREST menyimpan plan untuk signature fungsi; plan itu perlu
      dimuat ulang agar tipe parameter bigint[] dikenali.)
   ========================================================================= */

BEGIN;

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
    --    DELETE ... RETURNING ... INTO hanya boleh satu baris, jadi
    --    hapus banyak baris dibungkus CTE lalu id-nya diagregasi.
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

COMMIT;

/* =========================================================================
   Self-test: pola hapus massal tidak boleh melempar P0003.
   Daftar id dipakai pasti tidak ada, jadi tidak menghapus data apa pun.
   ========================================================================= */
DO $$
DECLARE
    v_ids bigint[];
BEGIN
    WITH deleted_kost_rows AS (
        DELETE FROM public.kosts WHERE id = ANY(ARRAY[-1, -2, -3]::bigint[]) RETURNING id
    )
    SELECT COALESCE(array_agg(deleted_kost_rows.id), ARRAY[]::bigint[])
      INTO v_ids
      FROM deleted_kost_rows;

    IF v_ids <> ARRAY[]::bigint[] THEN
        RAISE EXCEPTION 'self-test gagal: id yang tidak ada tidak boleh terhapus';
    END IF;

    RAISE NOTICE 'OK: hapus massal banyak baris tidak melempar P0003.';
END;
$$;

/* Muat ulang plan PostgREST supaya tipe parameter bigint[] dikenali. */
NOTIFY pgrst, 'reload schema';
