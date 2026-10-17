import { Check, Copy, Download, ExternalLink, Globe, ImageIcon, Loader2, Lock, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";
import { checkAlbumSlug, useAlbumPassword, useMe, usePublishAlbum, useUnpublishAlbum, useUpdateAlbum } from "../api/hooks";
import type { Album, SlugCheck } from "../api/types";

const msg = (e: unknown) => (e instanceof ApiError ? e.message : "Something went wrong. Please try again.");

function useSlugCheck(albumId: string, slug: string, current: string | null) {
  const [check, setCheck] = useState<SlugCheck | null>(null);
  useEffect(() => {
    if (!slug || slug === current) return setCheck(null);
    const ctl = new AbortController();
    const t = setTimeout(() => checkAlbumSlug(albumId, slug, ctl.signal).then(setCheck).catch(() => {}), 300);
    return () => {
      clearTimeout(t);
      ctl.abort();
    };
  }, [albumId, slug, current]);
  return check;
}

function PasswordSection({ album }: { album: Album }) {
  const setPassword = useAlbumPassword(album.id);
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const save = (password: string | null) =>
    setPassword.mutate(password, {
      onSuccess: () => {
        setEditing(false);
        setValue("");
      },
      onError: (e) => setError(msg(e)),
    });
  return (
    <div className="rounded-lg border border-stone-200 p-3">
      <div className="flex items-center gap-2">
        {album.has_password ? <Lock size={16} className="text-violet-700" /> : <Globe size={16} className="text-stone-500" />}
        <p className="flex-1 text-sm">{album.has_password ? "Only people with the password can view" : "Anyone with the link can view"}</p>
        {!editing && (
          <button type="button" className="text-sm font-medium text-violet-700 hover:underline" onClick={() => setEditing(true)}>
            {album.has_password ? "Change" : "Add password"}
          </button>
        )}
      </div>
      {editing && (
        <form
          className="mt-3 space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (value.length < 4) return setError("Use at least 4 characters.");
            save(value);
          }}
        >
          <input
            autoFocus
            type="password"
            autoComplete="new-password"
            className="input"
            placeholder={album.has_password ? "New password" : "Choose a password"}
            value={value}
            onChange={(e) => {
              setValue(e.target.value);
              setError("");
            }}
            aria-label="Album password"
          />
          {error && <p className="text-xs text-red-600">{error}</p>}
          <p className="text-xs text-stone-500">
            Share it with your guests. {album.has_password && "Changing it signs out everyone who used the old one."}
          </p>
          <div className="flex justify-end gap-2">
            {album.has_password && (
              <button type="button" className="btn mr-auto py-1 text-red-600" disabled={setPassword.isPending} onClick={() => save(null)}>
                Remove password
              </button>
            )}
            <button type="button" className="btn py-1" onClick={() => (setEditing(false), setValue(""), setError(""))}>
              Cancel
            </button>
            <button className="btn btn-primary py-1" disabled={setPassword.isPending}>
              {setPassword.isPending && <Loader2 size={14} className="animate-spin" />} Save password
            </button>
          </div>
        </form>
      )}
    </div>
  );
}

/** Text field that saves when you leave it. */
function SavedField({
  label,
  value,
  placeholder,
  multiline,
  maxLength,
  onSave,
}: {
  label: string;
  value: string;
  placeholder?: string;
  multiline?: boolean;
  maxLength: number;
  onSave: (v: string) => void;
}) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  const commit = () => draft.trim() !== value && onSave(draft.trim());
  const props = {
    className: "input",
    value: draft,
    maxLength,
    placeholder,
    "aria-label": label,
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setDraft(e.target.value),
    onBlur: commit,
  };
  return (
    <label className="block">
      <span className="label">{label}</span>
      {multiline ? <textarea {...props} rows={2} className="input resize-none" /> : <input {...props} onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()} />}
    </label>
  );
}

