# Strata

A simple, open-source photo and video gallery that runs on **storage you own**. Connect your own
Amazon S3 bucket and get a familiar gallery on top. You pay AWS directly, often a fraction of a
Google One or iCloud+ plan, and your files stay in your account.

```
strata/        React + Vite + TypeScript frontend
strata-api/    FastAPI backend (Python), Supabase Postgres, Google sign-in
```

## Features

- **All Media:** photos and videos in one timeline, sorted by the date each photo was taken
  (from its EXIF data) or the upload date.
- **Uploads:** pick several files or drag them anywhere onto the page. Files go straight from the
  browser to your bucket. HEIC (iPhone) photos are supported. **Import from bucket** adds files that
  were already there.
- **Previews:** thumbnails and screen-sized previews for photos, and poster frames for videos.
- **Albums:** group photos and videos, and pick a cover photo.
- **Published albums:** share an album at `/@username/album-name`. You can add a title,
  description, cover banner, optional password and downloads. The page is fast and responsive,
  and new photos you add appear on it automatically.
- **Works on phones:** one item per row on small screens, with swipe in the full-screen viewer.

## How it works

- **Bring your own bucket.** Each user connects their own bucket. Their keys are encrypted with
  AES-256-GCM before they reach the database. The encryption key exists only in the API's
  environment, and keys are never sent back to the browser.
- **Files never pass through the server.** The API hands the browser short-lived presigned URLs.
  Uploads and downloads go straight between the browser and the bucket.
- **Previews.** After an upload, the API makes a 400px thumbnail and a 1600px preview (WebP),
  plus a poster frame for videos. They're stored in the user's bucket under `.strata/`. ffmpeg is
  bundled through the `imageio-ffmpeg` package; an ffmpeg on your PATH is used first.
- **Only the API talks to Supabase.** The frontend only knows the API. Sign-in is Google OAuth
  handled by the API, which sets an httpOnly session cookie.

### Architecture (SOLID seams)

| Concern | Interface | Today | Add later |
|---|---|---|---|
| Storage | `StorageProvider` + `StorageBackendAdapter` (`app/storage/base.py`) | Amazon S3 | S3-compatible (R2, B2), GCS, Azure… |
| Sign-in | `IdentityProvider` (`app/auth/base.py`) | Google | GitHub, Apple, email |
| Previews | `MediaProcessor` (`app/media/processors.py`) | images, video | PDFs, RAW |
| Secrets | `SecretCipher` (`app/core/crypto.py`) | AES-GCM with key rotation | KMS / Vault |

**Adding a storage backend:**

1. Implement the two storage interfaces. Give the adapter a `name` and `description`; they're
   shown in the storage picker.
2. Register the adapter in `app/storage/registry.py`.
3. Add a credentials table, and run `alter type storage_backend add value '…'` in a new migration.
4. On the frontend, add its connect form and icon to `BACKENDS` in
   `strata/src/components/StoragePicker.tsx`.

It then appears in the list users choose from when they sign up. Routes and services don't change.

### Data model

`strata-api/supabase/migrations/20261017000000_init.sql` is the source of truth.

- `users`: email, unique `username` (chosen at first sign-in), and the `storage_backend` enum
  (`s3`; null until storage is connected).
- `user_identities`: one row per (provider, subject) sign-in, so more providers can be added later.
- `s3_credentials`: one per user. Holds the bucket, region and endpoint, plus the **encrypted**
  access key and secret.
- `media_items`: metadata only. The bytes stay in the bucket.
- `albums` and `album_items`: albums and their contents. Publishing settings (link name,
  description, password hash, downloads) live on `albums`.

Every table has RLS enabled with no policies, so Supabase's public Data API can't read them.

---

## Run it locally

### Prerequisites

