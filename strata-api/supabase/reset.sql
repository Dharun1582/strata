-- =============================================================================
-- Strata — DELETE EVERYTHING (all tables, types and data). Not a migration.
--
-- Run this in the Supabase SQL editor only when you want to start over, then
-- run migrations/20261017000000_init.sql to set the database up again.
-- Files in users' buckets are not touched.
-- =============================================================================

drop table if exists page_media, pages, album_items, albums, media_items,
  s3_credentials, user_identities, users cascade;

drop type if exists derivative_status, upload_status, media_kind, auth_provider,
  storage_backend cascade;

drop function if exists set_updated_at() cascade;

-- Forget the migration history Supabase's GitHub integration keeps, so the
-- single init migration can be applied again.
do $$
begin
  if to_regclass('supabase_migrations.schema_migrations') is not null then
    delete from supabase_migrations.schema_migrations;
  end if;
end;
$$;
