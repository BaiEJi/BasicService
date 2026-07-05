/**
 * Metrics 大盘详情页。
 *
 * 展示某大盘的所有 Panel（网格布局），
 * 支持添加/编辑/删除 Panel，全局时间范围控制。
 */

import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ResponsiveContainer, LineChart, Line, AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip as RTooltip,
} from 'recharts';
import { ArrowLeft, Plus, Pencil, Trash2, Settings } from 'lucide-react';

import { GlassCard, GlassCardContent } from '@/components/ui/glass-card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
} from '@/components/ui/dialog';
import { TimeRangePicker, computeTimeRange } from '@/components/metrics/TimeRangePicker';
import {
  useDashboard, useCreatePanel, useUpdatePanel, useDeletePanel,
  useUpdateDashboard, useMetricQueryRange,
} from '@/hooks/queries';
import type { MetricPanel, MetricPanelCreate } from '@/types';

const TOOLTIP_STYLE = {
  backgroundColor: 'var(--card)',
  border: '1px solid var(--border)',
  borderRadius: '8px',
  fontSize: '12px',
};
const COLORS = ['var(--primary)', '#f59e0b', '#10b981', '#8b5cf6', '#ef4444', '#06b6d4'];
const CHART_TYPES = [
  { value: 'line', label: '折线图' },
  { value: 'area', label: '面积图' },
  { value: 'bar', label: '柱状图' },
  { value: 'stat', label: '单值' },
];

