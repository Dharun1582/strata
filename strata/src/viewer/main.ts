/**
 * Public album page: /@username/album-name
 * Plain TypeScript (no framework) so it stays small and fast on phones.
 */
import { VIEWER_CSS } from "./styles";

interface Item {
  id: string;
  kind: "image" | "video" | "other";
  width: number | null;
  height: number | null;
  url: string;
  thumb_url: string | null;
  preview_url: string | null;
  download_url: string | null;
}

interface PublicAlbum {
  id: string;
  title: string;
  description: string | null;
  owner: { username: string; display_name: string | null };
  item_count: number;
  allow_downloads: boolean;
  cover: Item | null;
  items: Item[];
  next_cursor: string | null;
}

const API = (import.meta.env.VITE_API_URL ?? "") + "/api/public/albums";
const app = document.getElementById("app")!;
const style = document.createElement("style");
style.textContent = VIEWER_CSS;
document.head.appendChild(style);

const match = location.pathname.match(/^\/@([a-z0-9_]{3,30})\/([a-z0-9]+(?:-[a-z0-9]+)*)\/?$/i);
const endpoint = match ? `${API}/${encodeURIComponent(match[1].toLowerCase())}/${encodeURIComponent(match[2].toLowerCase())}` : null;

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, className?: string, text?: string) => {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined) n.textContent = text;
  return n;
};

const ICON = {
  lock: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
  play: '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>',
  download: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/></svg>',
};

function message(title: string, body: string) {
  document.title = title;
  const box = el("main", "sv-msg");
  box.append(el("h1", undefined, title), el("p", undefined, body));
  app.replaceChildren(box);
}

// --- password screen ----------------------------------------------------------------

function passwordScreen(title: string, owner: string) {
  document.title = title;
  app.innerHTML = `
    <main class="sv-lock">
      <form class="sv-lock-card" novalidate>
        <div class="sv-lock-icon" aria-hidden="true">${ICON.lock}</div>
        <h1></h1>
        <p class="sv-lock-by"></p>
        <label for="sv-pw">This album is password protected</label>
        <input id="sv-pw" type="password" autocomplete="current-password" required placeholder="Password" />
        <p class="sv-lock-err" role="alert"></p>
        <button type="submit">View album</button>
      </form>
    </main>`;
  app.querySelector("h1")!.textContent = title;
  app.querySelector(".sv-lock-by")!.textContent = `Shared by @${owner}`;
  const form = app.querySelector("form")!;
  const input = app.querySelector<HTMLInputElement>("#sv-pw")!;
  const err = app.querySelector<HTMLElement>(".sv-lock-err")!;
  const button = form.querySelector("button")!;
  input.focus();
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!input.value) return input.focus();
    button.disabled = true;
    err.textContent = "";
    try {
      const res = await fetch(`${endpoint}/unlock`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password: input.value }),
      });
      if (res.status === 204) return void start();
      err.textContent =
        res.status === 429 ? "Too many attempts. Please wait a minute and try again." : res.status === 401 ? "That password isn't right." : "Something went wrong. Please try again.";
      input.select();
    } catch {
      err.textContent = "Couldn't connect. Check your internet and try again.";
    } finally {
      button.disabled = false;
    }
  });
}

// --- album state ----------------------------------------------------------------------

let album: PublicAlbum | null = null;
const items: Item[] = [];
let cursor: string | null = null;
let loading = false;
let grid: HTMLElement;
let sentinel: HTMLElement;

async function fetchPage(after: string | null): Promise<Response> {
  const qs = after ? `?cursor=${encodeURIComponent(after)}` : "";
  return fetch(`${endpoint}${qs}`, { credentials: "include" });
}

async function loadMore() {
  if (loading || !cursor) return;
  loading = true;
  try {
    const res = await fetchPage(cursor);
    if (!res.ok) return;
    const page = (await res.json()) as PublicAlbum;
    cursor = page.next_cursor;
    addTiles(page.items);
  } finally {
    loading = false;
    if (!cursor) sentinel.remove();
  }
}

// --- page -----------------------------------------------------------------------------

