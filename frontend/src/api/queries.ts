import { useQuery, useMutation, useQueryClient, keepPreviousData } from '@tanstack/react-query';
import { apiClient } from './client';
import { buildAlertsQuery, type AlertFilters } from './alerts-query';
import type {
  AnalyticsSummaryRead,
  HeatmapItemRead,
  SegmentRead,
  CameraRead,
  AlertRead,
  PredictionRead,
  TrafficInsightRead,
  ReadingRead,
  HistoryBucketRead,
  SegmentTrendsRead,
  RouteRead,
  RouteDetailRead,
  RouteTrafficRead,
  TravelTimeEstimateRead,
  RouteComparisonRead,
  IncidentCreate,
  NotificationRead,
  PeakHourRead,
  FullReportRead,
  PredictionReportRead,
  AITrafficReportRead,
  HealthRead
} from './models';

// Analytics Summary
export const useAnalyticsSummary = () => {
  return useQuery({
    queryKey: ['analytics', 'summary'],
    queryFn: () => apiClient.get<AnalyticsSummaryRead>('/api/v1/analytics/summary'),
    refetchInterval: 30000, // Moderate refetch frequency
  });
};

// Congestion Heatmap
export const useCongestionHeatmap = () => {
  return useQuery({
    queryKey: ['analytics', 'congestion-heatmap'],
    queryFn: () => apiClient.get<HeatmapItemRead[]>('/api/v1/analytics/congestion-heatmap'),
    refetchInterval: 15000, // Frequent refresh (operational traffic)
  });
};

// Segments
export const useSegments = () => {
  return useQuery({
    queryKey: ['segments'],
    queryFn: () => apiClient.get<SegmentRead[]>('/api/v1/segments'),
    // Same alphabetical order in every list and dropdown (the API returns them by last update).
    select: (segments) => [...segments].sort((a, b) => a.name.localeCompare(b.name)),
    staleTime: 5 * 60 * 1000, // Longer cache duration
  });
};

export const useSegment = (segmentId: string | null) => {
  return useQuery({
    queryKey: ['segments', segmentId],
    queryFn: () => apiClient.get<SegmentRead>(`/api/v1/segments/${segmentId}`),
    enabled: !!segmentId,
    staleTime: 5 * 60 * 1000,
  });
};

export const useLatestReading = (segmentId: string | null) => {
  return useQuery({
    queryKey: ['readings', 'latest', segmentId],
    queryFn: () => apiClient.get<ReadingRead>(`/api/v1/segments/${segmentId}/latest-reading`),
    enabled: !!segmentId,
    refetchInterval: 15000,
  });
};

export const useSegmentHistory = (segmentId: string | null) => {
  return useQuery({
    queryKey: ['analytics', 'history', segmentId],
    queryFn: () => apiClient.get<HistoryBucketRead[]>(`/api/v1/analytics/segments/${segmentId}/history`),
    enabled: !!segmentId,
    staleTime: 60000,
  });
};

export const useSegmentTrends = (segmentId: string | null, isAuthorized: boolean) => {
  return useQuery({
    queryKey: ['analytics', 'trends', segmentId],
    queryFn: () => apiClient.get<SegmentTrendsRead>(`/api/v1/analytics/segments/${segmentId}/trends`),
    enabled: !!segmentId && isAuthorized,
    staleTime: 5 * 60 * 1000,
  });
};

// Cameras
export const useCameras = () => {
  return useQuery({
    queryKey: ['cameras'],
    queryFn: () => apiClient.get<CameraRead[]>('/api/v1/cameras'),
    // Alphabetical everywhere, like segments.
    select: (cameras) => [...cameras].sort((a, b) => a.name.localeCompare(b.name)),
    staleTime: 5 * 60 * 1000, // Longer cache duration
  });
};

// Alerts
export { buildAlertsQuery } from './alerts-query';
export type { AlertFilters, AlertStatusFilter } from './alerts-query';

export const useAlerts = (segmentId?: string | null, filters: AlertFilters = {}) => {
  return useQuery({
    queryKey: ['alerts', segmentId || 'all', filters],
    queryFn: () => apiClient.get<AlertRead[]>(buildAlertsQuery(segmentId, filters)),
    refetchInterval: 15000, // Frequent refresh
  });
};

