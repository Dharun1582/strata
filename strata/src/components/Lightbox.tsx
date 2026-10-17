import { ChevronLeft, ChevronRight, Download, Info, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { downloadMedia } from "../api/hooks";
import type { Media } from "../api/types";
import { browserRenderable, formatBytes, formatDateTime } from "../lib/format";

interface Props {
  items: Media[];
  index: number;
  onIndex: (i: number) => void;
  onClose: () => void;
  onDelete: (m: Media) => void;
}

export function Lightbox({ items, index, onIndex, onClose, onDelete }: Props) {
  const media = items[index];
  const [showInfo, setShowInfo] = useState(false);
  const touchX = useRef<number | null>(null);
  const prev = index > 0 ? () => onIndex(index - 1) : undefined;
  const next = index < items.length - 1 ? () => onIndex(index + 1) : undefined;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowLeft") prev?.();
      if (e.key === "ArrowRight") next?.();
      if (e.key === "i") setShowInfo((s) => !s);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  if (!media) return null;
  const imageSrc =
    media.preview_url ?? (browserRenderable(media.content_type) ? media.url : media.thumb_url);

  return (
    <div className="fixed inset-0 z-50 flex flex-col bg-black text-white md:flex-row">
      <div
        className="relative flex min-h-0 flex-1 items-center justify-center pt-14 pb-2 md:py-0"
        onTouchStart={(e) => (touchX.current = e.touches[0].clientX)}
        onTouchEnd={(e) => {
          if (touchX.current === null) return;
          const dx = e.changedTouches[0].clientX - touchX.current;
          touchX.current = null;
          if (Math.abs(dx) > 50) (dx < 0 ? next : prev)?.();
        }}
      >
        <div className="absolute inset-x-0 top-0 z-10 flex items-center gap-1 bg-gradient-to-b from-black/70 to-transparent p-3">
          <button className="icon-btn text-white hover:bg-white/10 hover:text-white" onClick={onClose} aria-label="Close">
            <X size={20} />
          </button>
          <span className="min-w-0 flex-1 truncate px-2 text-sm font-medium text-white" title={media.filename}>
            {media.filename}
          </span>
          <button className="icon-btn text-white hover:bg-white/10 hover:text-white" onClick={() => setShowInfo((s) => !s)} aria-label="Info">
            <Info size={18} />
          </button>
          <button className="icon-btn text-white hover:bg-white/10 hover:text-white" onClick={() => downloadMedia(media.id)} aria-label="Download">
            <Download size={18} />
          </button>
          <button className="icon-btn text-white hover:bg-white/10 hover:text-white" onClick={() => onDelete(media)} aria-label="Delete">
            <Trash2 size={18} />
          </button>
        </div>

        {media.kind === "video" ? (
          <video key={media.id} src={media.url} poster={media.thumb_url ?? undefined} controls autoPlay playsInline className="max-h-full max-w-full" />
        ) : imageSrc ? (
          <img key={media.id} src={imageSrc} alt={media.filename} className="max-h-full max-w-full object-contain" />
        ) : (
          <p className="text-sm text-white/70">Preview not available yet — download to view.</p>
        )}

        {prev && (
          <button onClick={prev} className="absolute left-3 hidden rounded-full bg-white/10 p-2 hover:bg-white/20 sm:block" aria-label="Previous">
            <ChevronLeft />
          </button>
        )}
        {next && (
          <button onClick={next} className="absolute right-3 hidden rounded-full bg-white/10 p-2 hover:bg-white/20 sm:block" aria-label="Next">
            <ChevronRight />
          </button>
        )}
      </div>

      {showInfo && (
        <aside className="max-h-[40vh] shrink-0 space-y-4 overflow-y-auto border-t border-white/10 bg-[#0c0a09] p-5 text-sm md:max-h-none md:w-72 md:border-t-0 md:border-l">
          <h3 className="font-medium">Details</h3>
          <dl className="space-y-3 text-white/80">
            <Row label="Name" value={media.filename} />
            <Row label={media.taken_at ? "Taken" : "Added"} value={formatDateTime(media.taken_at ?? media.created_at)} />
            {media.width && media.height && <Row label="Dimensions" value={`${media.width} × ${media.height}`} />}
            <Row label="Size" value={formatBytes(media.size_bytes)} />
            <Row label="Type" value={media.content_type} />
          </dl>
        </aside>
      )}
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-white/50">{label}</dt>
      <dd className="break-words">{value}</dd>
    </div>
  );
}
