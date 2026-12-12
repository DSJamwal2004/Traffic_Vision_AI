export type UserRole = 'ADMIN' | 'TRAFFIC_CONTROLLER' | 'PUBLIC_USER';

export interface UserRead {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export type CongestionLevel = 'FREE_FLOW' | 'LIGHT' | 'MODERATE' | 'HEAVY' | 'STANDSTILL';

export type PredictionStatus = 'PENDING' | 'COMPLETED' | 'FAILED';

export interface PredictionRead {
  id: string;
  segment_id: string;
  predicted_congestion_level: CongestionLevel | null;
  predicted_vehicle_count: number | null;
  predicted_avg_speed_kmh: number | null;
  confidence_score: number | null;
  prediction_for: string;
  horizon_minutes: number;
  status: PredictionStatus;
  model_version: string | null;
  requested_at: string;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AnalyticsSummaryRead {
  total_segments: number;
  active_alerts: number;
  critical_alerts: number;
  congestion_distribution: Record<CongestionLevel, number>;
}

export interface HeatmapItemRead {
  segment_id: string;
  congestion_level: CongestionLevel;
  vehicle_count: number;
  average_speed_kmh: number;
  recorded_at: string;
  start_latitude: number;
  start_longitude: number;
  end_latitude: number;
  end_longitude: number;
}

export type SegmentStatus = 'ACTIVE' | 'INACTIVE' | 'UNDER_MAINTENANCE' | 'CLOSED'; // matches backend SegmentStatus

export interface SegmentRead {
  id: string;
  name: string;
  start_point: string;
  end_point: string;
  start_latitude: number;
  start_longitude: number;
  end_latitude: number;
  end_longitude: number;
  length_km: number;
  speed_limit_kmh: number;
  /** Measured by a live traffic provider; congestion is judged against it when set. */
  free_flow_speed_kmh?: number | null;
  probe_latitude?: number | null;
  probe_longitude?: number | null;
  camera_id: string | null;
  status: SegmentStatus;
  created_at: string;
  updated_at: string;
}

export type CameraStatus = 'ACTIVE' | 'INACTIVE' | 'MAINTENANCE' | 'OFFLINE';

export interface CameraRead {
  id: string;
  name: string;
  location_name: string;
  latitude: number;
  longitude: number;
  status: CameraStatus;
  description: string | null;
  installed_at: string;
  created_at: string;
  updated_at: string;
}

export type AlertType = 'CONGESTION' | 'ACCIDENT' | 'WEATHER' | 'ROAD_CLOSURE' | 'EMERGENCY' | 'ROADWORKS'; // matches backend AlertType
export type AlertSeverity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
export type AlertStatus = 'ACTIVE' | 'RESOLVED' | 'DISMISSED';

export interface AlertCreate {
  segment_id: string;
  title: string;
  description?: string;
  alert_type: AlertType;
  severity: AlertSeverity;
}

export interface AlertUpdate {
  title?: string;
  description?: string;
  severity?: AlertSeverity;
}

export interface AlertRead {
  id: string;
  segment_id: string;
  created_by: string | null;
  title: string;
  description: string | null;
  alert_type: AlertType;
  severity: AlertSeverity;
  status: AlertStatus;
  resolved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface IncidentCreate {
  segment_id: string;
  title: string;
  description?: string;
  incident_type: AlertType;
  severity: AlertSeverity;
}

export type NotificationStatus = 'PENDING' | 'SENT' | 'FAILED';

export interface NotificationRead {
  id: string;
  recipient_user_id: string;
  alert_id: string;
  title: string;
  message: string;
  status: NotificationStatus;
  read_at: string | null;
  created_at: string;
  updated_at: string;
}

export type InsightType = 'PREDICTIVE_WARNING' | 'REROUTE_RECOMMENDATION' | 'CONGESTION_RISK' | 'TRAFFIC_TREND' | 'INCIDENT_RISK' | 'INSUFFICIENT_DATA';
export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export interface TrafficInsightRead {
  segment_id: string;
  insight_type: InsightType;
  risk_level: RiskLevel;
  title: string;
  recommendation: string;
  evidence: string[];
  generated_at: string;
}

// ── ROUTES ───────────────────────────────────────────────────────────────────

export interface RouteSegmentRead {
  id: string;
  route_id: string;
  segment_id: string;
  sequence_order: number;
}

export interface RouteRead {
  id: string;
  name: string;
  origin_name: string;
  destination_name: string;
  total_distance_km: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface RouteDetailRead extends RouteRead {
  route_segments: RouteSegmentRead[];
}

export interface SegmentTrafficItem {
  segment_id: string;
  congestion_level: CongestionLevel | null;
  vehicle_count: number | null;
  average_speed_kmh: number | null;
  recorded_at: string | null;
}

export interface RouteTrafficRead {
  route_id: string;
  route_name: string;
  worst_congestion_level: CongestionLevel | null;
  segment_count: number;
  segments_with_readings: number;
  segment_traffic: SegmentTrafficItem[];
}

export interface SegmentEstimateItem {
  segment_id: string;
  segment_name: string;
  length_km: number;
  speed_used_kmh: number;
  estimated_minutes: number;
  data_source: string;
}

export interface TravelTimeEstimateRead {
  route_id: string;
  route_name: string;
  total_distance_km: number;
  estimated_travel_minutes: number;
  worst_congestion_level: CongestionLevel | null;
  segments_with_readings: number;
  segment_count: number;
  segment_estimates: SegmentEstimateItem[];
}

export interface RouteComparisonItem {
  route_id: string;
  route_name: string;
  origin_name: string;
  destination_name: string;
  total_distance_km: number;
  estimated_travel_minutes: number;
  worst_congestion_level: CongestionLevel | null;
  segments_with_readings: number;
  segment_count: number;
  rank: number;
  is_recommended: boolean;
  recommendation_reason: string;
}

export interface RouteComparisonRead {
  recommended_route_id: string | null;
  routes: RouteComparisonItem[];
}

export interface ReadingRead {
  id: number;
  segment_id: string;
  vehicle_count: number;
  average_speed_kmh: number;
  congestion_level: CongestionLevel;
  occupancy_percent: number | null;
  recorded_at: string;
  created_at: string;
}

export interface PeakHourRead {
  hour: string;
  avg_vehicle_count: number;
  avg_speed_kmh: number;
}

export interface HistoryBucketRead {
  bucket_start: string;
  avg_vehicle_count: number;
  avg_speed_kmh: number;
  reading_count: number;
}

export type TrendDirection = 'INCREASING' | 'DECREASING' | 'STABLE';

export interface HourlyTrend {
  hour_of_day: number;
  current_avg_vehicle_count: number;
  prior_avg_vehicle_count: number;
  delta_percent: number | null;
  trend_direction: TrendDirection;
}

export interface SegmentTrendsRead {
  segment_id: string;
  hourly_trends: HourlyTrend[];
}

export interface FullReportRead {
  report_from: string;
  report_to: string;
  active_segment_count: number;
  active_alerts_by_severity: Record<AlertSeverity, number>;
  congestion_distribution: Record<CongestionLevel, number>;
  prediction_completion_rate: number;
  busiest_hour: string | null;
}

export interface PredictionReportItem {
  id: string;
  segment_id: string;
  status: PredictionStatus;
  model_version: string | null;
  prediction_for: string;
  horizon_minutes: number;
  predicted_congestion_level: CongestionLevel | null;
  predicted_vehicle_count: number | null;
  predicted_avg_speed_kmh: number | null;
  confidence_score: number | null;
  requested_at: string;
  completed_at: string | null;
}

export interface PredictionReportRead {
  total_predictions: number;
  completed: number;
  failed: number;
  pending: number;
  completion_rate: number;
  predictions: PredictionReportItem[];
}

export interface AITrafficReportRead {
  generated_at: string;
  report_from: string;
  report_to: string;
  active_segment_count: number;
  congestion_distribution: Record<CongestionLevel, number>;
  active_alerts_by_severity: Record<AlertSeverity, number>;
  total_predictions: number;
  prediction_completion_rate: number;
  trend_distribution: Record<TrendDirection, number>;
  insights: TrafficInsightRead[];
}

// ── ADMINISTRATION (F9) ──────────────────────────────────────────────────────

export interface CameraCreate {
  name: string;
  location_name: string;
  latitude: number;
  longitude: number;
  status?: CameraStatus;
  description?: string | null;
  installed_at?: string | null;
}

export interface CameraUpdate {
  name?: string | null;
  location_name?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  status?: CameraStatus | null;
  description?: string | null;
  installed_at?: string | null;
}

export interface SegmentCreate {
  name: string;
  start_point: string;
  end_point: string;
  start_latitude: number;
  start_longitude: number;
  end_latitude: number;
  end_longitude: number;
  length_km: number;
  speed_limit_kmh: number;
  camera_id?: string | null;
  status?: SegmentStatus;
}

export interface SegmentUpdate {
  name?: string | null;
  start_point?: string | null;
  end_point?: string | null;
  start_latitude?: number | null;
  start_longitude?: number | null;
  end_latitude?: number | null;
  end_longitude?: number | null;
  length_km?: number | null;
  speed_limit_kmh?: number | null;
  camera_id?: string | null;
  status?: SegmentStatus | null;
}

export interface RouteCreate {
  name: string;
  origin_name: string;
  destination_name: string;
  total_distance_km: number;
}

export interface RouteUpdate {
  name?: string | null;
  origin_name?: string | null;
  destination_name?: string | null;
  total_distance_km?: number | null;
  is_active?: boolean | null;
}

export interface RouteSegmentAdd {
  segment_id: string;
  sequence_order: number;
}


export interface TrafficFeedInfo {
  enabled: boolean;
  source: 'simulation' | 'tomtom' | string;
  interval_seconds: number;
}

export interface HealthRead {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  traffic_feed?: TrafficFeedInfo;
}
