import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";
import { api } from "../api/client";
import { keys } from "../api/hooks";
import type { UploadTicket } from "../api/types";

export interface UploadJob {
  id: string;
  file: File;
  progress: number; // 0..1
  state: "queued" | "uploading" | "done" | "error";
  error?: string;
}

interface UploadContextValue {
  jobs: UploadJob[];
  addFiles: (files: FileList | File[]) => void;
  clearFinished: () => void;
}

const UploadContext = createContext<UploadContextValue | null>(null);
const CONCURRENCY = 3;
const ACCEPTED = /^(image|video)\//;

/** Uploads go straight from the browser to the user's bucket via presigned URLs. */
function putFile(ticket: UploadTicket, file: File, onProgress: (p: number) => void) {
  return new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(ticket.method, ticket.upload_url);
    Object.entries(ticket.headers).forEach(([k, v]) => xhr.setRequestHeader(k, v));
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () =>
      xhr.status >= 200 && xhr.status < 300
        ? resolve()
        : reject(new Error(`Bucket rejected the upload (${xhr.status})`));
    xhr.onerror = () =>
      reject(new Error("Couldn't reach your bucket — check its CORS settings"));
    xhr.send(file);
  });
}

export function UploadProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const [jobs, setJobs] = useState<UploadJob[]>([]);
  const queue = useRef<UploadJob[]>([]);
  const active = useRef(0);

  const update = useCallback((id: string, patch: Partial<UploadJob>) => {
    setJobs((js) => js.map((j) => (j.id === id ? { ...j, ...patch } : j)));
  }, []);

  const pump = useCallback(() => {
    while (active.current < CONCURRENCY && queue.current.length) {
      const job = queue.current.shift()!;
      active.current++;
      (async () => {
        try {
          update(job.id, { state: "uploading" });
          const ticket = await api<UploadTicket>("/media/uploads", {
            method: "POST",
            body: { filename: job.file.name, content_type: job.file.type || null, size_bytes: job.file.size },
          });
          await putFile(ticket, job.file, (p) => update(job.id, { progress: p }));
          await api(`/media/${ticket.media_id}/complete`, { method: "POST" });
          update(job.id, { state: "done", progress: 1 });
          qc.invalidateQueries({ queryKey: keys.media });
        } catch (e) {
          update(job.id, { state: "error", error: e instanceof Error ? e.message : "Upload failed" });
        } finally {
          active.current--;
          pump();
        }
      })();
    }
  }, [qc, update]);

  const addFiles = useCallback(
    (files: FileList | File[]) => {
      const fresh = Array.from(files)
        .filter((f) => ACCEPTED.test(f.type) || /\.(heic|heif)$/i.test(f.name))
        .map<UploadJob>((file) => ({ id: crypto.randomUUID(), file, progress: 0, state: "queued" }));
      if (!fresh.length) return;
      setJobs((js) => [...js, ...fresh]);
      queue.current.push(...fresh);
      pump();
    },
    [pump],
  );

  const clearFinished = useCallback(
    () => setJobs((js) => js.filter((j) => j.state === "queued" || j.state === "uploading")),
    [],
  );

  return <UploadContext.Provider value={{ jobs, addFiles, clearFinished }}>{children}</UploadContext.Provider>;
}

export function useUploads() {
  const ctx = useContext(UploadContext);
  if (!ctx) throw new Error("useUploads must be used inside UploadProvider");
  return ctx;
}
