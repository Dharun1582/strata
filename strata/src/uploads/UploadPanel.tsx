import { CheckCircle2, Loader2, X, XCircle } from "lucide-react";
import { useUploads } from "./UploadProvider";

export function UploadPanel() {
  const { jobs, clearFinished } = useUploads();
  if (!jobs.length) return null;

  const busy = jobs.filter((j) => j.state === "queued" || j.state === "uploading").length;
  const failed = jobs.filter((j) => j.state === "error").length;

  return (
    <div className="fixed right-4 bottom-4 z-40 w-80 overflow-hidden rounded-xl border border-stone-200 bg-surface shadow-lg">
      <div className="flex items-center justify-between border-b border-stone-100 px-4 py-2.5">
        <p className="text-sm font-medium">
          {busy ? `Uploading ${busy} of ${jobs.length}` : failed ? `${failed} failed` : "Uploads complete"}
        </p>
        {!busy && (
          <button onClick={clearFinished} className="icon-btn" aria-label="Close">
            <X size={16} />
          </button>
        )}
      </div>
      <ul className="max-h-64 overflow-y-auto">
        {jobs.map((j) => (
          <li key={j.id} className="flex items-center gap-3 px-4 py-2 text-sm">
            <span className="min-w-0 flex-1">
              <span className="block truncate">{j.file.name}</span>
              {j.state === "error" ? (
                <span className="block truncate text-xs text-red-600">{j.error}</span>
              ) : (
                j.state !== "done" && (
                  <span className="mt-1 block h-1 overflow-hidden rounded bg-stone-100">
                    <span
                      className="block h-full bg-stone-800 transition-[width]"
                      style={{ width: `${Math.round(j.progress * 100)}%` }}
                    />
                  </span>
                )
              )}
            </span>
            {j.state === "done" && <CheckCircle2 size={16} className="text-emerald-600" />}
            {j.state === "error" && <XCircle size={16} className="text-red-600" />}
            {(j.state === "uploading" || j.state === "queued") && (
              <Loader2 size={16} className="animate-spin text-stone-400" />
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
