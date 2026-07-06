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

// ============================================================
// Metrics Dashboard & Panel
// ============================================================

export interface MetricPanel {
  id: number;
  dashboard_id: number;
  title: string;
  query: string;
  chart_type: 'line' | 'area' | 'bar' | 'stat';
  position: number;
  created_at: string;
  updated_at: string;
}

export interface MetricDashboard {
  id: number;
  name: string;
  description: string | null;
  time_range: string;
  step: string;
  created_at: string;
  updated_at: string;
}

export interface MetricDashboardDetail extends MetricDashboard {
  panels: MetricPanel[];
}

export interface MetricDashboardCreate {
  name: string;
  description?: string;
  time_range?: string;
  step?: string;
}

export interface MetricDashboardUpdate {
  name?: string;
  description?: string;
  time_range?: string;
  step?: string;
}

export interface MetricPanelCreate {
  title: string;
  query: string;
  chart_type?: 'line' | 'area' | 'bar' | 'stat';
  position?: number;
}

export interface MetricPanelUpdate {
  title?: string;
  query?: string;
  chart_type?: 'line' | 'area' | 'bar' | 'stat';
  position?: number;
}

// ============================================================
// Storage
// ============================================================

export interface FileEntry {
  id: number;
  user_id: number;
  storage_key: string;
  filename: string;
  content_type: string | null;
  size: number;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface FileUpdate {
  filename?: string;
  description?: string;
}

export interface FileListResponse {
  items: FileEntry[];
  total: number;
}

export interface FileQuota {
  used: number;
  limit: number;
  file_count: number;
}

// ============================================================
// Notification — Email
// ============================================================

export type EmailContentType = 'text/plain' | 'text/html';
export type EmailStatus = 'pending' | 'sent' | 'failed';

/** 邮件发送日志实体。 */
export interface EmailLog {
  id: number;
  to_recipients: string[];
  cc_recipients: string[] | null;
  bcc_recipients: string[] | null;
  subject: string;
  body: string;
  content_type: EmailContentType;
  status: EmailStatus;
  message_id: string | null;
  error: string | null;
  sent_by: number;
  sent_at: string | null;
  created_at: string;
  updated_at: string;
}

/** 发送邮件请求。 */
export interface EmailSendRequest {
  to: string[];
  cc?: string[];
  bcc?: string[];
  subject: string;
  body: string;
  content_type?: EmailContentType;
}

/** 邮件日志列表响应。 */
export interface EmailListResponse {
  items: EmailLog[];
  total: number;
}

// ============================================================
// Crypto — 加密工具
// ============================================================

/** 保险库记录分类。 */
export type CryptoVaultCategory =
  | 'api_key'
  | 'password'
  | 'note'
  | 'certificate'
  | 'other';

/** 保险库记录（不含明文）。 */
export interface CryptoVaultRecord {
  id: number;
  user_id: number;
  name: string;
  category: CryptoVaultCategory;
  created_at: string;
  updated_at: string | null;
}

/** 创建保险库记录请求。 */
export interface CryptoVaultRecordCreate {
  name: string;
  category: CryptoVaultCategory;
  plaintext: string;
}

/** 更新保险库记录请求。 */
export interface CryptoVaultRecordUpdate {
  name?: string;
  category?: CryptoVaultCategory;
  plaintext?: string;
}

/** 保险库复制明文响应。 */
export interface CryptoVaultRecordCopyResponse {
  plaintext: string;
}

/** 工具箱 Fernet 加密请求。 */
export interface CryptoToolEncryptRequest {
  plaintext: string;
  key: string;
}

/** 工具箱 Fernet 加密响应。 */
export interface CryptoToolEncryptResponse {
  ciphertext: string;
}

/** 工具箱 Fernet 解密请求。 */
export interface CryptoToolDecryptRequest {
  ciphertext: string;
  key: string;
}

/** 工具箱 Fernet 解密响应。 */
export interface CryptoToolDecryptResponse {
  plaintext: string;
}

/** 工具箱哈希请求。 */
export interface CryptoToolHashRequest {
  data: string;
}

/** 工具箱哈希响应。 */
export interface CryptoToolHashResponse {
  hash: string;
}

/** 工具箱 HMAC 签名请求。 */
export interface CryptoToolSignRequest {
  data: string;
  key: string;
}

/** 工具箱 HMAC 签名响应。 */
export interface CryptoToolSignResponse {
  signature: string;
}

/** 工具箱 HMAC 验签请求。 */
export interface CryptoToolVerifyRequest {
  data: string;
  key: string;
  signature: string;
}

/** 工具箱 HMAC 验签响应。 */
export interface CryptoToolVerifyResponse {
  valid: boolean;
}

/** 工具箱生成 Fernet 密钥响应。 */
export interface CryptoToolGenerateKeyResponse {
  key: string;
}

/** 工具箱生成 Token 请求。 */
export interface CryptoToolGenerateTokenRequest {
  length?: number;
  hex?: boolean;
}

/** 工具箱生成 Token 响应。 */
export interface CryptoToolGenerateTokenResponse {
  token: string;
}
