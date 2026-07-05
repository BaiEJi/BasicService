/**
 * Metrics 大盘列表 + 查询探索页。
 *
 * 上半部分：自定义大盘列表（创建/进入/删除）
 * 下半部分：临时 PromQL 查询探索器（灵活时间选择）
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis,
  CartesianGrid, Tooltip as RTooltip,
} from 'recharts';
import { LayoutDashboard, Plus, Play, Trash2, ArrowRight, Clock } from 'lucide-react';

import { GlassCard, GlassCardContent } from '@/components/ui/glass-card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
} from '@/components/ui/dialog';
import { TimeRangePicker, computeTimeRange } from '@/components/metrics/TimeRangePicker';
import {
  useDashboards, useCreateDashboard, useDeleteDashboard,
  useMetricQueryRange,
} from '@/hooks/queries';

const TOOLTIP_STYLE = {
  backgroundColor: 'var(--card)',
  border: '1px solid var(--border)',
  borderRadius: '8px',
  fontSize: '12px',
};

const COLORS = ['var(--primary)', '#f59e0b', '#10b981', '#8b5cf6', '#ef4444', '#06b6d4'];

export default function Dashboards() {
  const navigate = useNavigate();
  const { data: dashboards, isLoading } = useDashboards();
  const createMut = useCreateDashboard();
  const deleteMut = useDeleteDashboard();

  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState('');

  // 查询探索
  const [query, setQuery] = useState('sum(rate(http_requests_total[5m]))');
  const [timeRange, setTimeRange] = useState({ preset: '1h', start: '', end: '', step: '1m' });
  const [submitted, setSubmitted] = useState<{ query: string; start: string; end: string; step: string } | null>(null);

  const { data: queryResult, isLoading: queryLoading } = useMetricQueryRange(submitted);

  function handleCreate() {
    if (!newName.trim()) return;
    createMut.mutate({ name: newName }, {
      onSuccess: (d) => {
        setNewName('');
        setCreateOpen(false);
        navigate(`/metrics/dashboards/${d.id}`);
      },
    });
  }

  function handleExecute() {
    const range = computeTimeRange(timeRange);
    if (!range || !query.trim()) return;
    setSubmitted({ query: query.trim(), ...range });
  }

  const chartData = (() => {
    if (!queryResult?.results?.length) return [];
    const allPoints = new Map<number, Record<string, number | string>>();
    for (let i = 0; i < queryResult.results.length; i++) {
      const series = queryResult.results[i];
      const label = series.metric.__name__ || `series_${i}`;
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

  const seriesKeys = queryResult?.results?.map((s, i) => s.metric.__name__ || `series_${i}`) ?? [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">监控大盘</h1>

      {/* 自定义大盘列表 */}
      <div>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">我的大盘</h2>
          <Button size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="mr-1 h-4 w-4" /> 新建大盘
          </Button>
        </div>

        {isLoading ? (
          <Skeleton className="h-32" />
        ) : dashboards?.length ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {dashboards.map((d) => (
              <GlassCard key={d.id} className="cursor-pointer transition-transform hover:scale-[1.02]" >
                <GlassCardContent
                  className="p-5"
                  onClick={() => navigate(`/metrics/dashboards/${d.id}`)}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <div className="mb-1 flex items-center gap-2">
                        <LayoutDashboard className="h-4 w-4 text-[var(--muted-foreground)]" />
                        <span className="font-medium">{d.name}</span>
                      </div>
                      {d.description && (
                        <p className="text-xs text-[var(--muted-foreground)]">{d.description}</p>
                      )}
                      <div className="mt-2 flex items-center gap-2 text-xs text-[var(--muted-foreground)]">
                        <Clock className="h-3 w-3" /> {d.time_range} · {d.step}
                      </div>
                    </div>
                    <ArrowRight className="h-4 w-4 text-[var(--muted-foreground)]" />
                  </div>
                  <div
                    className="mt-3 flex justify-end"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={(e) => {
                        e.stopPropagation();
                        if (confirm(`删除大盘「${d.name}」？`)) deleteMut.mutate(d.id);
                      }}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </GlassCardContent>
              </GlassCard>
            ))}
          </div>
        ) : (
          <GlassCard>
            <GlassCardContent className="flex h-32 items-center justify-center p-5">
              <div className="text-center">
                <LayoutDashboard className="mx-auto mb-2 h-8 w-8 opacity-20" />
                <p className="text-sm text-[var(--muted-foreground)]">暂无大盘，点击右上角创建</p>
              </div>
            </GlassCardContent>
          </GlassCard>
        )}
      </div>

      {/* 临时查询探索 */}
      <div>
        <h2 className="mb-3 text-lg font-semibold">临时查询探索</h2>
        <GlassCard>
          <GlassCardContent className="space-y-4 p-5">
            <div className="flex gap-2">
              <Input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleExecute()}
                placeholder="输入 PromQL 表达式…"
                className="font-mono text-sm"
              />
              <Button onClick={handleExecute} disabled={!query.trim()}>
                <Play className="mr-1 h-4 w-4" /> 查询
              </Button>
            </div>
            <TimeRangePicker value={timeRange} onChange={setTimeRange} />
          </GlassCardContent>
        </GlassCard>

        {/* 查询结果 */}
        <GlassCard className="mt-4">
          <GlassCardContent className="p-5">
            {queryLoading ? (
              <Skeleton className="h-64" />
            ) : chartData.length > 0 ? (
              <div style={{ width: '100%', height: 320 }}>
                <ResponsiveContainer>
                  <LineChart data={chartData} margin={{ top: 8, right: 8, left: -8, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                    <XAxis dataKey="time" tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                    <YAxis tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                    <RTooltip contentStyle={TOOLTIP_STYLE} />
                    {seriesKeys.map((key, i) => (
                      <Line key={key} type="monotone" dataKey={key}
                        stroke={COLORS[i % COLORS.length]} strokeWidth={2} dot={false} />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="flex h-64 items-center justify-center text-sm text-[var(--muted-foreground)]">
                {submitted ? '无数据或查询失败' : '输入 PromQL 并点击查询'}
              </div>
            )}
          </GlassCardContent>
        </GlassCard>
      </div>

      {/* 创建大盘 Dialog */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>新建大盘</DialogTitle>
          </DialogHeader>
          <div className="py-4">
            <Input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleCreate()}
              placeholder="大盘名称"
              autoFocus
            />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCreateOpen(false)}>取消</Button>
            <Button onClick={handleCreate} disabled={!newName.trim()}>创建</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
