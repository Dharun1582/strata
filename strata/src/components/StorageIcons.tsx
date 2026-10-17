/** Icons for the storage picker. Original artwork, not any provider's logo. */
export function BucketIcon() {
  return (
    <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-amber-50 text-amber-600 ring-1 ring-amber-200">
      <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {/* rim */}
        <ellipse cx="12" cy="6" rx="8" ry="2.6" />
        {/* body, tapering toward the base */}
        <path d="M4 6l1.9 12.4C6.1 19.9 8.8 21 12 21s5.9-1.1 6.1-2.6L20 6" />
        {/* band */}
        <path d="M5.1 11.2c1.3 1 3.9 1.6 6.9 1.6s5.6-.6 6.9-1.6" />
      </svg>
    </span>
  );
}