function header(a: PublicAlbum) {
  const noun = a.items.some((i) => i.kind === "video") ? ["item", "items"] : ["photo", "photos"];
  const count = `${a.item_count} ${a.item_count === 1 ? noun[0] : noun[1]}`;
  const by = `by @${a.owner.username}`;
  // A video cover (or one still being processed) can only use its poster image.
  const cover = a.cover && (a.cover.kind === "image" || a.cover.thumb_url) ? a.cover : null;
  const hero = el("header", cover ? "sv-hero" : "sv-head");
  if (cover) {
    if (cover.thumb_url) {
      const ph = el("img", "sv-hero-ph");
      ph.src = cover.thumb_url;
      ph.alt = "";
      hero.appendChild(ph);
    }
    const img = el("img", "sv-hero-img");
    img.src = cover.kind === "image" ? (cover.preview_url ?? cover.url) : (cover.preview_url ?? cover.thumb_url!);
    img.alt = "";
    img.decoding = "async";
    img.setAttribute("fetchpriority", "high");
    const shown = () => img.classList.add("sv-loaded");
    if (img.complete) shown();
    else img.addEventListener("load", shown, { once: true });
    hero.appendChild(img);
  }
  const text = el("div", "sv-hero-text");
  text.appendChild(el("h1", undefined, a.title));
  if (a.description) text.appendChild(el("p", "sv-desc", a.description));
  text.appendChild(el("p", "sv-meta", `${count} · ${by}`));
  hero.appendChild(text);
  return hero;
}

// Phones show one photo per row at its own shape, so they get the larger preview.
const SIZES = "(max-width: 640px) 100vw, 300px";

function addTiles(list: Item[]) {
  for (const item of list) {
    const index = items.push(item) - 1;
    const tile = el("button", "sv-tile");
    tile.type = "button";
    tile.setAttribute("aria-label", item.kind === "video" ? `Play video ${index + 1}` : `Open photo ${index + 1}`);
    if (item.width && item.height) tile.style.setProperty("--ar", `${item.width} / ${item.height}`);
    const src = item.thumb_url ?? item.preview_url;
    if (src) {
      const img = el("img");
      if (item.thumb_url && item.preview_url) {
        img.srcset = `${item.thumb_url} 400w, ${item.preview_url} 1600w`;
        img.sizes = SIZES;
      }
      img.src = src;
      img.alt = "";
      img.loading = index < 12 ? "eager" : "lazy";
      img.decoding = "async";
      img.addEventListener("load", () => img.classList.add("sv-loaded"), { once: true });
      tile.appendChild(img);
    } else if (item.kind === "video") {
      // No poster yet: let the browser show the first frame.
      const v = el("video");
      v.src = `${item.url}#t=0.5`;
      v.muted = true;
      v.playsInline = true;
      v.preload = "metadata";
      v.addEventListener("loadeddata", () => v.classList.add("sv-loaded"), { once: true });
      tile.appendChild(v);
    }
    if (item.kind === "video") {
      const badge = el("span", "sv-play");
      badge.innerHTML = ICON.play;
      tile.appendChild(badge);
    }
    tile.addEventListener("click", () => openViewer(index));
    grid.appendChild(tile);
  }
}

// Depth: tiles tilt slightly toward a mouse pointer. Skipped on touch screens and
// for people who prefer reduced motion.
function enableTilt(container: HTMLElement) {
  if (!matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)").matches) return;
  let active: HTMLElement | null = null;
  let frame = 0;
  let px = 0;
  let py = 0;
  const reset = () => {
    active?.style.removeProperty("--rx");
    active?.style.removeProperty("--ry");
    active = null;
  };
  container.addEventListener("pointermove", (e) => {
    const tile = (e.target as HTMLElement).closest<HTMLElement>(".sv-tile");
    if (tile !== active) reset();
    if (!tile || window.innerWidth <= 640) return;
    active = tile;
    px = e.clientX;
    py = e.clientY;
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      if (!active) return;
      const r = active.getBoundingClientRect();
      const x = (px - r.left) / r.width - 0.5;
      const y = (py - r.top) / r.height - 0.5;
      active.style.setProperty("--rx", `${(-y * 8).toFixed(2)}deg`);
      active.style.setProperty("--ry", `${(x * 8).toFixed(2)}deg`);
      active.style.setProperty("--gx", `${((x + 0.5) * 100).toFixed(1)}%`);
      active.style.setProperty("--gy", `${((y + 0.5) * 100).toFixed(1)}%`);
    });
  });
  container.addEventListener("pointerleave", reset);
}

function render(a: PublicAlbum) {
  document.title = a.title;
  const meta = document.querySelector('meta[name="description"]') ?? document.head.appendChild(Object.assign(document.createElement("meta"), { name: "description" }));
  meta.setAttribute("content", a.description ?? `${a.title} — a photo album shared by @${a.owner.username}`);

  const main = el("main", "sv-album");
  main.appendChild(header(a));
  grid = el("section", "sv-grid");
  grid.setAttribute("aria-label", "Photos");
  main.appendChild(grid);
  enableTilt(grid);
  sentinel = el("div", "sv-more");
  main.appendChild(sentinel);
  if (!a.items.length) main.appendChild(el("p", "sv-empty", "No photos here yet."));
  const foot = el("footer", "sv-foot");
  foot.innerHTML = 'Shared with <a href="https://github.com/Dharun1582/strata" target="_blank" rel="noopener noreferrer">Strata</a>';
  main.appendChild(foot);
  app.replaceChildren(main);

  items.length = 0;
  addTiles(a.items);
  cursor = a.next_cursor;
  if (cursor) {
    new IntersectionObserver((entries) => entries[0].isIntersecting && void loadMore(), { rootMargin: "1200px" }).observe(sentinel);
  } else sentinel.remove();
}