export function PublishAlbumPanel({ album, onClose }: { album: Album; onClose: () => void }) {
  const me = useMe();
  const update = useUpdateAlbum(album.id);
  const publish = usePublishAlbum(album.id);
  const unpublish = useUnpublishAlbum(album.id);
  const [slug, setSlug] = useState(album.slug ?? album.suggested_slug);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  // Toggle instantly; undo only if saving fails.
  const [downloads, setDownloads] = useState(album.allow_downloads);
  useEffect(() => setDownloads(album.allow_downloads), [album.allow_downloads]);
  const ref = useRef<HTMLDivElement>(null);
  const check = useSlugCheck(album.id, slug, album.slug);
  const url = album.public_path ? `${window.location.origin}${album.public_path}` : null;
  const slugChanged = album.published && slug !== album.slug;
  const slugInvalid = !!check && !check.available;

  useEffect(() => {
    const onDown = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && onClose();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("mousedown", onDown);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("mousedown", onDown);
      window.removeEventListener("keydown", onKey);
    };
  }, [onClose]);

  const copy = async () => {
    if (!url) return;
    await navigator.clipboard?.writeText(url).catch(() => {});
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  const doPublish = () => {
    setError("");
    publish.mutate(slug, { onError: (e) => setError(msg(e)) });
  };

  return (
    <div
      ref={ref}
      className="absolute top-full right-0 z-50 mt-2 max-h-[80vh] w-[min(420px,calc(100vw-2rem))] overflow-y-auto rounded-xl border border-stone-200 bg-surface p-4 text-left shadow-2xl"
      role="dialog"
      aria-label="Publish album"
    >
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-semibold">{album.published ? "Your album is live" : "Publish as a web page"}</h2>
        <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
          <X size={16} />
        </button>
      </div>

      {url && (
        <div className="mb-4 flex items-center gap-2 rounded-lg bg-emerald-50 p-2 pl-3">
          <a href={url} target="_blank" rel="noreferrer" className="min-w-0 flex-1 truncate text-sm font-medium text-emerald-800 hover:underline" data-public-url>
            {url.replace(/^https?:\/\//, "")}
          </a>
          <button type="button" className="btn py-1" onClick={copy}>
            {copied ? <Check size={14} /> : <Copy size={14} />} {copied ? "Copied" : "Copy"}
          </button>
          <a href={url} target="_blank" rel="noreferrer" className="btn py-1" aria-label="Open public page">
            <ExternalLink size={14} />
          </a>
        </div>
      )}

      <div className="space-y-3">
        <SavedField label="Title" value={album.name} maxLength={120} onSave={(name) => name && update.mutate({ name })} />
        <SavedField
          label="Description"
          value={album.description ?? ""}
          placeholder="e.g. Goa · 12 December 2026"
          multiline
          maxLength={500}
          onSave={(description) => update.mutate({ description })}
        />
        <div className="flex items-center gap-3">
          <span className="size-12 shrink-0 overflow-hidden rounded-md bg-stone-100">
            {album.cover_thumb_url ? <img src={album.cover_thumb_url} alt="" className="size-full object-cover" /> : <ImageIcon className="m-3 text-stone-300" size={24} />}
          </span>
          <p className="text-xs text-stone-500">
            <span className="block text-sm font-medium text-stone-700">Cover photo</span>
            {album.cover_media_id ? "Shown as a banner at the top." : "The newest photo is used."} To change it, select a photo and choose
            “Set as cover”.
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={downloads}
            onChange={(e) => {
              const on = e.target.checked;
              setDownloads(on);
              update.mutate({ allow_downloads: on }, { onError: () => setDownloads(!on) });
            }}
            className="size-4 accent-violet-600"
          />
          <Download size={15} className="text-stone-500" /> Let visitors download photos
        </label>
      </div>

      <hr className="my-4 border-stone-100" />

      <label className="label" htmlFor="album-slug">
        Link
      </label>
      <div className={`flex items-center rounded-lg border bg-surface text-sm ${slugInvalid ? "border-red-400" : "border-stone-300"} focus-within:border-stone-900`}>
        <span className="shrink-0 truncate pl-3 text-stone-400" style={{ maxWidth: 220 }}>
          {window.location.host}/@{me.data?.username ?? "you"}/
        </span>
        <input
          id="album-slug"
          className="min-w-0 flex-1 bg-transparent py-2 pr-3 outline-none"
          value={slug}
          maxLength={60}
          onChange={(e) => setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "-").replace(/-{2,}/g, "-"))}
        />
      </div>
      <p className={`mt-1 min-h-4 text-xs ${slugInvalid ? "text-red-600" : "text-stone-500"}`}>
        {slugInvalid ? check.reason : slugChanged ? "The old link will stop working." : ""}
      </p>

      <div className="mt-2">
        <PasswordSection album={album} />
      </div>

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      <div className="mt-4 flex items-center gap-2">
        {album.published && (
          <button type="button" className="btn text-red-600" disabled={unpublish.isPending} onClick={() => unpublish.mutate()}>
            {unpublish.isPending && <Loader2 size={14} className="animate-spin" />} Unpublish
          </button>
        )}
        <div className="flex-1" />
        {(!album.published || slugChanged) && (
          <button type="button" className="btn btn-primary" disabled={publish.isPending || !slug || slugInvalid} onClick={doPublish}>
            {publish.isPending && <Loader2 size={14} className="animate-spin" />}
            {album.published ? "Update link" : "Publish"}
          </button>
        )}
        {album.published && !slugChanged && <span className="text-xs text-stone-500">New photos appear automatically</span>}
      </div>
    </div>
  );
}
