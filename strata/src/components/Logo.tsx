export function Logo({ size = "text-lg" }: { size?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-semibold tracking-tight ${size}`}>
      <svg viewBox="0 0 32 32" className="size-6" aria-hidden>
        <rect width="32" height="32" rx="7" fill="var(--color-stone-900)" />
        <rect x="7" y="8" width="18" height="4" rx="1.5" fill="var(--color-stone-50)" />
        <rect x="7" y="14" width="18" height="4" rx="1.5" fill="var(--color-stone-400)" />
        <rect x="7" y="20" width="18" height="4" rx="1.5" fill="var(--color-stone-600)" />
      </svg>
      Strata
    </span>
  );
}