export default function DashboardView() {
  const { id } = useParams<{ id: string }>();
  const dashboardId = Number(id);
  const navigate = useNavigate();

  const { data: dashboard, isLoading } = useDashboard(dashboardId);
  const createPanelMut = useCreatePanel();
  const updatePanelMut = useUpdatePanel();
  const deletePanelMut = useDeletePanel();
  const updateDashboardMut = useUpdateDashboard();

  const [timeRange, setTimeRange] = useState({ preset: '1h', start: '', end: '', step: '1m' });
  const [panelDialogOpen, setPanelDialogOpen] = useState(false);
  const [editingPanel, setEditingPanel] = useState<MetricPanel | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [dashForm, setDashForm] = useState({ name: '', description: '', time_range: '1h', step: '1m' });

  const [panelForm, setPanelForm] = useState<MetricPanelCreate>({
    title: '', query: '', chart_type: 'line',
  });

  function openCreatePanel() {
    setEditingPanel(null);
    setPanelForm({ title: '', query: '', chart_type: 'line' });
    setPanelDialogOpen(true);
  }

  function openEditPanel(p: MetricPanel) {
    setEditingPanel(p);
    setPanelForm({ title: p.title, query: p.query, chart_type: p.chart_type });
    setPanelDialogOpen(true);
  }

  async function handlePanelSubmit() {
    if (editingPanel) {
      await updatePanelMut.mutateAsync({ id: editingPanel.id, data: panelForm });
    } else {
      await createPanelMut.mutateAsync({ dashboardId, data: panelForm });
    }
    setPanelDialogOpen(false);
  }

  function openSettings() {
    if (dashboard) {
      setDashForm({
        name: dashboard.name,
        description: dashboard.description ?? '',
        time_range: dashboard.time_range,
        step: dashboard.step,
      });
      setSettingsOpen(true);
    }
  }

  async function handleSettingsSubmit() {
    await updateDashboardMut.mutateAsync({ id: dashboardId, data: dashForm });
    setSettingsOpen(false);
  }

  if (isLoading) return <Skeleton className="h-96" />;
  if (!dashboard) return <div className="p-8 text-center text-[var(--muted-foreground)]">大盘不存在</div>;

  const effectiveRange = computeTimeRange(timeRange);

  return (
    <div className="space-y-6">
      {/* 顶部：返回 + 标题 + 设置 */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="sm" onClick={() => navigate('/metrics/dashboards')}>
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div>
            <h1 className="text-2xl font-bold">{dashboard.name}</h1>
            {dashboard.description && (
              <p className="text-sm text-[var(--muted-foreground)]">{dashboard.description}</p>
            )}
          </div>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={openSettings}>
            <Settings className="mr-1 h-4 w-4" /> 设置
          </Button>
          <Button size="sm" onClick={openCreatePanel}>
            <Plus className="mr-1 h-4 w-4" /> 添加 Panel
          </Button>
        </div>
      </div>

      {/* 时间范围 */}
      <TimeRangePicker value={timeRange} onChange={setTimeRange} />

      {/* Panel 网格 */}
      {dashboard.panels.length > 0 ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {dashboard.panels.map((panel) => (
            <PanelCard
              key={panel.id}
              panel={panel}
              start={effectiveRange?.start ?? ''}
              end={effectiveRange?.end ?? ''}
              step={effectiveRange?.step ?? '1m'}
              onEdit={() => openEditPanel(panel)}
              onDelete={() => {
                if (confirm(`删除 Panel「${panel.title}」？`)) deletePanelMut.mutate(panel.id);
              }}
            />
          ))}
        </div>
      ) : (
        <GlassCard>
          <GlassCardContent className="flex h-48 items-center justify-center p-5">
            <div className="text-center">
              <Plus className="mx-auto mb-2 h-8 w-8 opacity-20" />
              <p className="text-sm text-[var(--muted-foreground)]">点击「添加 Panel」创建第一个图表</p>
            </div>
          </GlassCardContent>
        </GlassCard>
      )}

      {/* Panel Dialog */}
      <Dialog open={panelDialogOpen} onOpenChange={setPanelDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{editingPanel ? '编辑 Panel' : '添加 Panel'}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">标题</label>
              <Input
                value={panelForm.title}
                onChange={(e) => setPanelForm({ ...panelForm, title: e.target.value })}
                placeholder="QPS 趋势"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">PromQL</label>
              <Input
                value={panelForm.query}
                onChange={(e) => setPanelForm({ ...panelForm, query: e.target.value })}
                placeholder="sum(rate(http_requests_total[5m]))"
                className="font-mono text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">图表类型</label>
              <select
                value={panelForm.chart_type}
                onChange={(e) => setPanelForm({ ...panelForm, chart_type: e.target.value as MetricPanelCreate['chart_type'] })}
                className="w-full rounded border border-[var(--border)] bg-[var(--card)] px-3 py-2 text-sm"
              >
                {CHART_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>{t.label}</option>
                ))}
              </select>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setPanelDialogOpen(false)}>取消</Button>
            <Button
              onClick={handlePanelSubmit}
              disabled={!panelForm.title.trim() || !panelForm.query.trim()}
            >
              保存
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* 大盘设置 Dialog */}
      <Dialog open={settingsOpen} onOpenChange={setSettingsOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>大盘设置</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">名称</label>
              <Input value={dashForm.name} onChange={(e) => setDashForm({ ...dashForm, name: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">描述</label>
              <Input value={dashForm.description} onChange={(e) => setDashForm({ ...dashForm, description: e.target.value })} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">默认时间范围</label>
                <Input value={dashForm.time_range} onChange={(e) => setDashForm({ ...dashForm, time_range: e.target.value })} placeholder="1h" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">默认步长</label>
                <Input value={dashForm.step} onChange={(e) => setDashForm({ ...dashForm, step: e.target.value })} placeholder="1m" />
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setSettingsOpen(false)}>取消</Button>
            <Button onClick={handleSettingsSubmit} disabled={!dashForm.name.trim()}>保存</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function PanelCard({ panel, start, end, step, onEdit, onDelete }: {
  panel: MetricPanel; start: string; end: string; step: string;
  onEdit: () => void; onDelete: () => void;
}) {
  const params = start && end ? { query: panel.query, start, end, step } : null;
  const { data, isLoading } = useMetricQueryRange(params);

  const chartData = (() => {
    if (!data?.results?.length) return [];
    const allPoints = new Map<number, Record<string, number | string>>();
    for (let i = 0; i < data.results.length; i++) {
      const series = data.results[i];
      const label = series.metric.__name__ || `s${i}`;
      for (const [ts, val] of series.values || []) {
        const k = ts as number;
        if (!allPoints.has(k)) allPoints.set(k, { time: k });
        allPoints.get(k)![label] = parseFloat(val as string) || 0;
      }
    }
    return Array.from(allPoints.entries())
      .sort(([a], [b]) => a - b)
      .map(([_, v]) => ({
        ...v,
        time: new Date(v.time as number * 1000).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }),
      })) as Array<Record<string, string | number>>;
  })();

  const seriesKeys = data?.results?.map((s, i) => s.metric.__name__ || `s${i}`) ?? [];
  const statValue = chartData.length > 0 && seriesKeys.length > 0
    ? (chartData[chartData.length - 1][seriesKeys[0]] as number)
    : null;

  return (
    <GlassCard>
      <GlassCardContent className="p-4">
        <div className="mb-3 flex items-center justify-between">
          <h4 className="text-sm font-medium">{panel.title}</h4>
          <div className="flex gap-1">
            <Button variant="ghost" size="sm" onClick={onEdit}>
              <Pencil className="h-3 w-3" />
            </Button>
            <Button variant="ghost" size="sm" onClick={onDelete}>
              <Trash2 className="h-3 w-3" />
            </Button>
          </div>
        </div>

        {isLoading ? (
          <Skeleton className="h-48" />
        ) : panel.chart_type === 'stat' ? (
          <div className="flex h-48 items-center justify-center">
            <span className="text-4xl font-bold">
              {statValue !== null ? statValue.toFixed(2) : '—'}
            </span>
          </div>
        ) : chartData.length > 0 ? (
          <div style={{ width: '100%', height: 200 }}>
            <ResponsiveContainer>
              {panel.chart_type === 'area' ? (
                <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -16, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="time" tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} />
                  <YAxis tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} />
                  <RTooltip contentStyle={TOOLTIP_STYLE} />
                  {seriesKeys.map((key, i) => (
                    <Area key={key} type="monotone" dataKey={key}
                      stroke={COLORS[i % COLORS.length]} fill={COLORS[i % COLORS.length]} fillOpacity={0.2}
                      strokeWidth={2} />
                  ))}
                </AreaChart>
              ) : panel.chart_type === 'bar' ? (
                <BarChart data={chartData} margin={{ top: 4, right: 4, left: -16, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="time" tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} />
                  <YAxis tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} />
                  <RTooltip contentStyle={TOOLTIP_STYLE} />
                  {seriesKeys.map((key, i) => (
                    <Bar key={key} dataKey={key} fill={COLORS[i % COLORS.length]} />
                  ))}
                </BarChart>
              ) : (
                <LineChart data={chartData} margin={{ top: 4, right: 4, left: -16, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="time" tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} />
                  <YAxis tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} />
                  <RTooltip contentStyle={TOOLTIP_STYLE} />
                  {seriesKeys.map((key, i) => (
                    <Line key={key} type="monotone" dataKey={key}
                      stroke={COLORS[i % COLORS.length]} strokeWidth={2} dot={false} />
                  ))}
                </LineChart>
              )}
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="flex h-48 items-center justify-center text-xs text-[var(--muted-foreground)]">
            无数据
          </div>
        )}
      </GlassCardContent>
    </GlassCard>
  );
}
