import { FolderHeart, Globe, Loader2, Lock, Plus } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { useAlbums, useCreateAlbum } from "../api/hooks";
import { Modal } from "../components/Modal";
import { PageHeader } from "../components/PageHeader";

export function AlbumsPage() {
  const albums = useAlbums();
  const create = useCreateAlbum();
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");

  return (
    <>
      <PageHeader
        title="Albums"
        actions={
          <button className="btn btn-primary" onClick={() => setCreating(true)}>
            <Plus size={16} /> New album
          </button>
        }
      />
      <div className="p-4 md:p-6">
        {albums.isPending ? (
          <Loader2 className="mx-auto animate-spin text-stone-400" />
        ) : albums.isError ? (
          <p className="text-sm text-red-600">{albums.error.message}</p>
        ) : albums.data.length === 0 ? (
          <div className="py-24 text-center">
            <FolderHeart className="mx-auto mb-4 text-stone-400" size={40} />
            <h2 className="text-lg font-semibold">No albums yet</h2>
            <p className="mt-1 text-sm text-stone-600">Select photos and choose "Add to album", or create one here.</p>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
            {albums.data.map((a) => (
              <Link key={a.id} to={`/albums/${a.id}`} className="group">
                <div className="aspect-square overflow-hidden rounded-xl bg-stone-200">
                  {a.cover_thumb_url ? (
                    <img src={a.cover_thumb_url} alt="" className="size-full object-cover transition group-hover:scale-105" />
                  ) : (
                    <div className="flex size-full items-center justify-center text-stone-400">
                      <FolderHeart />
                    </div>
                  )}
                </div>
                <p className="mt-2 truncate text-sm font-medium">{a.name}</p>
                <p className="flex items-center gap-1.5 text-xs text-stone-500">
                  {a.item_count} items
                  {a.published && (
                    <span className="flex items-center gap-1 rounded bg-emerald-50 px-1.5 py-0.5 font-medium text-emerald-700">
                      {a.has_password ? <Lock size={11} aria-label="Password protected" /> : <Globe size={11} />} Published
                    </span>
                  )}
                </p>
              </Link>
            ))}
          </div>
        )}
      </div>

      {creating && (
        <Modal title="New album" onClose={() => setCreating(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              create.mutate({ name: name.trim() }, { onSuccess: (a) => navigate(`/albums/${a.id}`) });
            }}
          >
            <input className="input" placeholder="Album name" value={name} onChange={(e) => setName(e.target.value)} autoFocus />
            <button className="btn btn-primary mt-3 w-full" disabled={!name.trim() || create.isPending}>
              Create
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
