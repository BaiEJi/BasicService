/**
 * API 服务模块
 *
 * 封装所有 API 请求，提供类型安全的接口调用。
 * 使用 axios 作为 HTTP 客户端，支持 Bearer token 认证和 401 自动登出。
 */

import axios, { AxiosInstance, AxiosError } from 'axios';
import type {
  User,
  UserCreate,
  UserUpdate,
  Space,
  SpaceCreate,
  SpaceUpdate,
  KvEntry,
  KvCreate,
  KvUpdate,
  KvImportRequest,
  TokenResponse,
  CfCategory,
  CfCategoryCreate,
  CfCategoryUpdate,
  CfMember,
  CfMemberCreate,
  CfMemberUpdate,
  CfMemberListResponse,
  CfSubscription,
  CfSubscriptionCreate,
  CfSubscriptionUpdate,
  CfOverview,
  CfSpending,
  CfCategorySummary,
  CfTrend,
  CfReminderList,
  MetricAlertRule,
  MetricAlertRuleCreate,
  MetricAlertRuleUpdate,
  MetricAlertRuleList,
  MetricAlertEventList,
  MetricQueryResponse,
  MetricDashboardOverview,
  MetricPipelineStats,
  MetricRuleState,
  MetricDashboard,
  MetricDashboardDetail,
  MetricDashboardCreate,
  MetricDashboardUpdate,
  MetricPanel,
  MetricPanelCreate,
  MetricPanelUpdate,
  FileEntry,
  FileUpdate,
  FileListResponse,
  FileQuota,
  EmailLog,
  EmailSendRequest,
  EmailListResponse,
  CryptoVaultRecord,
  CryptoVaultRecordCreate,
  CryptoVaultRecordUpdate,
  CryptoVaultRecordCopyResponse,
  CryptoToolEncryptRequest,
  CryptoToolEncryptResponse,
  CryptoToolDecryptRequest,
  CryptoToolDecryptResponse,
  CryptoToolHashRequest,
  CryptoToolHashResponse,
  CryptoToolSignRequest,
  CryptoToolSignResponse,
  CryptoToolVerifyRequest,
  CryptoToolVerifyResponse,
  CryptoToolGenerateKeyResponse,
  CryptoToolGenerateTokenRequest,
  CryptoToolGenerateTokenResponse,
} from '@/types';
import { useAuthStore } from '@/stores/auth';

const BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

/** 创建带拦截器的 axios 实例。 */
const api: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
});

