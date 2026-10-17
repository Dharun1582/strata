export type StorageBackend = "s3";

export interface Me {
  id: string;
  email: string;
  username: string | null;
  display_name: string | null;
  avatar_url: string | null;
  storage_backend: StorageBackend | null;
  needs_onboarding: boolean;
  suggested_username: string | null;
}

export interface UsernameAvailability {
  username: string;
  available: boolean;
  reason: string | null;
}

export interface StorageBackendOption {
  id: StorageBackend;
  name: string;
  description: string;
}

export interface StorageInfo {
  connected: boolean;
  backend: StorageBackend | null;
  details: {
    bucket?: string;
    region?: string;
    endpoint_url?: string | null;
    force_path_style?: boolean;
    access_key_hint?: string;
    connected_at?: string | null;
  };
  available_backends: StorageBackend[];
  cors_configured?: boolean;
}

export interface S3ConnectInput {
  bucket: string;
  access_key_id: string;
  secret_access_key: string;
  region: string;
  endpoint_url: string | null;
  force_path_style: boolean;
}

export type MediaKind = "image" | "video" | "other";
export type DerivativeStatus = "pending" | "ready" | "failed" | "unsupported";

export interface Media {
  id: string;
  filename: string;
  content_type: string;
  kind: MediaKind;
  size_bytes: number;
  width: number | null;
  height: number | null;
  taken_at: string | null;
  sort_at: string;
  created_at: string;
  derivative_status: DerivativeStatus;
  url: string;
  thumb_url: string | null;
  preview_url: string | null;
}

export interface MediaPage {
  items: Media[];
  next_cursor: string | null;
}

export interface UploadTicket {
  media_id: string;
  upload_url: string;
  method: string;
  headers: Record<string, string>;
}

export interface Album {
  id: string;
  name: string;
  description: string | null;
  item_count: number;
  cover_media_id: string | null;
  cover_thumb_url: string | null;
  created_at: string;
  published: boolean;
  slug: string | null;
  suggested_slug: string;
  /** e.g. "/@dharun/riya-wedding" when published */
  public_path: string | null;
  has_password: boolean;
  allow_downloads: boolean;
}

export interface SlugCheck {
  slug: string;
  available: boolean;
  reason: string | null;
}
