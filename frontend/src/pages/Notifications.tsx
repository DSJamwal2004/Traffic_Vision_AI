import { useNotifications, useMarkNotificationRead } from '../api/queries';
import type { NotificationRead } from '../api/models';
import { Skeleton } from '../components/ui/Skeleton';
import { ErrorState } from '../components/ui/ErrorState';
import { Button, EmptyState, TimeAgo } from '../components/ui/primitives';
import { ArrowRight, BellOff, CheckCheck } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

/** "Today", "Yesterday", or a date: notifications are read as a timeline. */
function dayLabel(iso: string): string {
  const date = new Date(iso);
  const today = new Date();
  const startOf = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((startOf(today) - startOf(date)) / 86_400_000);
  if (days === 0) return 'Today';
  if (days === 1) return 'Yesterday';
  return date.toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'long' });
}

function groupByDay(items: NotificationRead[]): [string, NotificationRead[]][] {
  const groups = new Map<string, NotificationRead[]>();
  for (const n of [...items].sort((a, b) => b.created_at.localeCompare(a.created_at))) {
    const key = dayLabel(n.created_at);
    groups.set(key, [...(groups.get(key) ?? []), n]);
  }
  return [...groups.entries()];
}

export function Notifications() {
  const { data: notifications, isLoading, isError, refetch } = useNotifications();
  const { mutate: markRead, isPending: isMarking } = useMarkNotificationRead();
  const navigate = useNavigate();

  const handleNotificationClick = (id: string, alertId: string | null) => {
    markRead(id);
    if (alertId) {
      navigate(`/alerts?alert_id=${alertId}`);
    }
  };

  if (isLoading) {
    return (
      <div className="max-w-3xl mx-auto w-full p-6 md:p-8 space-y-3" aria-busy="true">
        {[0, 1, 2].map((i) => <Skeleton key={i} className="h-24 w-full rounded-md" />)}
      </div>
    );
  }

  if (isError) {
    return (
      <div className="flex h-full items-center justify-center p-4">
        <ErrorState message="Notifications could not be loaded." onRetry={refetch} />
      </div>
    );
  }

  const unread = notifications?.filter((n) => !n.read_at) ?? [];

  return (
    <div className="max-w-3xl mx-auto w-full p-6 md:p-8">
      <h2 className="sr-only">Notifications</h2>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
        <p className="text-[15px] text-slate-300">
          {unread.length === 0
            ? 'You are all caught up.'
            : `${unread.length} unread notification${unread.length === 1 ? '' : 's'}.`}
        </p>
        {unread.length > 0 && (
          <Button size="sm" variant="ghost" icon={CheckCheck} loading={isMarking} onClick={() => unread.forEach((n) => markRead(n.id))}>
            Mark all as read
          </Button>
        )}
      </div>

      {notifications?.length === 0 ? (
        <div className="rounded-md border border-dashed border-slate-800">
          <EmptyState
            icon={BellOff}
            title="No notifications yet"
            hint="Alerts raised on the corridor are sent here to controllers and administrators."
          />
        </div>
      ) : (
        <div className="space-y-8">
          {groupByDay(notifications ?? []).map(([day, items]) => (
            <section key={day} aria-label={day}>
              <h3 className="mb-3 font-display text-base font-semibold tracking-wide text-slate-400">{day}</h3>
              <ul className="space-y-2">
                {items.map((n) => {
                  const isRead = !!n.read_at;
                  return (
                    <li key={n.id}>
                      <button
                        type="button"
                        onClick={() => handleNotificationClick(n.id, n.alert_id)}
                        className={`group relative w-full text-left rounded-md border pl-5 pr-4 py-4 transition-colors duration-150 ${
                          isRead
                            ? 'border-slate-800 bg-transparent hover:bg-slate-900'
                            : 'border-slate-700 bg-slate-900 hover:border-slate-600'
                        }`}
                      >
                        {!isRead && (
                          <span className="absolute left-2 top-5 w-1.5 h-1.5 rounded-full bg-blue-400" aria-label="Unread" />
                        )}
                        <span className="flex items-start justify-between gap-3">
                          <span className={`text-[15px] font-semibold leading-snug ${isRead ? 'text-slate-300' : 'text-slate-50'}`}>
                            {n.title}
                          </span>
                          <TimeAgo value={n.created_at} className="shrink-0 text-xs text-slate-500" />
                        </span>
                        <span className="mt-1 block text-sm text-slate-400 leading-relaxed">{n.message}</span>
                        {n.alert_id && (
                          <span className="mt-3 inline-flex items-center gap-1.5 text-sm font-medium text-blue-300 group-hover:text-blue-200">
                            Open the alert <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