export const ALERTS_PAGE_SIZE = 50;

/** One server-side page of alerts plus the total number of matches. */
export const useAlertsPage = (filters: AlertFilters, page: number, pageSize: number = ALERTS_PAGE_SIZE) => {
  return useQuery({
    queryKey: ['alerts', 'page', filters, page, pageSize],
    queryFn: () =>
      apiClient.getPage<AlertRead>(buildAlertsQuery(null, { ...filters, limit: pageSize }, page * pageSize)),
    placeholderData: keepPreviousData,
    refetchInterval: 15000,
  });
};

// Predictions for a segment
export const useUpcomingPredictions = (segmentId: string | null) => {
  return useQuery({
    queryKey: ['predictions', 'upcoming', segmentId],
    queryFn: () => apiClient.get<PredictionRead[]>(`/api/v1/predictions/segment/${segmentId}/upcoming`),
    enabled: !!segmentId,
    // Poll every 5s if any prediction is PENDING
    refetchInterval: (query) => {
      const data = query.state.data;
      if (data && data.some((p: PredictionRead) => p.status === 'PENDING')) {
        return 5000;
      }
      return false;
    }
  });
};

export const usePredictions = (segmentId?: string | null) => {
  return useQuery({
    queryKey: ['predictions', segmentId || 'all'],
    queryFn: () => {
      const url = segmentId ? `/api/v1/predictions?segment_id=${segmentId}&limit=100` : '/api/v1/predictions?limit=100';
      return apiClient.get<PredictionRead[]>(url);
    },
  });
};

// Insights for a segment
// Operator-only endpoint (TRAFFIC_CONTROLLER/ADMIN): pass isAuthorized so
// PUBLIC_USER sessions never send a request that can only return 403 (AUDIT-019).
export const useInsights = (segmentId: string | null, isAuthorized: boolean) => {
  return useQuery({
    queryKey: ['insights', segmentId],
    queryFn: () => apiClient.get<TrafficInsightRead>(`/api/v1/insights/segment/${segmentId}`),
    enabled: !!segmentId && isAuthorized,
    staleTime: 60000,
  });
};

// Forecast Mutation
export const useForecastMutation = (segmentId: string) => {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (horizonMinutes: number) => 
      apiClient.post<PredictionRead>(`/api/v1/predictions/segment/${segmentId}/forecast`, {
        horizon_minutes: horizonMinutes
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['predictions', 'upcoming', segmentId] });
      queryClient.invalidateQueries({ queryKey: ['predictions', segmentId] });
    }
  });
};

// ── ROUTES ───────────────────────────────────────────────────────────────────

export const useRoutes = (isActive?: boolean) => {
  return useQuery({
    queryKey: ['routes', { isActive }],
    queryFn: () => {
      let url = '/api/v1/routes';
      if (isActive !== undefined) {
        url += `?is_active=${isActive}`;
      }
      return apiClient.get<RouteRead[]>(url);
    },
  });
};

export const useRoute = (routeId: string | null) => {
  return useQuery({
    queryKey: ['route', routeId],
    queryFn: () => apiClient.get<RouteDetailRead>(`/api/v1/routes/${routeId}`),
    enabled: !!routeId,
  });
};

export const useRouteTraffic = (routeId: string | null) => {
  return useQuery({
    queryKey: ['route', routeId, 'traffic'],
    queryFn: () => apiClient.get<RouteTrafficRead>(`/api/v1/routes/${routeId}/traffic`),
    enabled: !!routeId,
    refetchInterval: 15000,
  });
};

export const useRouteEstimate = (routeId: string | null) => {
  return useQuery({
    queryKey: ['route', routeId, 'estimate'],
    queryFn: () => apiClient.get<TravelTimeEstimateRead>(`/api/v1/routes/${routeId}/estimate`),
    enabled: !!routeId,
    refetchInterval: 30000,
  });
};

export const useRouteComparison = (routeIds: string[]) => {
  return useQuery({
    queryKey: ['routes', 'compare', routeIds],
    queryFn: () => {
      // API expects ?route_ids=uuid1&route_ids=uuid2...
      const queryParams = new URLSearchParams();
      routeIds.forEach(id => queryParams.append('route_ids', id));
      return apiClient.get<RouteComparisonRead>(`/api/v1/routes/compare?${queryParams.toString()}`);
    },
    enabled: routeIds.length > 0,
    refetchInterval: 30000,
  });
};
// ── ALERTS & INCIDENTS ──────────────────────────────────────────────────────────

