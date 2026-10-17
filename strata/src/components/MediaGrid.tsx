import { Check, ImageOff, Loader2, Play } from "lucide-react";
import { type CSSProperties, useEffect, useMemo, useRef } from "react";
import type { Media } from "../api/types";
import { browserRenderable, dayKey, formatDay } from "../lib/format";

// Phones show one item per row at full width, so they get the larger preview.
const SIZES = "(max-width: 639px) 100vw, 200px";

function Thumb({ media }: { media: Media }) {
  const src = media.thumb_url ?? (media.kind === "image" && browserRenderable(media.content_type) ? media.url : null);
  if (src) {
    const srcSet = media.thumb_url && media.preview_url ? `${media.thumb_url} 400w, ${media.preview_url} 1600w` : undefined;
    return (
      <img
        src={src}
        srcSet={srcSet}
        sizes={srcSet ? SIZES : undefined}
        alt={media.filename}
        loading="lazy"
        decoding="async"
        className="size-full object-cover"
      />
    );
  }
  if (media.kind === "video" && media.derivative_status !== "pending") {
    // No poster (e.g. ffmpeg unavailable): let the browser show an early frame.
    return <video src={`${media.url}#t=0.5`} muted playsInline preload="metadata" className="size-full object-cover" />;
  }
  return (
    <div className="flex size-full flex-col items-center justify-center gap-1 bg-stone-200 p-2 text-stone-500">
      {media.derivative_status === "pending" ? <Loader2 size={18} className="animate-spin" /> : <ImageOff size={18} />}
      <span className="w-full truncate text-center text-[11px]">{media.filename}</span>
    </div>
  );
}

interface Props {
  items: Media[];
  selected: Set<string>;
  onToggle: (id: string, range: boolean) => void;
  onOpen: (index: number) => void;
  hasMore: boolean;
  loadingMore: boolean;
  onLoadMore: () => void;
}

export function MediaGrid({ items, selected, onToggle, onOpen, hasMore, loadingMore, onLoadMore }: Props) {
  const sentinel = useRef<HTMLDivElement>(null);
  const selecting = selected.size > 0;

  const groups = useMemo(() => {
    const out: { key: string; label: string; items: { m: Media; index: number }[] }[] = [];
    items.forEach((m, index) => {
      const key = dayKey(m.sort_at);
      if (out.at(-1)?.key !== key) out.push({ key, label: formatDay(m.sort_at), items: [] });
      out.at(-1)!.items.push({ m, index });
    });
    return out;
  }, [items]);

  useEffect(() => {
    const el = sentinel.current;
    if (!el || !hasMore) return;
    const io = new IntersectionObserver((entries) => entries[0].isIntersecting && onLoadMore(), {
      rootMargin: "800px",
    });
    io.observe(el);
    return () => io.disconnect();
  }, [hasMore, onLoadMore]);

  return (
    <div className="space-y-6 px-3 py-4 sm:px-4 md:px-6">
      {groups.map((g) => (
        <section key={g.key}>
          <h2 className="mb-2 text-sm font-medium text-stone-600">{g.label}</h2>
          <div className="grid grid-cols-1 gap-y-5 sm:grid-cols-4 sm:gap-x-1.5 sm:gap-y-3 md:grid-cols-5 lg:grid-cols-6 xl:grid-cols-8">
            {g.items.map(({ m, index }) => {
              const isSelected = selected.has(m.id);
              return (
                <figure key={m.id} className="min-w-0">
                <div
                  style={m.width && m.height ? ({ "--ar": `${m.width} / ${m.height}` } as CSSProperties) : undefined}
                  className={`group relative aspect-(--ar,1) max-h-[85vh] w-full cursor-pointer overflow-hidden rounded-xl bg-stone-200 shadow-sm sm:aspect-square sm:max-h-none sm:rounded-md sm:shadow-none ${
                    isSelected ? "ring-3 ring-stone-900 ring-offset-1 ring-offset-stone-50" : ""
                  }`}
                  onClick={(e) => (selecting ? onToggle(m.id, e.shiftKey) : onOpen(index))}
                >
                  <div className={`size-full transition ${isSelected ? "scale-90 rounded" : ""}`}>
                    <Thumb media={m} />
                  </div>
                  {m.kind === "video" && (
                    <span className="absolute right-2 bottom-2 rounded-full bg-black/60 p-1.5 text-white sm:right-1.5 sm:bottom-1.5 sm:p-1">
                      <Play size={10} fill="currentColor" />
                    </span>
                  )}
                  <button
                    aria-label={isSelected ? "Deselect" : "Select"}
                    onClick={(e) => {
                      e.stopPropagation();
                      onToggle(m.id, e.shiftKey);
                    }}
                    className={`absolute top-2 left-2 flex size-6 sm:top-1.5 sm:left-1.5 sm:size-5 items-center justify-center rounded-full border-2 transition ${
                      isSelected
                        ? "border-stone-900 bg-stone-900 text-stone-50"
                        : `border-white bg-black/20 text-transparent ${selecting ? "" : "opacity-0 group-hover:opacity-100 [@media(hover:none)]:opacity-100"}`
                    }`}
                  >
                    <Check size={12} strokeWidth={3} />
                  </button>
                </div>
                <figcaption className="mt-1.5 truncate px-0.5 text-sm sm:mt-1 sm:text-xs text-stone-600" title={m.filename}>
                  {m.filename}
                </figcaption>
                </figure>
              );
            })}
          </div>
        </section>
      ))}
      <div ref={sentinel} className="flex justify-center py-4">
        {loadingMore && <Loader2 className="animate-spin text-stone-400" />}
      </div>
    </div>
  );
}