// --- full-screen viewer ----------------------------------------------------------------

function openViewer(start: number) {
  let index = start;
  const overlay = el("div", "sv-lb");
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-label", "Photo viewer");
  overlay.innerHTML = `
    <div class="sv-lb-bar">
      <span class="sv-lb-count"></span>
      <a class="sv-lb-dl" aria-label="Download">${ICON.download}<span>Download</span></a>
      <button class="sv-lb-close" aria-label="Close">&times;</button>
    </div>
    <button class="sv-lb-prev" aria-label="Previous">&#8249;</button>
    <button class="sv-lb-next" aria-label="Next">&#8250;</button>
    <div class="sv-lb-stage"></div>`;
  const stage = overlay.querySelector<HTMLElement>(".sv-lb-stage")!;
  const counter = overlay.querySelector<HTMLElement>(".sv-lb-count")!;
  const dl = overlay.querySelector<HTMLAnchorElement>(".sv-lb-dl")!;

  const show = () => {
    const item = items[index];
    counter.textContent = `${index + 1} / ${album?.item_count ?? items.length}`;
    if (item.download_url) {
      dl.href = item.download_url;
      dl.hidden = false;
    } else dl.hidden = true;
    if (item.kind === "video") {
      const v = el("video", "sv-lb-media");
      v.src = item.url;
      v.controls = true;
      v.autoplay = true;
      v.playsInline = true;
      if (item.preview_url || item.thumb_url) v.poster = (item.preview_url ?? item.thumb_url)!;
      stage.replaceChildren(v);
    } else {
      const img = el("img", "sv-lb-media");
      img.alt = "";
      // Show the screen-sized preview at once, then swap in the original.
      img.src = item.preview_url ?? item.url;
      if (item.preview_url) {
        const full = new Image();
        full.onload = () => items[index] === item && (img.src = item.url);
        full.src = item.url;
      }
      stage.replaceChildren(img);
    }
    // Prefetch the next preview so swiping feels instant.
    const next = items[index + 1];
    if (next?.preview_url) new Image().src = next.preview_url;
    if (index >= items.length - 6) void loadMore();
  };
  const go = (d: number) => {
    const n = index + d;
    if (n < 0 || n >= items.length) return;
    index = n;
    show();
  };
  const close = () => {
    overlay.remove();
    document.removeEventListener("keydown", onKey);
    document.body.style.overflow = "";
  };
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Escape") close();
    if (e.key === "ArrowRight") go(1);
    if (e.key === "ArrowLeft") go(-1);
  };
  overlay.addEventListener("click", (e) => {
    const t = e.target as HTMLElement;
    if (t.closest(".sv-lb-prev")) go(-1);
    else if (t.closest(".sv-lb-next")) go(1);
    else if (t.closest(".sv-lb-close") || t === stage) close();
  });
  let touchX: number | null = null;
  overlay.addEventListener("touchstart", (e) => (touchX = e.touches[0].clientX), { passive: true });
  overlay.addEventListener("touchend", (e) => {
    if (touchX === null) return;
    const dx = e.changedTouches[0].clientX - touchX;
    if (Math.abs(dx) > 50) go(dx < 0 ? 1 : -1);
    touchX = null;
  });
  document.addEventListener("keydown", onKey);
  document.body.style.overflow = "hidden";
  document.body.appendChild(overlay);
  show();
  overlay.querySelector<HTMLButtonElement>(".sv-lb-close")!.focus();
}

// --- start ----------------------------------------------------------------------------

async function start() {
  if (!endpoint) return message("Album not found", "Check the link and try again.");
  let res: Response;
  try {
    res = await fetchPage(null);
  } catch {
    return message("Couldn't load this album", "Check your internet connection and try again.");
  }
  if (res.status === 404) return message("Album not found", "This album doesn't exist or is no longer shared.");
  if (res.status === 401) {
    const info = await res.json().catch(() => ({}));
    return passwordScreen(info.title ?? "Protected album", info.owner ?? match![1]);
  }
  if (!res.ok) return message("Couldn't load this album", "Please try again in a moment.");
  album = (await res.json()) as PublicAlbum;
  render(album);
}

// Photo links are signed and expire after an hour. If one fails after the page has
// been open a while, reload once to get fresh links.
const opened = Date.now();
document.addEventListener(
  "error",
  (e) => {
    const t = e.target as HTMLElement;
    if ((t.tagName === "IMG" || t.tagName === "VIDEO") && Date.now() - opened > 30 * 60_000) location.reload();
  },
  true,
);

void start();
