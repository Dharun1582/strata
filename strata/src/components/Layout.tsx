import { FolderHeart, Images, LogOut, Settings, Upload } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { NavLink, Outlet } from "react-router";
import { useLogout, useMe } from "../api/hooks";
import { UploadPanel } from "../uploads/UploadPanel";
import { useUploads } from "../uploads/UploadProvider";
import { Logo } from "./Logo";

const nav: { to: string; label: string; icon: typeof Images; end?: boolean; badge?: string }[] = [
  { to: "/", label: "All Media", icon: Images, end: true },
  { to: "/albums", label: "Albums", icon: FolderHeart },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function UploadButton({ className = "btn btn-primary" }: { className?: string }) {
  const { addFiles } = useUploads();
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <button className={className} onClick={() => input.current?.click()}>
        <Upload size={16} /> Upload
      </button>
      <input
        ref={input}
        type="file"
        multiple
        accept="image/*,video/*,.heic,.heif"
        className="hidden"
        onChange={(e) => {
          if (e.target.files) addFiles(e.target.files);
          e.target.value = "";
        }}
      />
    </>
  );
}

export function Layout() {
  const me = useMe();
  const logout = useLogout();
  const { addFiles } = useUploads();
  const [dragging, setDragging] = useState(false);

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files.length) addFiles(e.dataTransfer.files);
  };

  return (
    <div
      className="flex h-full flex-col md:flex-row"
      onDragOver={(e) => {
        if (e.dataTransfer.types.includes("Files")) {
          e.preventDefault();
          setDragging(true);
        }
      }}
      onDragLeave={(e) => e.currentTarget === e.target && setDragging(false)}
      onDrop={onDrop}
    >
      <aside className="flex shrink-0 items-center gap-1 border-b border-stone-200 bg-surface px-3 py-2 md:w-56 md:flex-col md:items-stretch md:border-r md:border-b-0 md:px-3 md:py-4">
        <div className="mr-2 px-2 md:mr-0 md:mb-6">
          <Logo />
        </div>
        <nav className="flex flex-1 gap-1 md:flex-col">
          {nav.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm transition ${
                  isActive ? "bg-stone-100 font-medium text-stone-900" : "text-stone-600 hover:bg-stone-50"
                }`
              }
            >
              <Icon size={18} />
              <span className="hidden sm:inline">{label}</span>
              {badge && (
                <span className="ml-auto hidden rounded bg-stone-200 px-1.5 py-0.5 text-[10px] font-medium uppercase text-stone-600 md:inline">
                  {badge}
                </span>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="flex items-center gap-2 md:border-t md:border-stone-100 md:px-1 md:pt-3">
          {me.data?.avatar_url ? (
            <img src={me.data.avatar_url} alt="" className="size-7 rounded-full" referrerPolicy="no-referrer" />
          ) : (
            <span className="flex size-7 items-center justify-center rounded-full bg-stone-200 text-xs font-medium">
              {me.data?.username?.[0]?.toUpperCase()}
            </span>
          )}
          <span className="hidden min-w-0 flex-1 truncate text-sm md:block">@{me.data?.username}</span>
          <button className="icon-btn" onClick={() => logout.mutate()} aria-label="Sign out" title="Sign out">
            <LogOut size={16} />
          </button>
        </div>
      </aside>

      <main className="min-w-0 flex-1 overflow-y-auto">
        <Outlet />
      </main>

      {dragging && (
        <div className="pointer-events-none fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
          <div className="rounded-2xl bg-surface px-8 py-6 text-center shadow-xl">
            <Upload className="mx-auto mb-2" />
            <p className="font-medium">Drop to upload</p>
          </div>
        </div>
      )}
      <UploadPanel />
    </div>
  );
}
