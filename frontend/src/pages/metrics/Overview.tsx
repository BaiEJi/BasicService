/**
 * Metrics 概览页。
 *
 * KPI 行（QPS / 错误率 / 平均延迟 / 活跃告警）+
 * 请求流量趋势图 + 响应延迟趋势图 +
 * 采集管道健康卡片 + 活跃告警列表。
 */

import { useMemo } from 'react';
import {
  ResponsiveContainer, AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, LineChart, Line,
} from 'recharts';
import { Activity, AlertTriangle, Gauge, Timer, Database, ArrowRightLeft } from 'lucide-react';

import { GlassCard, GlassCardContent } from '@/components/ui/glass-card';
import { KPICard } from '@/components/ui/kpi-card';

import { Skeleton } from '@/components/ui/skeleton';
import { Badge } from '@/components/ui/badge';
import {
  useMetricsOverview, useMetricsPipelineStats, useMetricsTraffic,
  useMetricsLatency, useMetricsEvents,
} from '@/hooks/queries';

const TOOLTIP_STYLE = {
  backgroundColor: 'var(--card)',
  border: '1px solid var(--border)',
  borderRadius: '8px',
  fontSize: '12px',
};

export default function Overview() {
  const { data: overview, isLoading: ovLoading } = useMetricsOverview();
  const { data: pipeline, isLoading: pipeLoading } = useMetricsPipelineStats();
  const { data: traffic } = useMetricsTraffic(1);
  const { data: latency } = useMetricsLatency(1);
  const { data: firingEvents } = useMetricsEvents({ state: 'firing', page_size: 5 });

  const trafficData = useMemo(() => {
    if (!traffic?.results?.length) return [];
    const series = traffic.results[0];
    return (series.values || []).map(([ts, val]: [number, string]) => ({
      time: new Date(ts * 1000).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }),
      value: parseFloat(val) || 0,
    }));
  }, [traffic]);

  const latencyData = useMemo(() => {
    if (!latency?.results?.length) return [];
    const series = latency.results[0];
    return (series.values || []).map(([ts, val]: [number, string]) => ({
      time: new Date(ts * 1000).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }),
      value: parseFloat(val) || 0,
    }));
  }, [latency]);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">指标概览</h1>

      {/* KPI 行 */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {ovLoading ? (
          <Skeleton className="h-28" />
        ) : (
          <KPICard icon={Activity} label="QPS" value={overview?.qps?.toFixed(2) ?? '0.00'} />
        )}
        {ovLoading ? (
          <Skeleton className="h-28" />
        ) : (
          <KPICard icon={AlertTriangle} label="错误率" value={`${(overview?.error_rate ?? 0).toFixed(2)}%`} />
        )}
        {ovLoading ? (
          <Skeleton className="h-28" />
        ) : (
          <KPICard icon={Timer} label="平均延迟" value={`${(overview?.avg_latency ?? 0).toFixed(4)}s`} />
        )}
        {ovLoading ? (
          <Skeleton className="h-28" />
        ) : (
          <KPICard icon={Gauge} label="活跃告警" value={overview?.active_alerts ?? 0} />
        )}
      </div>

      {/* 图表行 */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <GlassCard>
          <GlassCardContent className="p-5">
            <h3 className="mb-4 text-sm font-medium text-[var(--muted-foreground)]">请求流量趋势（近 1h）</h3>
            <div style={{ width: '100%', height: 240 }}>
              <ResponsiveContainer>
                <AreaChart data={trafficData} margin={{ top: 8, right: 8, left: -8, bottom: 8 }}>
                  <defs>
                    <linearGradient id="colorQps" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="var(--primary)" stopOpacity={0.6} />
                      <stop offset="95%" stopColor="var(--primary)" stopOpacity={0.05} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="time" tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                  <YAxis tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Area type="monotone" dataKey="value" stroke="var(--primary)" strokeWidth={2} fill="url(#colorQps)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </GlassCardContent>
        </GlassCard>

        <GlassCard>
          <GlassCardContent className="p-5">
            <h3 className="mb-4 text-sm font-medium text-[var(--muted-foreground)]">响应延迟趋势（近 1h）</h3>
            <div style={{ width: '100%', height: 240 }}>
              <ResponsiveContainer>
                <LineChart data={latencyData} margin={{ top: 8, right: 8, left: -8, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="time" tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                  <YAxis tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Line type="monotone" dataKey="value" stroke="var(--primary)" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </GlassCardContent>
        </GlassCard>
      </div>

      {/* 管道健康 + 活跃告警 */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <GlassCard>
          <GlassCardContent className="p-5">
            <h3 className="mb-4 flex items-center gap-2 text-sm font-medium text-[var(--muted-foreground)]">
              <Database className="h-4 w-4" /> 采集管道
            </h3>
            {pipeLoading ? (
              <Skeleton className="h-32" />
            ) : (
              <div className="space-y-3">
                <PipelineRow
                  icon={ArrowRightLeft}
                  label="Producer"
                  workers={pipeline?.producer_workers ?? 0}
                  queue={`${pipeline?.producer_queue_depth ?? 0} / ${pipeline?.producer_queue_capacity ?? 0}`}
                  written={pipeline?.producer_total_written ?? 0}
                  dropped={pipeline?.producer_total_dropped ?? 0}
                />
                <PipelineRow
                  icon={Database}
                  label="Consumer"
                  workers={pipeline?.consumer_workers ?? 0}
                  queue={`pending: ${pipeline?.consumer_pending ?? 0}`}
                  written={pipeline?.consumer_total_consumed ?? 0}
                  dropped={pipeline?.consumer_total_failed ?? 0}
                />
              </div>
            )}
          </GlassCardContent>
        </GlassCard>

        <GlassCard>
          <GlassCardContent className="p-5">
            <h3 className="mb-4 text-sm font-medium text-[var(--muted-foreground)]">活跃告警</h3>
            {firingEvents?.items?.length ? (
              <div className="space-y-2 max-h-[200px] overflow-y-auto">
                {firingEvents.items.map((evt) => (
                  <div key={evt.id} className="flex items-center justify-between rounded-lg border border-[var(--border)] p-3">
                    <div>
                      <span className="text-sm font-medium">{evt.rule_name}</span>
                      <span className="ml-2 text-xs text-[var(--muted-foreground)]">
                        值 {evt.value.toFixed(2)} / 阈值 {evt.threshold.toFixed(2)}
                      </span>
                    </div>
                    <Badge variant={evt.severity === 'critical' ? 'destructive' : 'secondary'}>
                      {evt.severity}
                    </Badge>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-[var(--muted-foreground)]">无活跃告警</p>
            )}
          </GlassCardContent>
        </GlassCard>
      </div>
    </div>
  );
}

function PipelineRow({ icon: Icon, label, workers, queue, written, dropped }: {
  icon: React.ElementType; label: string; workers: number; queue: string; written: number; dropped: number;
}) {
  return (
    <div className="flex items-center gap-4 rounded-lg border border-[var(--border)] p-3">
      <Icon className="h-5 w-5 text-[var(--muted-foreground)]" />
      <div className="flex-1">
        <div className="text-sm font-medium">{label}</div>
        <div className="text-xs text-[var(--muted-foreground)]">{queue}</div>
      </div>
      <div className="text-right">
        <div className="text-sm">{workers} workers</div>
        <div className="text-xs text-[var(--muted-foreground)]">已处理 {written} · 丢弃 {dropped}</div>
      </div>
    </div>
  );
}
