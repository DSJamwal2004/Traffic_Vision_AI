/** Brand mark: a road with dashed lane markings receding to the horizon, on a sign-blue tile. */
export function BrandMark({ className = 'w-8 h-8' }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true" focusable="false">
      <rect width="32" height="32" rx="6" fill="#2f64d4" />
      <path d="M13.2 7 L5 27 M18.8 7 L27 27" stroke="#ffffff" strokeWidth="2.2" strokeLinecap="round" fill="none" />
      <path d="M16 9 V11.5 M16 14.5 V17.5 M16 20.5 V25" stroke="#ffb81f" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}
