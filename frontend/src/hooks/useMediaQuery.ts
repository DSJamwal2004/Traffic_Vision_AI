import { useSyncExternalStore } from 'react';

/** True while the media query matches. False where matchMedia is unavailable (tests, SSR). */
export function useMediaQuery(query: string): boolean {
  return useSyncExternalStore(
    (onChange) => {
      if (typeof window === 'undefined' || !window.matchMedia) return () => {};
      const mql = window.matchMedia(query);
      mql.addEventListener('change', onChange);
      return () => mql.removeEventListener('change', onChange);
    },
    () => (typeof window !== 'undefined' && !!window.matchMedia ? window.matchMedia(query).matches : false),
    () => false,
  );
}

/** Side-by-side list/detail layouts start at Tailwind's `md` breakpoint. */
export const SPLIT_LAYOUT_QUERY = '(min-width: 768px)';
