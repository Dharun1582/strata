import { FolderPlus, Loader2 } from "lucide-react";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { addToAlbum, keys, useAlbums, useCreateAlbum } from "../api/hooks";
import { Modal } from "./Modal";

export function AddToAlbumModal({ ids, onClose, onDone }: { ids: string[]; onClose: () => void; onDone: () => void }) {
  const albums = useAlbums();
  const create = useCreateAlbum();
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [busy, setBusy] = useState<string | null>(null);

  const addTo = async (albumId: string) => {
    setBusy(albumId);
    try {
      await addToAlbum(albumId, ids);
      await qc.invalidateQueries({ queryKey: keys.albums });
      qc.invalidateQueries({ queryKey: keys.albumMedia(albumId) });
      onDone();
    } finally {
      setBusy(null);
    }
  };

  return (
    <Modal title={`Add ${ids.length} item${ids.length > 1 ? "s" : ""} to album`} onClose={onClose}>
      <form
        className="mb-4 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim()) create.mutate({ name: name.trim(), media_ids: ids }, { onSuccess: onDone });
        }}
      >
        <input className="input" placeholder="New album name" value={name} onChange={(e) => setName(e.target.value)} />
        <button className="btn btn-primary" disabled={!name.trim() || create.isPending}>
          <FolderPlus size={16} />
        </button>
      </form>
      <ul className="max-h-72 space-y-1 overflow-y-auto">
        {albums.data?.map((a) => (
          <li key={a.id}>
            <button
              onClick={() => addTo(a.id)}
              disabled={busy !== null}
              className="flex w-full items-center gap-3 rounded-lg p-1.5 text-left text-sm hover:bg-stone-100"
            >
              <span className="size-10 shrink-0 overflow-hidden rounded bg-stone-200">
                {a.cover_thumb_url && <img src={a.cover_thumb_url} alt="" className="size-full object-cover" />}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium">{a.name}</span>
                <span className="text-xs text-stone-500">{a.item_count} items</span>
              </span>
              {busy === a.id && <Loader2 size={16} className="animate-spin" />}
            </button>
          </li>
        ))}
        {albums.data?.length === 0 && <p className="text-sm text-stone-500">No albums yet — create one above.</p>}
      </ul>
    </Modal>
  );
}
