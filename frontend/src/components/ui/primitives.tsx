/**
 * Shared building blocks for inner pages, so buttons, statuses and figures look
 * the same everywhere. Styling follows the shell: graphite surfaces, sign-blue
 * actions, Barlow Condensed for headings and figures.
 */
import type { ButtonHTMLAttributes, ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';
import { Loader2 } from 'lucide-react';

// ── Buttons ──────────────────────────────────────────────────────────────────

type ButtonVariant = 'primary' | 'secondary' | 'danger' | 'ghost' | 'success' | 'ai';
type ButtonSize = 'sm' | 'md';

const BUTTON_VARIANTS: Record<ButtonVariant, string> = {
  primary: 'bg-blue-600 text-white hover:bg-blue-500 border border-blue-500/60',
  secondary: 'bg-slate-800 text-slate-100 hover:bg-slate-700 border border-slate-700',
  danger: 'bg-transparent text-red-400 hover:bg-red-500/10 border border-red-500/40',
  ghost: 'bg-transparent text-slate-300 hover:bg-slate-800 hover:text-slate-100 border border-transparent',
  success: 'bg-transparent text-green-400 hover:bg-green-500/10 border border-green-500/40',
  ai: 'bg-indigo-500/10 text-indigo-200 hover:bg-indigo-500/20 border border-indigo-400/40',
};

const BUTTON_SIZES: Record<ButtonSize, string> = {
  sm: 'h-8 px-3 text-sm gap-1.5',
  md: 'h-10 px-4 text-sm gap-2',
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  icon?: LucideIcon;
  loading?: boolean;
}

export function Button({
  variant = 'secondary', size = 'md', icon: Icon, loading = false, className = '', children, disabled, type = 'button', ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center rounded-md font-medium whitespace-nowrap transition-colors duration-150 disabled:opacity-50 disabled:cursor-not-allowed ${BUTTON_VARIANTS[variant]} ${BUTTON_SIZES[size]} ${className}`}
      {...rest}
    >
      {loading ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> : Icon ? <Icon className="w-4 h-4" aria-hidden="true" /> : null}
      {children}
    </button>
  );
}

// ── Status and severity ──────────────────────────────────────────────────────

type Tone = 'red' | 'orange' | 'amber' | 'green' | 'blue' | 'grey' | 'indigo';

const TONE_DOT: Record<Tone, string> = {
  red: 'bg-red-500', orange: 'bg-orange-500', amber: 'bg-yellow-500', green: 'bg-green-500',
  blue: 'bg-blue-400', grey: 'bg-slate-500', indigo: 'bg-indigo-400',
};
const TONE_TEXT: Record<Tone, string> = {
  red: 'text-red-300', orange: 'text-orange-300', amber: 'text-yellow-200', green: 'text-green-300',
  blue: 'text-blue-200', grey: 'text-slate-300', indigo: 'text-indigo-200',
};

/** A status in plain words with a coloured dot (no shouting capitals). */
export function StatusPill({ tone, children, className = '' }: { tone: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full bg-slate-800/80 border border-slate-700/80 px-2.5 py-0.5 text-xs font-medium ${TONE_TEXT[tone]} ${className}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${TONE_DOT[tone]}`} aria-hidden="true" />
      {children}
    </span>
  );
}

export const SEVERITY_TONE: Record<string, Tone> = { CRITICAL: 'red', HIGH: 'orange', MEDIUM: 'amber', LOW: 'blue' };
export const SEVERITY_COLOR: Record<string, string> = {
  CRITICAL: '#ef4444', HIGH: '#f97316', MEDIUM: '#eab308', LOW: '#739ff2',
};
export const ALERT_STATUS_TONE: Record<string, Tone> = { ACTIVE: 'red', RESOLVED: 'green', DISMISSED: 'grey' };
export const SEGMENT_STATUS_TONE: Record<string, Tone> = {
  ACTIVE: 'green', INACTIVE: 'grey', UNDER_MAINTENANCE: 'amber', MAINTENANCE: 'amber', CLOSED: 'red', OFFLINE: 'red',
};

