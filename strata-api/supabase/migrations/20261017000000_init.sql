-- =============================================================================
-- Strata — database schema (run once on an empty database)
--
-- Only the Strata API connects to this database (via DATABASE_URL). The
-- Supabase Data API (PostgREST) must NOT be able to read these tables, so every
-- table has RLS enabled with no policies, and anon/authenticated get no grants.
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Enums
-- ---------------------------------------------------------------------------

-- Which storage backend a user's media lives in. Add new values with:
--   alter type storage_backend add value 'gcs';
create type storage_backend as enum ('s3');

-- How a user signs in. Add new values the same way (e.g. 'github', 'apple').
create type auth_provider as enum ('google');

create type media_kind as enum ('image', 'video', 'other');

create type upload_status as enum ('pending', 'ready');

create type derivative_status as enum ('pending', 'ready', 'failed', 'unsupported');

-- ---------------------------------------------------------------------------
-- Helpers
-- ---------------------------------------------------------------------------

create or replace function set_updated_at() returns trigger
language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- ---------------------------------------------------------------------------
-- users
-- ---------------------------------------------------------------------------

create table users (
  id              uuid primary key default gen_random_uuid(),
  email           text not null,
  -- Chosen by the user during onboarding; null until then.
  username        text,
  display_name    text,
  avatar_url      text,
  -- Which backend this user's media lives in; null until they connect storage.
  -- Credentials for each backend live in that backend's own table
  -- (s3_credentials for 's3').
  storage_backend storage_backend,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),

  constraint users_email_lowercase check (email = lower(email)),
  constraint users_username_format check (username ~ '^[a-z0-9_]{3,30}$')
);

create unique index users_email_key on users (email);
create unique index users_username_key on users (username);

create trigger users_set_updated_at
  before update on users
  for each row execute function set_updated_at();

-- ---------------------------------------------------------------------------
-- user_identities — one row per external sign-in (Google today, more later)
-- ---------------------------------------------------------------------------

create table user_identities (
  id               uuid primary key default gen_random_uuid(),
  user_id          uuid not null references users (id) on delete cascade,
  provider         auth_provider not null,
  -- The provider's stable user id (Google's "sub" claim). Never the email.
  provider_subject text not null,
  email            text,
  created_at       timestamptz not null default now(),
  last_login_at    timestamptz not null default now(),

  constraint user_identities_provider_subject_key unique (provider, provider_subject)
);

create index user_identities_user_id_idx on user_identities (user_id);

-- ---------------------------------------------------------------------------
-- s3_credentials — S3 / S3-compatible bucket config (AWS, R2, B2, Wasabi, MinIO)
--
-- Secrets are encrypted by the API with AES-256-GCM before they get here.
-- Each *_enc column holds: 12-byte nonce || ciphertext || 16-byte tag.
-- The encryption key lives only in the API's environment, never in this DB.
-- ---------------------------------------------------------------------------

create table s3_credentials (
  id                    uuid primary key default gen_random_uuid(),
  user_id               uuid not null references users (id) on delete cascade,
  -- null = AWS S3; otherwise the provider's endpoint, e.g.
  -- https://<account>.r2.cloudflarestorage.com
  endpoint_url          text,
  region                text not null default 'us-east-1',
  bucket                text not null,
  force_path_style      boolean not null default false,
  access_key_id_enc     bytea not null,
  secret_access_key_enc bytea not null,
  -- Last 4 chars of the access key id, so the UI can show which key is in use.
  access_key_hint       text not null,
  -- Which master key encrypted this row (supports key rotation).
  key_version           smallint not null default 1,
  created_at            timestamptz not null default now(),
  updated_at            timestamptz not null default now(),

  -- One S3 config per user for now. Drop this to allow several buckets.
  constraint s3_credentials_user_id_key unique (user_id)
);

create trigger s3_credentials_set_updated_at
  before update on s3_credentials
  for each row execute function set_updated_at();

-- ---------------------------------------------------------------------------
-- media_items — metadata only; the bytes stay in the user's bucket
-- ---------------------------------------------------------------------------

create table media_items (
  id                uuid primary key default gen_random_uuid(),
  user_id           uuid not null references users (id) on delete cascade,
  object_key        text not null,
  filename          text not null,
  content_type      text not null,
  kind              media_kind not null,
  size_bytes        bigint not null default 0,
  width             integer,
  height            integer,
  taken_at          timestamptz,
  -- Timeline position: taken_at when known, otherwise upload time.
  sort_at           timestamptz not null default now(),
  status            upload_status not null default 'pending',
  thumb_key         text,
  preview_key       text,
  derivative_status derivative_status not null default 'pending',
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),

  constraint media_items_user_object_key unique (user_id, object_key)
);

create index media_items_timeline_idx on media_items (user_id, sort_at desc, id desc);

create trigger media_items_set_updated_at
  before update on media_items
  for each row execute function set_updated_at();

-- ---------------------------------------------------------------------------
-- albums
-- ---------------------------------------------------------------------------

create table albums (
  id               uuid primary key default gen_random_uuid(),
  user_id          uuid not null references users (id) on delete cascade,
  name             text not null,
  description      text,
  -- Banner photo; null = use the newest photo in the album.
  cover_media_id   uuid references media_items (id) on delete set null,
  -- Publishing: the album is public at /@username/<slug> while published_at is set.
  -- Visitors always see the album's current photos.
  slug             text,
  published_at     timestamptz,
  -- Optional viewing password: scrypt hash, never the password itself.
  password_hash    text,
  -- Bumped whenever the password changes; signs out visitors who unlocked it.
  password_version integer not null default 0,
  allow_downloads  boolean not null default false,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),

  constraint albums_name_length check (char_length(name) between 1 and 120),
  constraint albums_description_length check (description is null or char_length(description) <= 500),
  constraint albums_slug_format check (
    slug is null or (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$' and char_length(slug) <= 60)
  )
);

create index albums_user_id_idx on albums (user_id, created_at desc);
-- URL names are unique per user.
create unique index albums_user_slug_key on albums (user_id, slug) where slug is not null;

create trigger albums_set_updated_at
  before update on albums
  for each row execute function set_updated_at();

create table album_items (
  album_id  uuid not null references albums (id) on delete cascade,
  media_id  uuid not null references media_items (id) on delete cascade,
  added_at  timestamptz not null default now(),
  primary key (album_id, media_id)
);

create index album_items_media_id_idx on album_items (media_id);

-- ---------------------------------------------------------------------------
-- Lock the tables away from the Supabase Data API
-- ---------------------------------------------------------------------------

alter table users           enable row level security;
alter table user_identities enable row level security;
alter table s3_credentials  enable row level security;
alter table media_items     enable row level security;
alter table albums          enable row level security;
alter table album_items     enable row level security;

do $$
declare
  r text;
begin
  foreach r in array array['anon', 'authenticated'] loop
    if exists (select 1 from pg_roles where rolname = r) then
      execute format(
        'revoke all on users, user_identities, s3_credentials, media_items, albums, album_items from %I', r);
    end if;
  end loop;
end;
$$;
