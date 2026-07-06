/**
 * TanStack Query 数据层。
 *
 * 统一封装所有服务端状态的查询与变更，页面通过这些 hook 消费数据，
 * 无需手写 useEffect + useState 的加载逻辑。query key 采用层级数组约定，
 * 便于按前缀批量失效。
 */

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { userApi, spaceApi, kvApi, crownFlowApi, metricsApi, fileApi, emailApi, cryptoVaultApi } from '@/services/api';
import type {
  User,
  UserCreate,
  UserUpdate,
  Space,
  SpaceCreate,
  SpaceUpdate,
  KvCreate,
  KvUpdate,
  KvImportRequest,
  CfCategoryCreate,
  CfCategoryUpdate,
  CfMemberCreate,
  CfMemberUpdate,
  CfSubscriptionCreate,
  CfSubscriptionUpdate,
  MetricAlertRuleCreate,
  MetricAlertRuleUpdate,
  MetricDashboardCreate,
  MetricDashboardUpdate,
  MetricPanelCreate,
  MetricPanelUpdate,
  FileUpdate,
  EmailSendRequest,
  CryptoVaultRecordCreate,
  CryptoVaultRecordUpdate,
} from '@/types';

// —— Query Key 约定 ——

export const qk = {
  me: ['me'] as const,
  users: ['users'] as const,
  spaces: ['spaces'] as const,
  space: (id: number) => ['space', id] as const,
  keys: (spaceId: number, search: string) =>
    ['keys', spaceId, { search }] as const,
  cf: {
    categories: ['cf', 'categories'] as const,
    members: (params?: Record<string, unknown>) => ['cf', 'members', params] as const,
    member: (id: number) => ['cf', 'member', id] as const,
    overview: ['cf', 'overview'] as const,
    spending: (params: Record<string, unknown>) => ['cf', 'spending', params] as const,
    catSummary: ['cf', 'category-summary'] as const,
    trend: (params: Record<string, unknown>) => ['cf', 'trend', params] as const,
    upcoming: ['cf', 'upcoming'] as const,
  },
  metrics: {
    rules: (params?: Record<string, unknown>) => ['metrics', 'rules', params] as const,
    rule: (id: number) => ['metrics', 'rule', id] as const,
    events: (params?: Record<string, unknown>) => ['metrics', 'events', params] as const,
    overview: ['metrics', 'overview'] as const,
    pipeline: ['metrics', 'pipeline'] as const,
    query: (query: string) => ['metrics', 'query', query] as const,
    queryRange: (params: Record<string, unknown>) => ['metrics', 'queryRange', params] as const,
    traffic: (hours: number) => ['metrics', 'traffic', hours] as const,
    latency: (hours: number) => ['metrics', 'latency', hours] as const,
    dashboards: ['metrics', 'dashboards'] as const,
    dashboard: (id: number) => ['metrics', 'dashboard', id] as const,
    metricValue: (name: string) => ['metrics', 'metricValue', name] as const,
    metricSeries: (name: string) => ['metrics', 'metricSeries', name] as const,
    metricLabels: (name: string) => ['metrics', 'metricLabels', name] as const,
    allLabels: ['metrics', 'allLabels'] as const,
    allMetricNames: ['metrics', 'allMetricNames'] as const,
  },
  storage: {
    files: (params?: Record<string, unknown>) => ['storage', 'files', params] as const,
    quota: ['storage', 'quota'] as const,
  },
  notification: {
    emails: (params?: Record<string, unknown>) =>
      ['notification', 'emails', params] as const,
    email: (id: number) => ['notification', 'email', id] as const,
  },
  cryptoVault: {
    records: ['crypto', 'vault', 'records'] as const,
    record: (id: number) => ['crypto', 'vault', 'record', id] as const,
  },
};

// —— 当前用户 ——

/** 获取当前登录用户信息（启用了错误静默，401 由 axios 拦截器统一处理）。 */
export function useMe() {
  return useQuery({
    queryKey: qk.me,
    queryFn: () => userApi.me(),
    retry: false,
  });
}

// —— 用户管理（admin）——

/** 用户列表。 */
export function useUsers() {
  return useQuery({
    queryKey: qk.users,
    queryFn: () => userApi.list(),
  });
}

/** 创建用户。 */
export function useCreateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: UserCreate) => userApi.create(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.users }),
  });
}

/** 更新用户。 */
export function useUpdateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: UserUpdate }) =>
      userApi.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.users });
      qc.invalidateQueries({ queryKey: qk.me });
    },
  });
}

/** 删除用户。 */
export function useDeleteUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => userApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.users }),
  });
}

/** 重新生成用户 API Token。 */
export function useRegenerateToken() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => userApi.regenerateToken(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.users }),
  });
}

// —— Space ——