/** "UNDER_MAINTENANCE" -> "Under maintenance". */
export function humanize(value: string | null | undefined): string {
  if (!value) return '';
  const words = value.toLowerCase().replace(/_/g, ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

// ── Figures and layout ───────────────────────────────────────────────────────

/** A labelled figure: small label above, condensed numerals below. */
export function Stat({
  label, value, unit, hint, tone, className = '',
}: { label: string; value: ReactNode; unit?: string; hint?: ReactNode; tone?: Tone; className?: string }) {
  return (
    <div className={`min-w-0 ${className}`}>
      <p className="text-sm text-slate-400 truncate">{label}</p>
      <p className={`mt-1 font-display text-3xl font-semibold leading-none tabular-nums ${tone ? TONE_TEXT[tone] : 'text-slate-50'}`}>
        {value}
        {unit && <span className="ml-1 text-base font-medium text-slate-400">{unit}</span>}
      </p>
      {hint && <p className="mt-1.5 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

/** Heading for a block inside a panel. */
export function SectionHeading({ children, action, className = '' }: { children: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={`flex items-center justify-between gap-3 mb-3 ${className}`}>
      <h3 className="font-display text-lg font-semibold tracking-wide text-slate-100">{children}</h3>
      {action}
    </div>
  );
}

/** Key/value facts laid out as a grid (a "spec sheet"). */
export function FactGrid({ items, columns = 3 }: { items: { label: string; value: ReactNode }[]; columns?: 2 | 3 | 4 }) {
  const cols = { 2: 'sm:grid-cols-2', 3: 'sm:grid-cols-3', 4: 'sm:grid-cols-2 lg:grid-cols-4' }[columns];
  return (
    <dl className={`grid grid-cols-1 ${cols} gap-px overflow-hidden rounded-md border border-slate-800 bg-slate-800`}>
      {items.map(({ label, value }) => (
        <div key={label} className="bg-slate-900 px-4 py-3 min-w-0">
          <dt className="text-xs text-slate-400">{label}</dt>
          <dd className="mt-1 text-sm font-medium text-slate-100 break-words">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** What to show when there is nothing yet, phrased as what to do next. */
export function EmptyState({
  icon: Icon, title, hint, action, className = '',
}: { icon?: LucideIcon; title: string; hint?: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={`flex flex-col items-center justify-center text-center px-6 py-10 ${className}`}>
      {Icon && (
        <span className="mb-4 grid place-items-center w-11 h-11 rounded-full border border-dashed border-slate-700 text-slate-500">
          <Icon className="w-5 h-5" aria-hidden="true" />
        </span>
      )}
      <p className="font-display text-lg font-semibold text-slate-200">{title}</p>
      {hint && <p className="mt-1 max-w-sm text-sm text-slate-400">{hint}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

/** Intro row under the top bar: one line of context plus page actions. */
export function PageToolbar({ description, children, className = '' }: { description?: ReactNode; children?: ReactNode; className?: string }) {
  return (
    <div className={`flex flex-col gap-3 md:flex-row md:items-center md:justify-between px-4 md:px-6 py-3 border-b border-slate-800 ${className}`}>
      {description && <p className="text-sm text-slate-400">{description}</p>}
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  );
}

/** Relative time ("5 min ago") with the exact time as a tooltip. */
export function TimeAgo({ value, className = '' }: { value: string; className?: string }) {
  const date = new Date(value);
  const seconds = Math.max(0, Math.round((Date.now() - date.getTime()) / 1000));
  let text: string;
  if (seconds < 60) text = 'just now';
  else if (seconds < 3600) text = `${Math.floor(seconds / 60)} min ago`;
  else if (seconds < 86_400) text = `${Math.floor(seconds / 3600)} h ago`;
  else text = date.toLocaleDateString([], { day: 'numeric', month: 'short' });
  return (
    <time dateTime={value} title={date.toLocaleString()} className={className}>
      {text}
    </time>
  );
}
