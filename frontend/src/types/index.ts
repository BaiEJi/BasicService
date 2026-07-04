/** 用户实体。 */
export interface User {
  id: number;
  username: string;
  api_token: string;
  role: 'admin' | 'user';
  status: 'active' | 'disabled';
  email: string | null;
  phone: string | null;
  avatar: string | null;
  created_at: string;
  updated_at: string | null;
}

/** 用户创建请求。 */
export interface UserCreate {
  username: string;
  password: string;
  role?: 'admin' | 'user';
  status?: 'active' | 'disabled';
  email?: string;
  phone?: string;
  avatar?: string;
}

/** 用户更新请求。 */
export interface UserUpdate {
  password?: string;
  role?: 'admin' | 'user';
  status?: 'active' | 'disabled';
  email?: string;
  phone?: string;
  avatar?: string;
}

/** KV Space 实体。 */
export interface Space {
  id: number;
  user_id: number;
  name: string;
  description: string | null;
  visibility: 'private' | 'public';
  rate_limit: number;
  created_at: string;
  updated_at: string;
}

/** KV 条目实体。 */
export interface KvEntry {
  id: number;
  space_id: number;
  key: string;
  value: string;
  description: string | null;
  value_type: 'string' | 'json';
  created_at: string;
  updated_at: string;
}

/** 分页响应。 */
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

/** Token 响应。 */
export interface TokenResponse {
  access_token: string;
  token_type: string;
}

/** Space 创建请求。 */
export interface SpaceCreate {
  name: string;
  description?: string;
  visibility?: 'private' | 'public';
  rate_limit?: number;
}

/** Space 更新请求。 */
export interface SpaceUpdate {
  name?: string;
  description?: string;
  visibility?: 'private' | 'public';
  rate_limit?: number;
}

/** KV 创建请求。 */
export interface KvCreate {
  key: string;
  value: string;
  description?: string;
  value_type?: 'string' | 'json';
}

/** KV 更新请求。 */
export interface KvUpdate {
  value: string;
  description?: string;
  value_type?: 'string' | 'json';
}

/** KV 导入项。 */
export interface KvImportItem {
  key: string;
  value: string;
  description?: string;
  value_type?: 'string' | 'json';
}

/** KV 导入请求。 */
export interface KvImportRequest {
  keys: KvImportItem[];
  strategy: 'overwrite' | 'skip';
}

// ============================================================
// CrownFlow
// ============================================================

export interface CfCategory {
  id: number;
  name: string;
  icon?: string;
  color?: string;
  created_at: string;
}

export interface CfCategoryCreate {
  name: string;
  icon?: string;
  color?: string;
}

export interface CfCategoryUpdate {
  name?: string;
  icon?: string;
  color?: string;
}

export type CfBillingCycle = 'monthly' | 'quarterly' | 'yearly' | 'custom';

export interface CfSubscription {
  id: number;
  member_id: number;
  level?: string;
  price: number;
  currency: string;
  billing_cycle: CfBillingCycle;
  custom_days?: number;
  start_date: string;
  end_date: string;
  channel?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
  member_name?: string;
}

export interface CfSubscriptionCreate {
  level?: string;
  price: number;
  currency?: string;
  billing_cycle: CfBillingCycle;
  custom_days?: number;
  start_date: string;
  end_date: string;
  channel?: string;
  notes?: string;
}

export interface CfSubscriptionUpdate {
  level?: string;
  price?: number;
  currency?: string;
  billing_cycle?: CfBillingCycle;
  custom_days?: number;
  start_date?: string;
  end_date?: string;
  channel?: string;
  notes?: string;
}

export interface CfMember {
  id: number;
  name: string;
  category_id?: number;
  category?: CfCategory;
  notes?: string;
  reminder_days: number;
  latest_subscription?: CfSubscription;
  status: 'active' | 'expired';
  subscription_count: number;
  total_spending: number;
  total_duration_days: number;
  created_at: string;
  updated_at: string;
  subscriptions?: CfSubscription[];
}

export interface CfMemberCreate {
  name: string;
  category_id?: number;
  notes?: string;
  reminder_days?: number;
  subscription?: CfSubscriptionCreate;
}

export interface CfMemberUpdate {
  name?: string;
  category_id?: number;
  notes?: string;
  reminder_days?: number;
}

export interface CfMemberListResponse {
  items: CfMember[];
  total: number;
}

export interface CfOverview {
  total_members: number;
  active_members: number;
  monthly_spending: number;
  yearly_spending: number;
}

export interface CfCategoryStat {
  category_id: number;
  category_name: string;
  category_icon?: string;
  category_color?: string;
  total: number;
  count: number;
  percentage: number;
}

export interface CfSpending {
  total: number;
  daily_average: number;
  by_currency: Record<string, number>;
  categories: CfCategoryStat[];
}

export interface CfCategorySummary {
  categories: {
    category_id: number;
    category_name: string;
    category_icon?: string;
    category_color?: string;
    monthly_spending: number;
    yearly_spending: number;
  }[];
  total_monthly: number;
  total_yearly: number;
}

export interface CfTrendItem {
  date: string;
  amount: number;
}

export interface CfTrend {
  trend: CfTrendItem[];
}

export interface CfReminder {
  subscription_id: number;
  member_id: number;
  member_name: string;
  level?: string;
  category_name?: string;
  category_icon?: string;
  category_color?: string;
  end_date: string;
  days_remaining: number;
  price: number;
  currency: string;
}

export interface CfReminderList {
  reminders: CfReminder[];
}

// ============================================================
// Metrics
// ============================================================

export interface MetricAlertRule {
  id: number;
  name: string;
  description: string | null;
  metric: string;
  condition: string;
  duration: string;
  cooldown: string;
  enabled: boolean;
  severity: 'info' | 'warning' | 'critical';
  channels: string | null;
  created_at: string;
  updated_at: string;
}

export interface MetricAlertRuleCreate {
  name: string;
  description?: string;
  metric: string;
  condition: string;
  duration?: string;
  cooldown?: string;
  enabled?: boolean;
  severity?: 'info' | 'warning' | 'critical';
  channels?: string;
}

export interface MetricAlertRuleUpdate {
  name?: string;
  description?: string;
  metric?: string;
  condition?: string;
  duration?: string;
  cooldown?: string;
  enabled?: boolean;
  severity?: 'info' | 'warning' | 'critical';
  channels?: string;
}

export interface MetricAlertRuleList {
  items: MetricAlertRule[];
  total: number;
}

export interface MetricAlertEvent {
  id: number;
  rule_id: number;
  rule_name: string;
  state: 'ok' | 'pending' | 'firing';
  value: number;
  threshold: number;
  severity: string;
  fired_at: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface MetricAlertEventList {
  items: MetricAlertEvent[];
  total: number;
}

export interface MetricSeriesData {
  metric: Record<string, string>;
  values: [number, string][];
}

export interface MetricQueryResponse {
  results: MetricSeriesData[];
}

export interface MetricDashboardOverview {
  qps: number;
  error_rate: number;
  avg_latency: number;
  active_alerts: number;
}

export interface MetricPipelineStats {
  producer_queue_depth: number;
  producer_queue_capacity: number;
  producer_workers: number;
  producer_total_written: number;
  producer_total_dropped: number;
  consumer_stream_length: number;
  consumer_pending: number;
  consumer_workers: number;
  consumer_total_consumed: number;
  consumer_total_acked: number;
  consumer_total_failed: number;
}

export interface MetricRuleState {
  rule_id: number;
  rule_name: string;
  state: 'ok' | 'pending' | 'firing';
}
