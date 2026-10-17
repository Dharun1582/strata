import { HardDrive, Loader2, Monitor, Moon, Palette, RefreshCw, Sun } from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "react-router";
import { useDisconnectStorage, useImportExisting, useMe, useStorage, useStorageBackends } from "../api/hooks";
import { Modal } from "../components/Modal";
import { PageHeader } from "../components/PageHeader";
import { StoragePicker } from "../components/StoragePicker";
import { setTheme, useTheme, type Theme } from "../lib/theme";

const corsJson = (origin: string) =>
  JSON.stringify(
    [{ AllowedOrigins: [origin], AllowedMethods: ["GET", "PUT", "HEAD"], AllowedHeaders: ["*"], ExposeHeaders: ["ETag"], MaxAgeSeconds: 3600 }],
    null,
    2,
  );

export function SettingsPage() {
  const me = useMe();
  const storage = useStorage();
  const backends = useStorageBackends();
  const backendName = backends.data?.find((b) => b.id === storage.data?.backend)?.name ?? storage.data?.backend;
  const disconnect = useDisconnectStorage();
  const sync = useImportExisting();
  const [params] = useSearchParams();
  const [editing, setEditing] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const showCors = params.get("cors") === "1" || storage.data?.cors_configured === false;
  const d = storage.data?.details;

  return (
    <>
      <PageHeader title="Settings" />
      <div className="mx-auto max-w-2xl space-y-6 p-4 md:p-6">
        <section className="card p-5">
          <h2 className="mb-3 font-medium">Account</h2>
          <dl className="grid grid-cols-[8rem_1fr] gap-y-2 text-sm">
            <dt className="text-stone-500">Username</dt>
            <dd>@{me.data?.username}</dd>
            <dt className="text-stone-500">Email</dt>
            <dd>{me.data?.email}</dd>
            <dt className="text-stone-500">Sign-in</dt>
            <dd>Google</dd>
          </dl>
        </section>

        <Appearance />

        <section className="card p-5">
          <div className="mb-3 flex items-center gap-2">
            <HardDrive size={18} />
            <h2 className="flex-1 font-medium">Storage</h2>
            {storage.data?.connected && !editing && (
              <button className="btn" onClick={() => setEditing(true)}>
                Change
              </button>
            )}
          </div>

          {storage.isPending ? (
            <Loader2 className="animate-spin text-stone-400" />
          ) : storage.data?.connected && !editing ? (
            <>
              <dl className="grid grid-cols-[8rem_1fr] gap-y-2 text-sm">
                <dt className="text-stone-500">Storage</dt>
                <dd>{backendName}</dd>
                <dt className="text-stone-500">Bucket</dt>
                <dd className="font-mono">{d?.bucket}</dd>
                <dt className="text-stone-500">Region</dt>
                <dd className="font-mono">{d?.region}</dd>
                <dt className="text-stone-500">Access key</dt>
                <dd className="font-mono">••••{d?.access_key_hint}</dd>
              </dl>
              <div className="mt-5 flex flex-wrap gap-2 border-t border-stone-100 pt-4">
                <button className="btn" onClick={() => sync.mutate()} disabled={sync.isPending}>
                  <RefreshCw size={16} className={sync.isPending ? "animate-spin" : ""} /> Import existing files
                </button>
                <button className="btn text-red-600" onClick={() => setConfirm(true)}>
                  Disconnect
                </button>
              </div>
              {sync.data && (
                <p className="mt-2 text-sm text-stone-600">
                  {sync.data.count ? `Imported ${sync.data.count} new files.` : "Everything in your bucket is already in Strata."}
                </p>
              )}
              {sync.error && <p className="mt-2 text-sm text-red-600">{sync.error.message}</p>}
            </>
          ) : (
            <>
              <p className="mb-4 text-sm text-stone-600">
                Switching to a different bucket clears Strata's library and albums. Files in your old bucket are not touched.
              </p>
              <StoragePicker initial={storage.data?.backend} onConnected={() => setEditing(false)} />
              {editing && (
                <button className="btn mt-2 w-full" onClick={() => setEditing(false)}>
                  Cancel
                </button>
              )}
            </>
          )}
        </section>

        {showCors && storage.data?.connected && (
          <section className="card border-amber-300 bg-amber-50 p-5 text-sm">
            <h2 className="mb-2 font-medium">One more step: allow browser access</h2>
            <p className="mb-3 text-stone-700">
              Strata couldn't set your bucket's CORS rules automatically (your key may not have permission, or the
              provider configures it differently). Add this CORS policy to the bucket in your provider's dashboard so
              uploads and previews work:
            </p>
            <pre className="overflow-x-auto rounded-lg bg-surface p-3 text-xs">{corsJson(window.location.origin)}</pre>
          </section>
        )}
      </div>

      {confirm && (
        <Modal title="Disconnect storage?" onClose={() => setConfirm(false)}>
          <p className="mb-4 text-sm text-stone-600">
            Strata will forget your keys, library and albums. Your files stay in your bucket — you can reconnect and
            import them later.
          </p>
          <div className="flex justify-end gap-2">
            <button className="btn" onClick={() => setConfirm(false)}>
              Cancel
            </button>
            <button
              className="btn btn-danger"
              disabled={disconnect.isPending}
              onClick={() => disconnect.mutate(undefined, { onSuccess: () => window.location.assign("/setup") })}
            >
              Disconnect
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}

const THEMES: { value: Theme; label: string; icon: typeof Sun }[] = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System", icon: Monitor },
];

function Appearance() {
  const theme = useTheme();
  return (
    <section className="card p-5">
      <div className="mb-1 flex items-center gap-2">
        <Palette size={18} />
        <h2 className="font-medium" id="appearance-heading">
          Appearance
        </h2>
      </div>
      <p className="mb-4 text-sm text-stone-600">
        System matches your device's light or dark setting. Saved on this browser; published albums always use the light
        theme.
      </p>
      <div role="radiogroup" aria-labelledby="appearance-heading" className="grid gap-2 sm:grid-cols-3">
        {THEMES.map(({ value, label, icon: Icon }) => {
          const active = theme === value;
          return (
            <button
              key={value}
              type="button"
              role="radio"
              aria-checked={active}
              onClick={() => setTheme(value)}
              className={`flex items-center gap-2 rounded-lg border px-3 py-2.5 text-sm font-medium transition ${
                active
                  ? "border-stone-900 bg-stone-900 text-stone-50"
                  : "border-stone-200 bg-surface text-stone-700 hover:border-stone-400"
              }`}
            >
              <Icon size={16} /> {label}
            </button>
          );
        })}
      </div>
    </section>
  );
}
