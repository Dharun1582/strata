import { ArrowLeft, FolderMinus, Globe, ImageIcon, Lock, Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useAlbum, useAlbumItems, useAlbumMedia, useDeleteAlbum, useUpdateAlbum } from "../api/hooks";
import { MediaBrowser } from "../components/MediaBrowser";
import { Modal } from "../components/Modal";
import { PageHeader } from "../components/PageHeader";
import { PublishAlbumPanel } from "../components/PublishAlbumPanel";

export function AlbumPage() {
  const { id = "" } = useParams();
  const album = useAlbum(id);
  const media = useAlbumMedia(id);
  const { remove } = useAlbumItems(id);
  const update = useUpdateAlbum(id);
  const del = useDeleteAlbum();
  const navigate = useNavigate();
  const [renaming, setRenaming] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [sharing, setSharing] = useState(false);
  const a = album.data;

  if (album.error) return <p className="p-6 text-sm text-red-600">{album.error.message}</p>;

  return (
    <>
      <PageHeader
        title={
          <span className="flex items-center gap-2">
            <Link to="/albums" className="icon-btn" aria-label="Back to albums">
              <ArrowLeft size={18} />
            </Link>
            {a?.name ?? "…"}
            {a?.published && (
              <span className="flex items-center gap-1 rounded bg-emerald-50 px-1.5 py-0.5 text-xs font-medium text-emerald-700">
                {a.has_password ? <Lock size={12} /> : <Globe size={12} />} Published
              </span>
            )}
          </span>
        }
        subtitle={a?.description?.split("\n")[0] || undefined}
        actions={
          <>
            {a && (
              <div className="relative">
                <button className="btn btn-primary" onClick={() => setSharing((o) => !o)} aria-expanded={sharing}>
                  <Globe size={16} /> {a.published ? "Share" : "Publish"}
                </button>
                {sharing && <PublishAlbumPanel album={a} onClose={() => setSharing(false)} />}
              </div>
            )}
            <button className="icon-btn" onClick={() => setRenaming(a?.name ?? "")} aria-label="Rename">
              <Pencil size={16} />
            </button>
            <button className="icon-btn" onClick={() => setConfirmDelete(true)} aria-label="Delete album">
              <Trash2 size={16} />
            </button>
          </>
        }
      />
      <MediaBrowser
        query={media}
        empty={<p className="py-24 text-center text-sm text-stone-500">This album is empty. Add photos and videos from All Media.</p>}
        selectionActions={(ids, clear) => (
          <>
            {ids.length === 1 && (
              <button className="btn" onClick={() => update.mutate({ cover_media_id: ids[0] }, { onSuccess: clear })}>
                <ImageIcon size={16} /> <span className="hidden sm:inline">Set as cover</span>
              </button>
            )}
            <button className="btn" onClick={() => remove.mutate(ids, { onSuccess: clear })}>
              <FolderMinus size={16} /> <span className="hidden sm:inline">Remove from album</span>
            </button>
          </>
        )}
      />

      {renaming !== null && (
        <Modal title="Rename album" onClose={() => setRenaming(null)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              update.mutate({ name: renaming.trim() }, { onSuccess: () => setRenaming(null) });
            }}
          >
            <input className="input" value={renaming} onChange={(e) => setRenaming(e.target.value)} autoFocus />
            <button className="btn btn-primary mt-3 w-full" disabled={!renaming.trim() || update.isPending}>
              Save
            </button>
          </form>
        </Modal>
      )}

      {confirmDelete && (
        <Modal title="Delete album?" onClose={() => setConfirmDelete(false)}>
          <p className="mb-4 text-sm text-stone-600">The album is removed. Photos stay in your library and bucket.</p>
          <div className="flex justify-end gap-2">
            <button className="btn" onClick={() => setConfirmDelete(false)}>
              Cancel
            </button>
            <button className="btn btn-danger" onClick={() => del.mutate(id, { onSuccess: () => navigate("/albums") })}>
              Delete album
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
