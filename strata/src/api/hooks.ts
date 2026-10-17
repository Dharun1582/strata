import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type InfiniteData,
} from "@tanstack/react-query";
import { api, ApiError } from "./client";
import type { Album, Me, MediaPage, S3ConnectInput, SlugCheck, StorageBackendOption, StorageInfo } from "./types";

export const keys = {
  me: ["me"] as const,
  storage: ["storage"] as const,
  media: ["media"] as const,
  albums: ["albums"] as const,
  album: (id: string) => ["albums", id] as const,
  albumMedia: (id: string) => ["media", "album", id] as const,
};

// --- account -------------------------------------------------------------------

export function useMe() {
  return useQuery({
    queryKey: keys.me,
    queryFn: () => api<Me>("/me"),
    retry: (count, err) => !(err instanceof ApiError && err.status === 401) && count < 2,
    staleTime: 60_000,
  });
}

export function useSetUsername() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (username: string) => api<Me>("/me/username", { method: "PUT", body: { username } }),
    onSuccess: (me) => qc.setQueryData(keys.me, me),
  });
}

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/auth/logout", { method: "POST" }),
    onSuccess: () => {
      qc.clear();
      window.location.assign("/login");
    },
  });
}

// --- storage -------------------------------------------------------------------

export function useStorage(enabled = true) {
  return useQuery({ queryKey: keys.storage, queryFn: () => api<StorageInfo>("/storage"), enabled });
}

export function useStorageBackends() {
  return useQuery({
    queryKey: [...keys.storage, "backends"],
    queryFn: () => api<StorageBackendOption[]>("/storage/backends"),
    staleTime: Infinity,
  });
}

export function useConnectS3() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: S3ConnectInput) =>
      api<StorageInfo>("/storage/s3", { method: "PUT", body: input }),
    onSuccess: (info) => {
      qc.setQueryData(keys.storage, info);
      qc.invalidateQueries({ queryKey: keys.me });
      qc.invalidateQueries({ queryKey: keys.media });
      qc.invalidateQueries({ queryKey: keys.albums });
    },
  });
}

export function useDisconnectStorage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/storage", { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries(),
  });
}

// --- media ---------------------------------------------------------------------

const hasPending = (data: InfiniteData<MediaPage> | undefined) =>
  !!data?.pages.some((p) => p.items.some((m) => m.derivative_status === "pending"));

function useMediaPages(queryKey: readonly unknown[], path: string) {
  return useInfiniteQuery({
    queryKey,
    initialPageParam: null as string | null,
    queryFn: ({ pageParam, signal }) => {
      const qs = new URLSearchParams({ limit: "90" });
      if (pageParam) qs.set("cursor", pageParam);
      return api<MediaPage>(`${path}?${qs}`, { signal });
    },
    getNextPageParam: (last) => last.next_cursor,
    // Thumbnails are generated in the background; poll until they're ready.
    refetchInterval: (q) => (hasPending(q.state.data) ? 4000 : false),
    // Presigned URLs expire after an hour; refresh well before that.
    staleTime: 10 * 60_000,
  });
}

export const useMedia = () => useMediaPages(keys.media, "/media");
export const useAlbumMedia = (id: string) => useMediaPages(keys.albumMedia(id), `/albums/${id}/media`);

export function useDeleteMedia() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (ids: string[]) => api<{ count: number }>("/media/delete", { method: "POST", body: { ids } }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: keys.media });
      qc.invalidateQueries({ queryKey: keys.albums });
    },
  });
}

export function useImportExisting() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<{ count: number }>("/media/sync", { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.media }),
  });
}

export async function downloadMedia(id: string) {
  const { url } = await api<{ url: string }>(`/media/${id}/download`);
  window.location.assign(url);
}

// --- albums --------------------------------------------------------------------

export function useAlbums() {
  return useQuery({ queryKey: keys.albums, queryFn: () => api<Album[]>("/albums") });
}

export function useAlbum(id: string) {
  return useQuery({ queryKey: keys.album(id), queryFn: () => api<Album>(`/albums/${id}`) });
}

export function useCreateAlbum() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { name: string; media_ids?: string[] }) =>
      api<Album>("/albums", { method: "POST", body: input }),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.albums }),
  });
}

export type AlbumPatch = Partial<Pick<Album, "name" | "description" | "cover_media_id" | "allow_downloads">>;

/** Keeps the album's cached copy in sync after any change. */
function useAlbumWrite<T>(id: string, fn: (input: T) => Promise<Album>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (album) => {
      qc.setQueryData(keys.album(id), album);
      qc.invalidateQueries({ queryKey: keys.albums, exact: true });
    },
  });
}

export const useUpdateAlbum = (id: string) =>
  useAlbumWrite(id, (patch: AlbumPatch) => api<Album>(`/albums/${id}`, { method: "PATCH", body: patch }));
export const usePublishAlbum = (id: string) =>
  useAlbumWrite(id, (slug: string) => api<Album>(`/albums/${id}/publish`, { method: "POST", body: { slug } }));
export const useUnpublishAlbum = (id: string) =>
  useAlbumWrite(id, () => api<Album>(`/albums/${id}/unpublish`, { method: "POST" }));
export const useAlbumPassword = (id: string) =>
  useAlbumWrite(id, (password: string | null) => api<Album>(`/albums/${id}/password`, { method: "PUT", body: { password } }));

export const checkAlbumSlug = (id: string, slug: string, signal?: AbortSignal) =>
  api<SlugCheck>(`/albums/${id}/slug-available?slug=${encodeURIComponent(slug)}`, { signal });

export function useDeleteAlbum() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/albums/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.albums }),
  });
}

export function useAlbumItems(id: string) {
  const qc = useQueryClient();
  const done = () => {
    qc.invalidateQueries({ queryKey: keys.albums });
    qc.invalidateQueries({ queryKey: keys.albumMedia(id) });
  };
  const add = useMutation({
    mutationFn: (ids: string[]) => api<void>(`/albums/${id}/items`, { method: "POST", body: { ids } }),
    onSuccess: done,
  });
  const remove = useMutation({
    mutationFn: (ids: string[]) =>
      api<void>(`/albums/${id}/items/remove`, { method: "POST", body: { ids } }),
    onSuccess: done,
  });
  return { add, remove };
}

export async function addToAlbum(albumId: string, ids: string[]) {
  await api<void>(`/albums/${albumId}/items`, { method: "POST", body: { ids } });
}