/** Space 列表。 */
export function useSpaces() {
  return useQuery({
    queryKey: qk.spaces,
    queryFn: () => spaceApi.list(),
  });
}

/** 单个 Space 详情，并配置 hover 预取所需的稳定 queryFn。 */
export function useSpace(id: number) {
  return useQuery({
    queryKey: qk.space(id),
    queryFn: () => spaceApi.get(id),
    enabled: !!id,
  });
}

/** 预取单个 Space（用于列表 hover）。 */
export function usePrefetchSpace() {
  const qc = useQueryClient();
  return (id: number) =>
    qc.prefetchQuery({
      queryKey: qk.space(id),
      queryFn: () => spaceApi.get(id),
      staleTime: 10_000,
    });
}

/** 创建 Space。 */
export function useCreateSpace() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: SpaceCreate) => spaceApi.create(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.spaces }),
  });
}

/** 更新 Space。 */
export function useUpdateSpace() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: SpaceUpdate }) =>
      spaceApi.update(id, data),
    onSuccess: (updated: Space) => {
      qc.invalidateQueries({ queryKey: qk.spaces });
      qc.invalidateQueries({ queryKey: qk.space(updated.id) });
    },
  });
}

/** 删除 Space。 */
export function useDeleteSpace() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => spaceApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.spaces }),
  });
}

// —— KV ——

/** KV 列表（带搜索，全量返回，前端排序）。 */
export function useKeys(
  spaceId: number,
  search: string,
) {
  return useQuery({
    queryKey: qk.keys(spaceId, search),
    queryFn: () => kvApi.list(spaceId, { search }),
    enabled: !!spaceId,
  });
}

/** 创建 KV。 */
export function useCreateKey(spaceId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: KvCreate) => kvApi.create(spaceId, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['keys', spaceId] }),
  });
}

/** 更新 KV。 */
export function useUpdateKey(spaceId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ key, data }: { key: string; data: KvUpdate }) =>
      kvApi.update(spaceId, key, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['keys', spaceId] }),
  });
}

/** 删除 KV。 */
export function useDeleteKey(spaceId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (key: string) => kvApi.delete(spaceId, key),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['keys', spaceId] }),
  });
}

/** 批量导入 KV。 */
export function useImportKeys(spaceId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: KvImportRequest) => kvApi.import(spaceId, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['keys', spaceId] }),
  });
}

/** 导出 Space 全部 KV。 */
export function useExportKeys(spaceId: number) {
  return useMutation({
    mutationFn: () => kvApi.export(spaceId),
  });
}

// —— 便于组件引用的类型导出 ——

export type { User, Space };

// ============================================================
// CrownFlow
// ============================================================

// — Queries —

export function useCfCategories() {
  return useQuery({ queryKey: qk.cf.categories, queryFn: () => crownFlowApi.getCategories() });
}

export function useCfMembers(params?: { page?: number; page_size?: number; keyword?: string; category_id?: number; status?: string; sort_by?: string; order?: string }) {
  return useQuery({ queryKey: qk.cf.members(params), queryFn: () => crownFlowApi.getMembers(params) });
}

export function useCfMember(id: number) {
  return useQuery({ queryKey: qk.cf.member(id), queryFn: () => crownFlowApi.getMember(id), enabled: !!id });
}

export function useCfOverview() {
  return useQuery({ queryKey: qk.cf.overview, queryFn: () => crownFlowApi.getOverview() });
}

export function useCfCategorySummary() {
  return useQuery({ queryKey: qk.cf.catSummary, queryFn: () => crownFlowApi.getCategorySummary() });
}

export function useCfSpending(params: { start_date: string; end_date: string }) {
  return useQuery({ queryKey: qk.cf.spending(params), queryFn: () => crownFlowApi.getSpending(params) });
}

export function useCfTrend(params: { start_date: string; end_date: string; granularity?: string }) {
  return useQuery({ queryKey: qk.cf.trend(params), queryFn: () => crownFlowApi.getTrend(params) });
}

export function useCfUpcoming() {
  return useQuery({ queryKey: qk.cf.upcoming, queryFn: () => crownFlowApi.getUpcoming() });
}

// — Mutations: Categories —

export function useCreateCfCategory() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: CfCategoryCreate) => crownFlowApi.createCategory(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.cf.categories }),
  });
}

export function useUpdateCfCategory() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: CfCategoryUpdate }) => crownFlowApi.updateCategory(id, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.cf.categories }),
  });
}

export function useDeleteCfCategory() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => crownFlowApi.deleteCategory(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.cf.categories }),
  });
}

// — Mutations: Members —

export function useCreateCfMember() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: CfMemberCreate) => crownFlowApi.createMember(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['cf', 'members'] });
      qc.invalidateQueries({ queryKey: qk.cf.overview });
    },
  });
}

