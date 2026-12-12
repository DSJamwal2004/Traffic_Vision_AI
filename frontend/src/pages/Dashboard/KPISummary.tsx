import { useRef } from 'react';
import gsap from 'gsap';
import { useGSAP } from '@gsap/react';
import { Skeleton } from '../../components/ui/Skeleton';
import { ErrorState } from '../../components/ui/ErrorState';
import { useAnalyticsSummary } from '../../api/queries';
import type { CongestionLevel } from '../../api/models';
import { CONGESTION_COLOR, CONGESTION_LEVELS } from '../../components/ui/congestion';

gsap.registerPlugin(useGSAP);

const REDUCED_MOTION = '(prefers-reduced-motion: reduce)';

// One LED per segment, ordered from free-flowing to stopped.
const LEVEL_ORDER = CONGESTION_LEVELS;
const LEVEL_COLOR = CONGESTION_COLOR;
const LEVEL_NAME: Record<CongestionLevel, string> = {
  FREE_FLOW: 'free flow',
  LIGHT: 'light',
  MODERATE: 'moderate',
  HEAVY: 'heavy',
  STANDSTILL: 'standstill',
};

/** The line a roadside message board would show for the current network state. */
function boardMessage(dist: Partial<Record<CongestionLevel, number>>, critical: number): string {
  const standstill = dist.STANDSTILL ?? 0;
  const heavy = dist.HEAVY ?? 0;
  const moderate = dist.MODERATE ?? 0;
  const plural = (n: number) => (n === 1 ? 'segment' : 'segments');
  if (standstill > 0) return `Standstill on ${standstill} ${plural(standstill)}`;
  if (heavy > 0) return `Heavy traffic on ${heavy} ${plural(heavy)}`;
  if (critical > 0) return `${critical} critical ${critical === 1 ? 'alert' : 'alerts'} open`;
  if (moderate > 0) return `Slow traffic on ${moderate} ${plural(moderate)}`;
  return 'Traffic flowing normally';
}

/** A figure that counts to its new value whenever the data changes. */
function LedFigure({ value, tone, label }: { value: number; tone?: 'alert'; label: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const shown = useRef({ n: 0 });

  useGSAP(() => {
    const el = ref.current;
    if (!el) return;
    if (window.matchMedia(REDUCED_MOTION).matches) {
      shown.current.n = value;
      el.textContent = String(value);
      return;
    }
    gsap.to(shown.current, {
      n: value,
      duration: 0.9,
      ease: 'power2.out',
      onUpdate: () => {
        el.textContent = String(Math.round(shown.current.n));
      },
    });
  }, { dependencies: [value] });

  return (
    <div className="vms-cell flex flex-col justify-between gap-2 px-5 py-4 min-w-0">
      <span className="vms-label text-sm">{label}</span>
      <span ref={ref} className="vms-figure text-5xl" data-tone={tone} aria-label={`${label}: ${value}`}>
        {value}
      </span>
    </div>
  );
}

export function KPISummary() {
  const { data, isLoading, isError, refetch } = useAnalyticsSummary();
  const boardRef = useRef<HTMLElement>(null);

  // One orchestrated moment: the board powers on when it first has data.
  useGSAP(() => {
    if (!data || window.matchMedia(REDUCED_MOTION).matches) return;
    gsap.from('.vms-cell, .vms-message, .vms-led', {
      autoAlpha: 0,
      duration: 0.25,
      ease: 'steps(3)',
      stagger: { each: 0.035, from: 'start' },
    });
  }, { scope: boardRef, dependencies: [Boolean(data)] });

  if (isLoading) {
    return <Skeleton className="h-[188px] w-full rounded-md" />;
  }

  if (isError || !data) {
    return (
      <div className="rounded-md border border-red-500/30 bg-slate-900">
        <ErrorState message="The network summary could not be loaded." onRetry={refetch} />
      </div>
    );
  }

  const dist = data.congestion_distribution || ({} as Record<CongestionLevel, number>);
  const flowing = (dist.FREE_FLOW ?? 0) + (dist.LIGHT ?? 0);
  const leds = LEVEL_ORDER.flatMap((level) => Array.from({ length: dist[level] ?? 0 }, () => level));
  const message = boardMessage(dist, data.critical_alerts);

  return (
    <section ref={boardRef} aria-label="Network status board" className="vms rounded-md overflow-hidden">
      <div className="vms-message flex items-center justify-between gap-4 px-5 pt-4 pb-3 border-b border-dashed border-[#3a2c0f]">
        <p className="vms-figure font-bold text-lg sm:text-2xl uppercase tracking-wider leading-snug" role="status">
          {message}
        </p>
        <span className="hidden sm:inline-flex items-center gap-2 vms-label text-xs shrink-0">
          <span className="w-2 h-2 rounded-full bg-green-500 shadow-[0_0_8px_#22c55e] animate-pulse" aria-hidden="true" />
          Live
        </span>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 divide-x divide-y lg:divide-y-0 divide-dashed divide-[#3a2c0f]">
        <LedFigure label="Segments live" value={data.total_segments} />
        {/* Free flow + light: "flowing freely" would contradict the light LEDs below. */}
        <LedFigure label="Moving well" value={flowing} />
        <LedFigure label="Active alerts" value={data.active_alerts} />
        <LedFigure label="Critical alerts" value={data.critical_alerts} tone={data.critical_alerts > 0 ? 'alert' : undefined} />
      </div>

      {leds.length > 0 && (
        <div className="px-5 pb-4 pt-3 border-t border-dashed border-[#3a2c0f]">
          <div
            className="grid gap-1"
            style={{ gridTemplateColumns: `repeat(${leds.length}, minmax(0, 1fr))` }}
            role="img"
            aria-label={`Congestion by segment: ${LEVEL_ORDER.filter((l) => dist[l]).map((l) => `${dist[l]} ${LEVEL_NAME[l]}`).join(', ')}`}
          >
            {leds.map((level, i) => (
              <span key={i} className="vms-led vms-cell-led" style={{ color: LEVEL_COLOR[level] }} title={LEVEL_NAME[level]} />
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