export const useAlert = (alertId: string | null) => {
  return useQuery({
    queryKey: ['alert', alertId],
    queryFn: () => apiClient.get<AlertRead>(`/api/v1/alerts/${alertId}`),
    enabled: !!alertId,
    refetchInterval: 15000,
  });
};

export const useResolveAlert = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (alertId: string) => apiClient.patch<AlertRead>(`/api/v1/alerts/${alertId}/resolve`),
    onSuccess: (_, alertId) => {
      queryClient.invalidateQueries({ queryKey: ['alert', alertId] });
      queryClient.invalidateQueries({ queryKey: ['alerts'] });
    },
  });
};

export const useDismissAlert = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (alertId: string) => apiClient.patch<AlertRead>(`/api/v1/alerts/${alertId}/dismiss`),
    onSuccess: (_, alertId) => {
      queryClient.invalidateQueries({ queryKey: ['alert', alertId] });
      queryClient.invalidateQueries({ queryKey: ['alerts'] });
    },
  });
};

export const useDeleteAlert = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (alertId: string) => apiClient.delete(`/api/v1/alerts/${alertId}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['alerts'] });
    },
  });
};

export const useReportIncident = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: IncidentCreate) => apiClient.post('/api/v1/incidents', data),
    onSuccess: () => {
      // Invalidate relevant queries since this might create/update an alert
      queryClient.invalidateQueries({ queryKey: ['alerts'] });
    },
  });
};

// ── NOTIFICATIONS ──────────────────────────────────────────────────────────────

export const useNotifications = () => {
  return useQuery({
    queryKey: ['notifications', 'me'],
    queryFn: () => apiClient.get<NotificationRead[]>('/api/v1/notifications/me?limit=50'),
    refetchInterval: 30000,
  });
};


export const useMarkNotificationRead = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (notificationId: string) => 
      apiClient.patch<NotificationRead>(`/api/v1/notifications/${notificationId}/read`),
    onSuccess: (updatedNotification) => {
      // Update cache directly to avoid a full refetch
      queryClient.setQueryData<NotificationRead[]>(['notifications', 'me'], (oldData) => {
        if (!oldData) return [];
        return oldData.map(n => n.id === updatedNotification.id ? updatedNotification : n);
      });
    },
  });
};
// ── ANALYTICS F8 ─────────────────────────────────────────────────────────────

export const usePeakHours = (fromDt?: string, toDt?: string) => {
  return useQuery({
    queryKey: ['analytics', 'peak-hours', fromDt, toDt],
    queryFn: () => {
      let url = '/api/v1/analytics/peak-hours';
      const params = new URLSearchParams();
      if (fromDt) params.append('from_dt', fromDt);
      if (toDt) params.append('to_dt', toDt);
      if (params.toString()) {
        url += `?${params.toString()}`;
      }
      return apiClient.get<PeakHourRead[]>(url);
    },
    staleTime: 5 * 60 * 1000,
  });
};

export const usePredictionAnalytics = (
  isAuthorized: boolean,
  segmentId?: string,
  status?: string,
  skip = 0,
  limit = 100
) => {
  return useQuery({
    queryKey: ['analytics', 'predictions', segmentId, status, skip, limit],
    queryFn: () => {
      const params = new URLSearchParams();
      if (segmentId) params.append('segment_id', segmentId);
      if (status) params.append('status', status);
      params.append('skip', skip.toString());
      params.append('limit', limit.toString());
      return apiClient.get<PredictionReportRead>(`/api/v1/analytics/predictions?${params.toString()}`);
    },
    enabled: isAuthorized,
    staleTime: 5 * 60 * 1000,
  });
};

export const useFullReport = (isAuthorized: boolean, fromDt: string, toDt: string) => {
  return useQuery({
    queryKey: ['analytics', 'reports', fromDt, toDt],
    queryFn: () => {
      const params = new URLSearchParams();
      params.append('from_dt', fromDt);
      params.append('to_dt', toDt);
      return apiClient.get<FullReportRead>(`/api/v1/analytics/reports?${params.toString()}`);
    },
    enabled: isAuthorized && !!fromDt && !!toDt,
    staleTime: 15 * 60 * 1000, // Longer cache for reports
  });
};

export const useAIReport = (isAuthorized: boolean, fromDt: string, toDt: string, enabled = false) => {
  return useQuery({
    queryKey: ['analytics', 'ai-report', fromDt, toDt],
    queryFn: () => {
      const params = new URLSearchParams();
      params.append('from_dt', fromDt);
      params.append('to_dt', toDt);
      return apiClient.get<AITrafficReportRead>(`/api/v1/analytics/ai-report?${params.toString()}`);
    },
    enabled: isAuthorized && !!fromDt && !!toDt && enabled,
    staleTime: 30 * 60 * 1000, // Cache for a long time
  });
};

// ── ADMINISTRATION (F9) ──────────────────────────────────────────────────────

import type {
  CameraCreate,
  CameraUpdate,
  SegmentCreate,
  SegmentUpdate,
  RouteCreate,
  RouteUpdate,
  RouteSegmentAdd,
  RouteSegmentRead
} from './models';

// Cameras
export const useCreateCamera = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: CameraCreate) => apiClient.post<CameraRead>('/api/v1/cameras', data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cameras'] });
    },
  });
};

export const useUpdateCamera = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: CameraUpdate }) =>
      apiClient.put<CameraRead>(`/api/v1/cameras/${id}`, data),
    onSuccess: (_, { id }) => {
      queryClient.invalidateQueries({ queryKey: ['camera', id] });
      queryClient.invalidateQueries({ queryKey: ['cameras'] });
      queryClient.invalidateQueries({ queryKey: ['segments'] }); // camera association might be updated
    },
  });
};

export const useDeleteCamera = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiClient.delete(`/api/v1/cameras/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cameras'] });
    },
  });
};