// 请求拦截器：附加 Bearer token
api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().token;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// 响应拦截器：401 自动登出跳转
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401) {
      useAuthStore.getState().logout();
      // 避免在 /login 页面无限跳转
      if (!window.location.pathname.includes('/login')) {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

// —— 资源分组的 API 对象 ——

export const authApi = {
  /** POST /token 登录获取 JWT。 */
  login: async (username: string, password: string): Promise<TokenResponse> => {
    const formData = new URLSearchParams();
    formData.append('username', username);
    formData.append('password', password);
    const resp = await axios.post<TokenResponse>(`${BASE_URL}/token`, formData, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    });
    return resp.data;
  },
};

export const userApi = {
  /** 获取当前用户信息。 */
  me: (): Promise<User> => api.get<User>('/api/system/v1/users/me').then((r) => r.data),
  /** 获取用户列表（仅 admin）。 */
  list: (): Promise<User[]> =>
    api.get<User[]>('/api/system/v1/users').then((r) => r.data),
  /** 获取单个用户详情（仅 admin）。 */
  get: (id: number): Promise<User> =>
    api.get<User>(`/api/system/v1/users/${id}`).then((r) => r.data),
  /** 创建用户（仅 admin）。 */
  create: (data: UserCreate): Promise<User> =>
    api.post<User>('/api/system/v1/users', data).then((r) => r.data),
  /** 更新用户。 */
  update: (id: number, data: UserUpdate): Promise<User> =>
    api.put<User>(`/api/system/v1/users/${id}`, data).then((r) => r.data),
  /** 删除用户（仅 admin）。 */
  delete: (id: number): Promise<void> =>
    api.delete(`/api/system/v1/users/${id}`).then(() => undefined),
  /** 重新生成用户的 API Token（仅 admin）。 */
  regenerateToken: (id: number): Promise<User> =>
    api.post<User>(`/api/system/v1/users/${id}/regenerate-token`).then((r) => r.data),
};

export const spaceApi = {
  /** 获取 Space 列表。 */
  list: (): Promise<Space[]> =>
    api.get<Space[]>('/api/kvstore/v1/spaces').then((r) => r.data),
  /** 获取单个 Space 详情。 */
  get: (id: number): Promise<Space> =>
    api.get<Space>(`/api/kvstore/v1/spaces/${id}`).then((r) => r.data),
  /** 创建 Space。 */
  create: (data: SpaceCreate): Promise<Space> =>
    api.post<Space>('/api/kvstore/v1/spaces', data).then((r) => r.data),
  /** 更新 Space。 */
  update: (id: number, data: SpaceUpdate): Promise<Space> =>
    api.put<Space>(`/api/kvstore/v1/spaces/${id}`, data).then((r) => r.data),
  /** 删除 Space（级联删除其 KV）。 */
  delete: (id: number): Promise<void> =>
    api.delete(`/api/kvstore/v1/spaces/${id}`).then(() => undefined),
};

export const kvApi = {
  /** 获取 KV 列表（支持搜索，全量返回，前端排序）。 */
  list: (
    spaceId: number,
    params?: { search?: string }
  ): Promise<KvEntry[]> =>
    api
      .get<KvEntry[]>(`/api/kvstore/v1/spaces/${spaceId}/keys`, { params })
      .then((r) => r.data),
  /** 获取单个 KV。 */
  get: (spaceId: number, key: string): Promise<KvEntry> =>
    api
      .get<KvEntry>(`/api/kvstore/v1/spaces/${spaceId}/keys/${encodeURIComponent(key)}`)
      .then((r) => r.data),
  /** 创建 KV。 */
  create: (spaceId: number, data: KvCreate): Promise<KvEntry> =>
    api
      .post<KvEntry>(`/api/kvstore/v1/spaces/${spaceId}/keys`, data)
      .then((r) => r.data),
  /** 更新 KV。 */
  update: (spaceId: number, key: string, data: KvUpdate): Promise<KvEntry> =>
    api
      .put<KvEntry>(
        `/api/kvstore/v1/spaces/${spaceId}/keys/${encodeURIComponent(key)}`,
        data
      )
      .then((r) => r.data),
  /** 删除 KV。 */
  delete: (spaceId: number, key: string): Promise<void> =>
    api
      .delete(
        `/api/kvstore/v1/spaces/${spaceId}/keys/${encodeURIComponent(key)}`
      )
      .then(() => undefined),
  /** 批量导入 KV。返回 {imported, skipped, overwritten}。 */
  import: (
    spaceId: number,
    data: KvImportRequest
  ): Promise<{ imported: number; skipped: number; overwritten: number }> =>
    api
      .post<{ imported: number; skipped: number; overwritten: number }>(
        `/api/kvstore/v1/spaces/${spaceId}/keys/import`,
        data
      )
      .then((r) => r.data),
  /** 导出 Space 的所有 KV。 */
  export: (spaceId: number): Promise<KvEntry[]> =>
    api
      .get<KvEntry[]>(`/api/kvstore/v1/spaces/${spaceId}/keys/export`)
      .then((r) => r.data),
};

// —— CrownFlow ——

export const crownFlowApi = {
  // Categories
  getCategories: (): Promise<CfCategory[]> =>
    api.get<CfCategory[]>('/api/crownflow/v1/categories').then((r) => r.data),
  createCategory: (data: CfCategoryCreate): Promise<CfCategory> =>
    api.post<CfCategory>('/api/crownflow/v1/categories', data).then((r) => r.data),
  updateCategory: (id: number, data: CfCategoryUpdate): Promise<CfCategory> =>
    api.put<CfCategory>(`/api/crownflow/v1/categories/${id}`, data).then((r) => r.data),
  deleteCategory: (id: number): Promise<void> =>
    api.delete(`/api/crownflow/v1/categories/${id}`).then(() => undefined),

  // Members
  getMembers: (params?: {
    page?: number; page_size?: number; keyword?: string;
    category_id?: number; status?: string; sort_by?: string; order?: string;
  }): Promise<CfMemberListResponse> =>
    api.get<CfMemberListResponse>('/api/crownflow/v1/members', { params }).then((r) => r.data),
  getMember: (id: number): Promise<CfMember> =>
    api.get<CfMember>(`/api/crownflow/v1/members/${id}`).then((r) => r.data),
  createMember: (data: CfMemberCreate): Promise<CfMember> =>
    api.post<CfMember>('/api/crownflow/v1/members', data).then((r) => r.data),
  updateMember: (id: number, data: CfMemberUpdate): Promise<CfMember> =>
    api.put<CfMember>(`/api/crownflow/v1/members/${id}`, data).then((r) => r.data),
  deleteMember: (id: number): Promise<void> =>
    api.delete(`/api/crownflow/v1/members/${id}`).then(() => undefined),

  // Subscriptions
  getSubscriptions: (memberId: number, params?: Record<string, unknown>): Promise<{ items: CfSubscription[]; total: number }> =>
    api.get(`/api/crownflow/v1/members/${memberId}/subscriptions`, { params }).then((r) => r.data),
  createSubscription: (memberId: number, data: CfSubscriptionCreate): Promise<CfSubscription> =>
    api.post(`/api/crownflow/v1/members/${memberId}/subscriptions`, data).then((r) => r.data),
  updateSubscription: (id: number, data: CfSubscriptionUpdate): Promise<CfSubscription> =>
    api.put(`/api/crownflow/v1/subscriptions/${id}`, data).then((r) => r.data),
  deleteSubscription: (id: number): Promise<void> =>
    api.delete(`/api/crownflow/v1/subscriptions/${id}`).then(() => undefined),

  // Stats
  getOverview: (): Promise<CfOverview> =>
    api.get<CfOverview>('/api/crownflow/v1/stats/overview').then((r) => r.data),
  getSpending: (params: { start_date: string; end_date: string }): Promise<CfSpending> =>
    api.get<CfSpending>('/api/crownflow/v1/stats/spending', { params }).then((r) => r.data),
  getCategorySummary: (): Promise<CfCategorySummary> =>
    api.get<CfCategorySummary>('/api/crownflow/v1/stats/category-summary').then((r) => r.data),
  getTrend: (params: { start_date: string; end_date: string; granularity?: string }): Promise<CfTrend> =>
    api.get<CfTrend>('/api/crownflow/v1/stats/trend', { params }).then((r) => r.data),

  // Reminders
  getUpcoming: (): Promise<CfReminderList> =>
    api.get<CfReminderList>('/api/crownflow/v1/reminders/upcoming').then((r) => r.data),
  getAllReminders: (): Promise<CfReminderList> =>
    api.get<CfReminderList>('/api/crownflow/v1/reminders/all').then((r) => r.data),
};

// ============================================================
// Metrics API
// ============================================================

export const metricsApi = {
  // Rules CRUD
  listRules: (params?: { page?: number; page_size?: number; enabled?: boolean }): Promise<MetricAlertRuleList> =>
    api.get<MetricAlertRuleList>('/api/metrics/v1/rules', { params }).then((r) => r.data),
  getRule: (id: number): Promise<MetricAlertRule> =>
    api.get<MetricAlertRule>(`/api/metrics/v1/rules/${id}`).then((r) => r.data),
  createRule: (data: MetricAlertRuleCreate): Promise<MetricAlertRule> =>
    api.post<MetricAlertRule>('/api/metrics/v1/rules', data).then((r) => r.data),
  updateRule: (id: number, data: MetricAlertRuleUpdate): Promise<MetricAlertRule> =>
    api.put<MetricAlertRule>(`/api/metrics/v1/rules/${id}`, data).then((r) => r.data),
  deleteRule: (id: number): Promise<void> =>
    api.delete(`/api/metrics/v1/rules/${id}`).then((r) => r.data),
  toggleRule: (id: number): Promise<MetricAlertRule> =>
    api.patch<MetricAlertRule>(`/api/metrics/v1/rules/${id}/toggle`).then((r) => r.data),
  getRuleState: (id: number): Promise<MetricRuleState> =>
    api.get<MetricRuleState>(`/api/metrics/v1/rules/${id}/state`).then((r) => r.data),

  // Events
  listEvents: (params?: { page?: number; page_size?: number; rule_id?: number; state?: string }): Promise<MetricAlertEventList> =>
    api.get<MetricAlertEventList>('/api/metrics/v1/events', { params }).then((r) => r.data),

  // Pipeline
  getPipelineStats: (): Promise<MetricPipelineStats> =>
    api.get<MetricPipelineStats>('/api/metrics/v1/pipeline/stats').then((r) => r.data),
  scalePipeline: (data: { producers?: number; consumers?: number }): Promise<{ ok: boolean }> =>
    api.post<{ ok: boolean }>('/api/metrics/v1/pipeline/scale', data).then((r) => r.data),

  // Query
  query: (query: string): Promise<MetricQueryResponse> =>
    api.post<MetricQueryResponse>('/api/metrics/v1/query', { query }).then((r) => r.data),
  queryRange: (data: { query: string; start: string; end: string; step: string }): Promise<MetricQueryResponse> =>
    api.post<MetricQueryResponse>('/api/metrics/v1/query_range', data).then((r) => r.data),
  labelValues: (label: string): Promise<{ values: string[] }> =>
    api.get<{ values: string[] }>(`/api/metrics/v1/labels/${label}/values`).then((r) => r.data),
  metricNames: (): Promise<{ values: string[] }> =>
    api.get<{ values: string[] }>('/api/metrics/v1/metric_names').then((r) => r.data),

  // Dashboard
  getOverview: (): Promise<MetricDashboardOverview> =>
    api.get<MetricDashboardOverview>('/api/metrics/v1/dashboard/overview').then((r) => r.data),
  getTraffic: (hours?: number): Promise<MetricQueryResponse> =>
    api.get<MetricQueryResponse>('/api/metrics/v1/dashboard/traffic', { params: { hours } }).then((r) => r.data),
  getLatency: (hours?: number): Promise<MetricQueryResponse> =>
    api.get<MetricQueryResponse>('/api/metrics/v1/dashboard/latency', { params: { hours } }).then((r) => r.data),

  // Metric metadata
  getAllLabels: (): Promise<{ values: string[] }> =>
    api.get<{ values: string[] }>('/api/metrics/v1/labels').then((r) => r.data),
  getMetricSeries: (metricName: string): Promise<{ series: Record<string, string>[] }> =>
    api.get<{ series: Record<string, string>[] }>(`/api/metrics/v1/metrics/${encodeURIComponent(metricName)}/series`).then((r) => r.data),
  getMetricValue: (metricName: string): Promise<{ results: { metric: Record<string, string>; value: [number, string] }[] }> =>
    api.get<{ results: { metric: Record<string, string>; value: [number, string] }[] }>(`/api/metrics/v1/metrics/${encodeURIComponent(metricName)}/value`).then((r) => r.data),
  getMetricLabels: (metricName: string): Promise<{ values: string[] }> =>
    api.get<{ values: string[] }>(`/api/metrics/v1/metrics/${encodeURIComponent(metricName)}/labels`).then((r) => r.data),

  // Custom Dashboards
  listDashboards: (): Promise<MetricDashboard[]> =>
    api.get<MetricDashboard[]>('/api/metrics/v1/dashboards').then((r) => r.data),
  getDashboard: (id: number): Promise<MetricDashboardDetail> =>
    api.get<MetricDashboardDetail>(`/api/metrics/v1/dashboards/${id}`).then((r) => r.data),
  createDashboard: (data: MetricDashboardCreate): Promise<MetricDashboard> =>
    api.post<MetricDashboard>('/api/metrics/v1/dashboards', data).then((r) => r.data),
  updateDashboard: (id: number, data: MetricDashboardUpdate): Promise<MetricDashboard> =>
    api.put<MetricDashboard>(`/api/metrics/v1/dashboards/${id}`, data).then((r) => r.data),
  deleteDashboard: (id: number): Promise<void> =>
    api.delete(`/api/metrics/v1/dashboards/${id}`).then((r) => r.data),

  // Panels
  createPanel: (dashboardId: number, data: MetricPanelCreate): Promise<MetricPanel> =>
    api.post<MetricPanel>('/api/metrics/v1/panels', data, { params: { dashboard_id: dashboardId } }).then((r) => r.data),
  updatePanel: (id: number, data: MetricPanelUpdate): Promise<MetricPanel> =>
    api.put<MetricPanel>(`/api/metrics/v1/panels/${id}`, data).then((r) => r.data),
  deletePanel: (id: number): Promise<void> =>
    api.delete(`/api/metrics/v1/panels/${id}`).then((r) => r.data),
};

// ============================================================
// Storage API
// ============================================================

export const fileApi = {
  /** 列出文件（支持搜索 + 分页）。 */
  list: (params?: {
    search?: string;
    page?: number;
    page_size?: number;
    user_id?: number;
  }): Promise<FileListResponse> =>
    api.get<FileListResponse>('/api/storage/v1/files', { params }).then((r) => r.data),
  /** 上传文件（multipart/form-data）。 */
  upload: (
    file: Blob,
    description?: string
  ): Promise<FileEntry> => {
    const form = new FormData();
    form.append('file', file);
    if (description) form.append('description', description);
    return api
      .post<FileEntry>('/api/storage/v1/files', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },
  /** 获取文件元信息。 */
  get: (id: number): Promise<FileEntry> =>
    api.get<FileEntry>(`/api/storage/v1/files/${id}`).then((r) => r.data),
  /** 下载文件内容（返回 Blob）。 */
  download: (id: number): Promise<Blob> =>
    api
      .get(`/api/storage/v1/files/${id}/download`, { responseType: 'blob' })
      .then((r) => r.data),
  /** 重命名 / 改描述。 */
  update: (id: number, data: FileUpdate): Promise<FileEntry> =>
    api.put<FileEntry>(`/api/storage/v1/files/${id}`, data).then((r) => r.data),
  /** 删除文件。 */
  delete: (id: number): Promise<void> =>
    api.delete(`/api/storage/v1/files/${id}`).then(() => undefined),
  /** 获取当前用户配额用量。 */
  getQuota: (): Promise<FileQuota> =>
    api.get<FileQuota>('/api/storage/v1/quota').then((r) => r.data),
};

// ============================================================
// Notification — Email API
// ============================================================

export const emailApi = {
  /** 发送一封邮件（写发送日志 + 调 SMTP/DryRun）。 */
  send: (data: EmailSendRequest): Promise<EmailLog> =>
    api.post<EmailLog>('/api/notification/v1/emails', data).then((r) => r.data),
  /** 列出邮件发送日志（分页 + status 过滤，时间倒序）。 */
  list: (params?: {
    page?: number;
    page_size?: number;
    status?: 'pending' | 'sent' | 'failed';
  }): Promise<EmailListResponse> =>
    api
      .get<EmailListResponse>('/api/notification/v1/emails', { params })
      .then((r) => r.data),
  /** 获取单条日志详情。 */
  get: (id: number): Promise<EmailLog> =>
    api.get<EmailLog>(`/api/notification/v1/emails/${id}`).then((r) => r.data),
  /** 基于已有日志重发（生成新日志）。 */
  resend: (id: number): Promise<EmailLog> =>
    api
      .post<EmailLog>(`/api/notification/v1/emails/${id}/resend`)
      .then((r) => r.data),
  /** 删除日志（仅 admin）。 */
  delete: (id: number): Promise<void> =>
    api.delete(`/api/notification/v1/emails/${id}`).then(() => undefined),
};

// ============================================================
// Crypto — 加密保险库
// ============================================================

export const cryptoVaultApi = {
  /** 列出当前用户的保险库记录（不含明文）。 */
  list: (): Promise<CryptoVaultRecord[]> =>
    api.get<CryptoVaultRecord[]>('/api/crypto/v1/vault/records').then((r) => r.data),
  /** 创建保险库记录。 */
  create: (data: CryptoVaultRecordCreate): Promise<CryptoVaultRecord> =>
    api.post<CryptoVaultRecord>('/api/crypto/v1/vault/records', data).then((r) => r.data),
  /** 获取单条记录元数据（不含明文）。 */
  get: (id: number): Promise<CryptoVaultRecord> =>
    api.get<CryptoVaultRecord>(`/api/crypto/v1/vault/records/${id}`).then((r) => r.data),
  /** 复制记录明文到剪贴板。 */
  copy: (id: number): Promise<CryptoVaultRecordCopyResponse> =>
    api.post<CryptoVaultRecordCopyResponse>(`/api/crypto/v1/vault/records/${id}/copy`).then((r) => r.data),
  /** 更新保险库记录。 */
  update: (id: number, data: CryptoVaultRecordUpdate): Promise<CryptoVaultRecord> =>
    api.put<CryptoVaultRecord>(`/api/crypto/v1/vault/records/${id}`, data).then((r) => r.data),
  /** 删除保险库记录。 */
  delete: (id: number): Promise<void> =>
    api.delete(`/api/crypto/v1/vault/records/${id}`).then(() => undefined),
};

// ============================================================
// Crypto — 工具箱
// ============================================================

export const cryptoToolsApi = {
  /** Fernet 加密。 */
  encrypt: (data: CryptoToolEncryptRequest): Promise<CryptoToolEncryptResponse> =>
    api.post<CryptoToolEncryptResponse>('/api/crypto/v1/tools/encrypt', data).then((r) => r.data),
  /** Fernet 解密。 */
  decrypt: (data: CryptoToolDecryptRequest): Promise<CryptoToolDecryptResponse> =>
    api.post<CryptoToolDecryptResponse>('/api/crypto/v1/tools/decrypt', data).then((r) => r.data),
  /** SHA-256 哈希。 */
  hash: (data: CryptoToolHashRequest): Promise<CryptoToolHashResponse> =>
    api.post<CryptoToolHashResponse>('/api/crypto/v1/tools/hash', data).then((r) => r.data),
  /** HMAC-SHA256 签名。 */
  sign: (data: CryptoToolSignRequest): Promise<CryptoToolSignResponse> =>
    api.post<CryptoToolSignResponse>('/api/crypto/v1/tools/sign', data).then((r) => r.data),
  /** HMAC-SHA256 验签。 */
  verify: (data: CryptoToolVerifyRequest): Promise<CryptoToolVerifyResponse> =>
    api.post<CryptoToolVerifyResponse>('/api/crypto/v1/tools/verify', data).then((r) => r.data),
  /** 生成 Fernet 密钥。 */
  generateKey: (): Promise<CryptoToolGenerateKeyResponse> =>
    api.post<CryptoToolGenerateKeyResponse>('/api/crypto/v1/tools/generate-key').then((r) => r.data),
  /** 生成随机 Token。 */
  generateToken: (data?: CryptoToolGenerateTokenRequest): Promise<CryptoToolGenerateTokenResponse> =>
    api.post<CryptoToolGenerateTokenResponse>('/api/crypto/v1/tools/generate-token', data ?? {}).then((r) => r.data),
};

export default api;
