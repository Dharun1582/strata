import type { InfiniteData, UseInfiniteQueryResult } from "@tanstack/react-query";
import { Download, FolderPlus, Loader2, Trash2, X } from "lucide-react";
import { useCallback, useMemo, useRef, useState, type ReactNode } from "react";
import { downloadMedia, useDeleteMedia } from "../api/hooks";
import type { Media, MediaPage } from "../api/types";
import { AddToAlbumModal } from "./AddToAlbumModal";
import { Lightbox } from "./Lightbox";
import { MediaGrid } from "./MediaGrid";
import { Modal } from "./Modal";

interface Props {
  query: UseInfiniteQueryResult<InfiniteData<MediaPage, unknown>>;
  empty: ReactNode;
  /** Extra buttons for the selection bar (e.g. "Remove from album"). */
  selectionActions?: (ids: string[], clear: () => void) => ReactNode;
}

export function MediaBrowser({ query, empty, selectionActions }: Props) {
  const items = useMemo(() => query.data?.pages.flatMap((p) => p.items) ?? [], [query.data]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [open, setOpen] = useState<number | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string[] | null>(null);
  const [albumFor, setAlbumFor] = useState<string[] | null>(null);
  const lastToggled = useRef<number | null>(null);
  const del = useDeleteMedia();

  const clear = useCallback(() => setSelected(new Set()), []);

  const toggle = (id: string, range: boolean) => {
    const idx = items.findIndex((m) => m.id === id);
    setSelected((prev) => {
      const next = new Set(prev);
      if (range && lastToggled.current !== null) {
        const [a, b] = [lastToggled.current, idx].sort((x, y) => x - y);
        items.slice(a, b + 1).forEach((m) => next.add(m.id));
      } else if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
    lastToggled.current = idx;
  };

  const { hasNextPage, isFetchingNextPage, fetchNextPage } = query;
  const loadMore = useCallback(() => {
    if (hasNextPage && !isFetchingNextPage) fetchNextPage();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage]);

  const doDelete = (ids: string[]) =>
    del.mutate(ids, {
      onSuccess: () => {
        setConfirmDelete(null);
        clear();
        if (open !== null) {
          const remaining = items.length - ids.length;
          setOpen(remaining <= 0 ? null : Math.min(open, remaining - 1));
        }
      },
    });

  if (query.isPending)
    return (
      <div className="flex justify-center py-20">
        <Loader2 className="animate-spin text-stone-400" />
      </div>
    );
  if (query.error) return <p className="p-6 text-sm text-red-600">{query.error.message}</p>;
  if (!items.length) return <>{empty}</>;

  const ids = [...selected];

  return (
    <>
      {selected.size > 0 && (
        <div className="sticky top-0 z-30 flex items-center gap-2 border-b border-stone-200 bg-surface px-4 py-2 md:px-6">
          <button className="icon-btn" onClick={clear} aria-label="Clear selection">
            <X size={18} />
          </button>
          <span className="flex-1 text-sm font-medium">{selected.size} selected</span>
          {selectionActions?.(ids, clear)}
          <button className="btn" onClick={() => setAlbumFor(ids)}>
            <FolderPlus size={16} /> <span className="hidden sm:inline">Add to album</span>
          </button>
          {selected.size === 1 && (
            <button className="btn" onClick={() => downloadMedia(ids[0])}>
              <Download size={16} /> <span className="hidden sm:inline">Download</span>
            </button>
          )}
          <button className="btn" onClick={() => setConfirmDelete(ids)}>
            <Trash2 size={16} /> <span className="hidden sm:inline">Delete</span>
          </button>
        </div>
      )}

      <MediaGrid
        items={items}
        selected={selected}
        onToggle={toggle}
        onOpen={setOpen}
        hasMore={!!hasNextPage}
        loadingMore={isFetchingNextPage}
        onLoadMore={loadMore}
      />

      {open !== null && (
        <Lightbox
          items={items}
          index={open}
          onIndex={(i) => {
            setOpen(i);
            if (i >= items.length - 5) loadMore();
          }}
          onClose={() => setOpen(null)}
          onDelete={(m: Media) => setConfirmDelete([m.id])}
        />
      )}

      {confirmDelete && (
        <Modal title="Delete from your bucket?" onClose={() => setConfirmDelete(null)}>
          <p className="mb-4 text-sm text-stone-600">
            {confirmDelete.length === 1 ? "This file" : `These ${confirmDelete.length} files`} will be permanently
            deleted from your storage. This can't be undone.
          </p>
          {del.error && <p className="mb-3 text-sm text-red-600">{del.error.message}</p>}
          <div className="flex justify-end gap-2">
            <button className="btn" onClick={() => setConfirmDelete(null)}>
              Cancel
            </button>
            <button className="btn btn-danger" disabled={del.isPending} onClick={() => doDelete(confirmDelete)}>
              {del.isPending && <Loader2 size={16} className="animate-spin" />} Delete
            </button>
          </div>
        </Modal>
      )}

      {albumFor && (
        <AddToAlbumModal
          ids={albumFor}
          onClose={() => setAlbumFor(null)}
          onDone={() => {
            setAlbumFor(null);
            clear();
          }}
        />
      )}
    </>
  );
}