// Segments
export const useCreateSegment = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: SegmentCreate) => apiClient.post<SegmentRead>('/api/v1/segments', data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['segments'] });
    },
  });
};

export const useUpdateSegment = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: SegmentUpdate }) =>
      apiClient.put<SegmentRead>(`/api/v1/segments/${id}`, data),
    onSuccess: (_, { id }) => {
      queryClient.invalidateQueries({ queryKey: ['segment', id] });
      queryClient.invalidateQueries({ queryKey: ['segments'] });
      queryClient.invalidateQueries({ queryKey: ['route'] }); // Route estimate/details might change
    },
  });
};

export const useDeleteSegment = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiClient.delete(`/api/v1/segments/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['segments'] });
    },
  });
};

// Routes
export const useCreateRoute = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: RouteCreate) => apiClient.post<RouteRead>('/api/v1/routes', data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['routes'] });
    },
  });
};

export const useUpdateRoute = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: RouteUpdate }) =>
      apiClient.put<RouteRead>(`/api/v1/routes/${id}`, data),
    onSuccess: (_, { id }) => {
      queryClient.invalidateQueries({ queryKey: ['route', id] });
      queryClient.invalidateQueries({ queryKey: ['routes'] });
    },
  });
};

export const useDeleteRoute = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiClient.delete(`/api/v1/routes/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['routes'] });
    },
  });
};

export const useAddRouteSegment = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ routeId, data }: { routeId: string; data: RouteSegmentAdd }) =>
      apiClient.post<RouteSegmentRead>(`/api/v1/routes/${routeId}/segments`, data),
    onSuccess: (_, { routeId }) => {
      queryClient.invalidateQueries({ queryKey: ['route', routeId] });
    },
  });
};

export const useRemoveRouteSegment = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ routeId, segmentId }: { routeId: string; segmentId: string }) =>
      apiClient.delete(`/api/v1/routes/${routeId}/segments/${segmentId}`),
    onSuccess: (_, { routeId }) => {
      queryClient.invalidateQueries({ queryKey: ['route', routeId] });
    },
  });
};

// Traffic feed source and polling interval (public health endpoint)
export const useTrafficFeedInfo = () => {
  return useQuery({
    queryKey: ['health', 'traffic-feed'],
    queryFn: () => apiClient.get<HealthRead>('/api/v1/health'),
    select: (health) => health.traffic_feed ?? null,
    staleTime: 10 * 60 * 1000, // configuration: changes only on redeploy
    retry: 1,
  });
};