export function useUpdateCfMember() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: CfMemberUpdate }) => crownFlowApi.updateMember(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['cf', 'members'] });
      qc.invalidateQueries({ queryKey: ['cf', 'member'] });
    },
  });
}

export function useDeleteCfMember() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => crownFlowApi.deleteMember(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['cf', 'members'] });
      qc.invalidateQueries({ queryKey: qk.cf.overview });
    },
  });
}

// — Mutations: Subscriptions —

export function useCreateCfSubscription() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ memberId, data }: { memberId: number; data: CfSubscriptionCreate }) =>
      crownFlowApi.createSubscription(memberId, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['cf', 'members'] });
      qc.invalidateQueries({ queryKey: ['cf', 'member'] });
      qc.invalidateQueries({ queryKey: qk.cf.overview });
    },
  });
}

export function useUpdateCfSubscription() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: CfSubscriptionUpdate }) =>
      crownFlowApi.updateSubscription(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['cf', 'members'] });
      qc.invalidateQueries({ queryKey: ['cf', 'member'] });
    },
  });
}

export function useDeleteCfSubscription() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => crownFlowApi.deleteSubscription(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['cf', 'members'] });
      qc.invalidateQueries({ queryKey: ['cf', 'member'] });
    },
  });
}

// ============================================================
// Metrics
// ============================================================

// — Queries: Rules —

export function useMetricsRules(params?: { page?: number; page_size?: number; enabled?: boolean }) {
  return useQuery({
    queryKey: qk.metrics.rules(params),
    queryFn: () => metricsApi.listRules(params),
  });
}

export function useMetricsRule(id: number | null) {
  return useQuery({
    queryKey: qk.metrics.rule(id!),
    queryFn: () => metricsApi.getRule(id!),
    enabled: !!id,
  });
}

// — Mutations: Rules —

export function useCreateMetricRule() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: MetricAlertRuleCreate) => metricsApi.createRule(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['metrics', 'rules'] });
    },
  });
}

export function useUpdateMetricRule() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: MetricAlertRuleUpdate }) =>
      metricsApi.updateRule(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['metrics', 'rules'] });
      qc.invalidateQueries({ queryKey: ['metrics', 'rule'] });
    },
  });
}

export function useDeleteMetricRule() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => metricsApi.deleteRule(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['metrics', 'rules'] });
    },
  });
}

export function useToggleMetricRule() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => metricsApi.toggleRule(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['metrics', 'rules'] });
    },
  });
}

// — Queries: Events —

export function useMetricsEvents(params?: { page?: number; page_size?: number; rule_id?: number; state?: string }) {
  return useQuery({
    queryKey: qk.metrics.events(params),
    queryFn: () => metricsApi.listEvents(params),
  });
}

// — Queries: Dashboard —

export function useMetricsOverview() {
  return useQuery({
    queryKey: qk.metrics.overview,
    queryFn: () => metricsApi.getOverview(),
    refetchInterval: 10_000,
  });
}

export function useMetricsTraffic(hours: number = 1) {
  return useQuery({
    queryKey: qk.metrics.traffic(hours),
    queryFn: () => metricsApi.getTraffic(hours),
    refetchInterval: 10_000,
  });
}

export function useMetricsLatency(hours: number = 1) {
  return useQuery({
    queryKey: qk.metrics.latency(hours),
    queryFn: () => metricsApi.getLatency(hours),
    refetchInterval: 10_000,
  });
}

// — Queries: Pipeline —

export function useMetricsPipelineStats() {
  return useQuery({
    queryKey: qk.metrics.pipeline,
    queryFn: () => metricsApi.getPipelineStats(),
    refetchInterval: 5_000,
  });
}

export function useScalePipeline() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: { producers?: number; consumers?: number }) =>
      metricsApi.scalePipeline(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.metrics.pipeline });
    },
  });
}

// — Queries: PromQL Explorer —

export function useMetricQuery(query: string | null) {
  return useQuery({
    queryKey: qk.metrics.query(query || ''),
    queryFn: () => metricsApi.query(query!),
    enabled: !!query,
  });
}

export function useMetricQueryRange(params: { query: string; start: string; end: string; step: string } | null) {
  return useQuery({
    queryKey: qk.metrics.queryRange(params || {}),
    queryFn: () => metricsApi.queryRange(params!),
    enabled: !!params && !!params.query,
  });
}

// — Queries: Metric Metadata —

export function useAllMetricNames() {
  return useQuery({
    queryKey: qk.metrics.allMetricNames,
    queryFn: () => metricsApi.metricNames(),
  });
}

export function useAllLabels() {
  return useQuery({
    queryKey: qk.metrics.allLabels,
    queryFn: () => metricsApi.getAllLabels(),
  });
}

export function useMetricValue(name: string | null) {
  return useQuery({
    queryKey: qk.metrics.metricValue(name || ''),
    queryFn: () => metricsApi.getMetricValue(name!),
    enabled: !!name,
  });
}