- [uv](https://docs.astral.sh/uv/), which installs Python for you
- Node 20+
- A Supabase project
- An AWS S3 bucket with an IAM access key

### 1. Database (Supabase)

Apply the schema once, using either option:

- **SQL editor:** paste `strata-api/supabase/migrations/20261017000000_init.sql` into
  Supabase → SQL Editor and run it.
- **GitHub integration:** Supabase → Project Settings → Integrations → GitHub → set
  **Working directory** to `strata-api`. Migrations in `strata-api/supabase/migrations` deploy
  when they're merged to your production branch.

To start over, run `strata-api/supabase/reset.sql` in the SQL editor, then run the init migration
again. The reset deletes every Strata table and all its data, but not the files in your bucket.

### 2. Google OAuth client

Google Cloud Console → APIs & Services → Credentials → **Create OAuth client ID** → Web application:

- Authorized JavaScript origins: `http://localhost:5173`
- Authorized redirect URIs: `http://localhost:5173/api/auth/google/callback`

While the OAuth consent screen is in **Testing**, only the test users you add there can sign in.
You don't need to enable Google in Supabase Auth, because Strata doesn't use Supabase Auth.

### 3. API

```bash
cd strata-api
cp .env.example .env               # then fill it in (see the comments inside)
uv sync
uv run python -m app.core.crypto   # prints a value for CREDENTIALS_ENCRYPTION_KEYS
uv run uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/api/docs

### 4. S3 bucket and IAM key

Create a bucket and keep **Block all public access** on; Strata only uses signed URLs. Then create
an IAM user with an access key and this policy (replace `YOUR-BUCKET`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket", "s3:GetBucketCORS", "s3:PutBucketCORS"],
      "Resource": "arn:aws:s3:::YOUR-BUCKET"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::YOUR-BUCKET/*"
    }
  ]
}
```

You enter the bucket name, region and keys in the app, never in `.env`.

### 5. Frontend

```bash
cd strata
npm install
npm run dev                   # http://localhost:5173
```

Open http://localhost:5173, sign in with Google, choose a username, and pick **Amazon S3** as
your storage.

### Checks

```bash
cd strata-api
uv run ruff check
uv run pytest

cd ../strata
npm run build                 # type-checks and builds both entry points
```

## Bucket CORS

Browsers upload directly to your bucket, so the bucket must allow your Strata origin. Strata sets
this when you connect storage. If your key isn't allowed to, Settings shows the JSON to paste into
the bucket's CORS settings. When Strata moves to a new address (for example, production), reconnect
storage there or add the new origin to the bucket's CORS.

## Published albums

Open an album and choose **Publish**. The album is shared at `/@username/album-name`, with:

- a title, a short description and a cover photo banner
- an optional viewing password, stored as a hash (you can change or remove it, but not recover it)
- an option to let visitors download photos

The page always shows the album's current photos. It's served by `strata/view.html`, a separate
bundle without a framework (about 6 KB of JavaScript, gzipped), so it loads fast even on slow phones.

**Hosting:** the frontend has two entry points. Configure your host to rewrite `/@*` →
`/view.html`, and everything else → `/index.html`. In development, Vite does this for you.

## Deploy (Render + GitHub Actions)

Production is one Docker image (`Dockerfile`) that runs the API and also serves the built
frontend, so the whole app lives on one address. It runs on Render's **free** plan in Singapore,
Render's closest region to India. Supabase stays as the database.

**How it works**

- **GitHub Actions** (`.github/workflows/ci.yml`) runs on every push and pull request:
  - backend lint and tests
  - frontend type-check and build
  - a Docker build, with the image started and smoke-tested
- **Render** (`render.yaml`) deploys `main` **only after those checks pass**
  (`autoDeployTrigger: checksPass`). It builds the image, starts it, and switches over once
  `/api/health` responds.
- **Secrets** (database URL, Google OAuth keys, encryption key) are stored in Render, never in
  the repo or the image. Render generates the session secret.
- **Database changes** still deploy through Supabase's GitHub integration.

**What the free plan means**

- **Sleeps when idle.** After 15 minutes without visits the app stops, and the next visit
  takes **about a minute** while it starts again.
- **Small machine.** 512 MB of memory and a tenth of a CPU, so thumbnails are made one at a
  time (`DERIVATIVE_CONCURRENCY=1`) and take a few seconds each.
- **Monthly limits.** 750 instance hours and limited bandwidth. Photos and videos don't count:
  they go straight between browsers and your bucket.
- **Supabase's free plan** pauses a project after a week without activity, so open the app now
  and then.
- **Room to grow.** A paid Render instance removes the sleep and the CPU limit, with no code
  changes.

### One-time setup

1. **Sign up at https://render.com** with GitHub, and give Render access to this repository.
2. **Create the service.** New → **Blueprint** → choose this repo. Render reads `render.yaml`
   and asks for four values:

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | Supabase → Connect → **Session pooler** connection string (port 5432) |
   | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | From your Google OAuth client |
   | `CREDENTIALS_ENCRYPTION_KEYS` | The **same value as your local `.env`** if production uses the same Supabase database. Otherwise, a new one from `uv run python -m app.core.crypto`. Back it up. |

   Apply it. The first build takes a few minutes, and the app's address appears at the top of
   the service page, for example `https://strata-xxxx.onrender.com`.
3. **Update your Google OAuth client** (Google Cloud Console → APIs & Services → Credentials).
   Add that address as an authorized JavaScript origin, and
   `https://strata-xxxx.onrender.com/api/auth/google/callback` as a redirect URI. Publish the
   consent screen when you want anyone, not just test users, to sign in.
4. **Allow the new address in your bucket's CORS**: open the live app, sign in, then go to
   Settings → Storage → Change and reconnect. That adds the new origin to your bucket's CORS.

From then on, **push to `main`**. Once CI is green, Render deploys, and `/api/health` reports
the running commit. A failed deploy never replaces the running version, and you can roll back
to an earlier deploy from the service's **Events** page.

**Custom domain:** add it under the service's Settings → Custom Domains, set the environment
variable `FRONTEND_URL` to `https://your.domain`, then update the OAuth client and reconnect
storage. `GOOGLE_REDIRECT_URI` follows `FRONTEND_URL` automatically.

**Run the production image locally:** from the repo root, run `docker build -t strata .`, then
`docker run -p 8080:8080 --env-file strata-api/.env -e FRONTEND_URL=http://localhost:8080 strata`.
Open http://localhost:8080; the Google client needs that address as an origin and redirect URI too.

## Roadmap

- S3-compatible providers (Cloudflare R2, Backblaze B2, Wasabi)
- Optional space-saving compression for photo uploads
- Multipart uploads for files over 5 GB
- More sign-in providers

## License

[Apache 2.0](LICENSE)