export function useMetricSeries(name: string | null) {
  return useQuery({
    queryKey: qk.metrics.metricSeries(name || ''),
    queryFn: () => metricsApi.getMetricSeries(name!),
    enabled: !!name,
  });
}

export function useMetricLabelKeys(name: string | null) {
  return useQuery({
    queryKey: qk.metrics.metricLabels(name || ''),
    queryFn: () => metricsApi.getMetricLabels(name!),
    enabled: !!name,
  });
}

// — Queries: Custom Dashboards —

export function useDashboards() {
  return useQuery({
    queryKey: qk.metrics.dashboards,
    queryFn: () => metricsApi.listDashboards(),
  });
}

export function useDashboard(id: number | null) {
  return useQuery({
    queryKey: qk.metrics.dashboard(id!),
    queryFn: () => metricsApi.getDashboard(id!),
    enabled: !!id,
  });
}

export function useCreateDashboard() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: MetricDashboardCreate) => metricsApi.createDashboard(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.metrics.dashboards });
    },
  });
}

export function useUpdateDashboard() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: MetricDashboardUpdate }) =>
      metricsApi.updateDashboard(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.metrics.dashboards });
      qc.invalidateQueries({ queryKey: ['metrics', 'dashboard'] });
    },
  });
}

export function useDeleteDashboard() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => metricsApi.deleteDashboard(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.metrics.dashboards });
    },
  });
}

export function useCreatePanel() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ dashboardId, data }: { dashboardId: number; data: MetricPanelCreate }) =>
      metricsApi.createPanel(dashboardId, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['metrics', 'dashboard'] });
    },
  });
}

export function useUpdatePanel() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: MetricPanelUpdate }) =>
      metricsApi.updatePanel(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['metrics', 'dashboard'] });
    },
  });
}

export function useDeletePanel() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => metricsApi.deletePanel(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['metrics', 'dashboard'] });
    },
  });
}

// —— Storage 文件存储 ——

/** 文件列表（支持搜索 + 分页）。 */
export function useFiles(params?: { search?: string; page?: number; page_size?: number }) {
  return useQuery({
    queryKey: qk.storage.files(params),
    queryFn: () => fileApi.list(params),
  });
}

/** 当前用户配额用量。 */
export function useFileQuota() {
  return useQuery({
    queryKey: qk.storage.quota,
    queryFn: () => fileApi.getQuota(),
  });
}

/** 上传文件。 */
export function useUploadFile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ file, description }: { file: Blob; description?: string }) =>
      fileApi.upload(file, description),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['storage'] });
    },
  });
}

/** 重命名 / 改描述。 */
export function useUpdateFile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: FileUpdate }) =>
      fileApi.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['storage'] });
    },
  });
}

/** 删除文件。 */
export function useDeleteFile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => fileApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['storage'] });
    },
  });
}

// —— Notification 邮件发送 ——

/** 邮件日志列表（分页 + status 过滤）。 */
export function useEmails(params?: {
  page?: number;
  page_size?: number;
  status?: 'pending' | 'sent' | 'failed';
}) {
  return useQuery({
    queryKey: qk.notification.emails(params),
    queryFn: () => emailApi.list(params),
  });
}

/** 单条邮件日志详情。 */
export function useEmail(id: number | null) {
  return useQuery({
    queryKey: qk.notification.email(id!),
    queryFn: () => emailApi.get(id!),
    enabled: id != null,
  });
}

/** 发送邮件。成功后失效列表。 */
export function useSendEmail() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: EmailSendRequest) => emailApi.send(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['notification', 'emails'] });
    },
  });
}

/** 重发邮件。成功后失效列表。 */
export function useResendEmail() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => emailApi.resend(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['notification', 'emails'] });
    },
  });
}

/** 删除邮件日志（仅 admin）。 */
export function useDeleteEmail() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => emailApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['notification', 'emails'] });
    },
  });
}

// ============================================================
// Crypto — 加密保险库
// ============================================================

/** 当前用户的保险库记录列表。 */
export function useCryptoVaultRecords() {
  return useQuery({
    queryKey: qk.cryptoVault.records,
    queryFn: () => cryptoVaultApi.list(),
  });
}

/** 创建保险库记录。 */
export function useCreateCryptoVaultRecord() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: CryptoVaultRecordCreate) => cryptoVaultApi.create(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.cryptoVault.records });
    },
  });
}

/** 更新保险库记录。 */
export function useUpdateCryptoVaultRecord() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: CryptoVaultRecordUpdate }) =>
      cryptoVaultApi.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.cryptoVault.records });
    },
  });
}

/** 删除保险库记录。 */
export function useDeleteCryptoVaultRecord() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => cryptoVaultApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.cryptoVault.records });
    },
  });
}
