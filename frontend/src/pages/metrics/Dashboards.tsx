/**
 * Metrics 看板页（Grafana 风格 PromQL 查询探索器）。
 *
 * PromQL 输入 + 时间范围 + 步长 → LineChart 多序列渲染 + 原始数据表格。
 * 含管道 worker 伸缩控制。
 */

import { useState } from 'react';
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
} from 'recharts';
import { Search, Play, Plus, Minus } from 'lucide-react';

import { GlassCard, GlassCardContent } from '@/components/ui/glass-card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import {
  useMetricQueryRange, useMetricsPipelineStats, useScalePipeline,
} from '@/hooks/queries';

const TOOLTIP_STYLE = {
  backgroundColor: 'var(--card)',
  border: '1px solid var(--border)',
  borderRadius: '8px',
  fontSize: '12px',
};

const PRESETS = [
  { label: 'QPS', query: 'sum(rate(http_requests_total[5m]))' },
  { label: '错误率', query: 'sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m]))' },
  { label: '平均延迟', query: 'avg_over_time(http_request_duration_seconds[5m])' },
  { label: '请求总量', query: 'http_requests_total' },
];

const COLORS = ['var(--primary)', '#f59e0b', '#10b981', '#8b5cf6', '#ef4444', '#06b6d4'];

export default function Dashboards() {
  const [query, setQuery] = useState('sum(rate(http_requests_total[5m]))');
  const [hours, setHours] = useState(1);
  const [step, setStep] = useState('1m');
  const [submitted, setSubmitted] = useState<{ query: string; start: string; end: string; step: string } | null>(null);
  const [showRaw, setShowRaw] = useState(false);

  const { data: pipeline } = useMetricsPipelineStats();
  const scaleMutation = useScalePipeline();

  const { data: queryResult, isLoading } = useMetricQueryRange(submitted);

  function handleExecute() {
    if (!query.trim()) return;
    const now = new Date();
    const start = new Date(now.getTime() - hours * 3600 * 1000);
    setSubmitted({
      query: query.trim(),
      start: start.toISOString(),
      end: now.toISOString(),
      step,
    });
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
      <h1 className="text-2xl font-bold">查询探索</h1>

      {/* 查询输入栏 */}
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

          <div className="flex flex-wrap items-center gap-3">
            <label className="text-xs text-[var(--muted-foreground)]">时间范围</label>
            <select
              value={hours}
              onChange={(e) => setHours(Number(e.target.value))}
              className="rounded border border-[var(--border)] bg-[var(--card)] px-2 py-1 text-sm"
            >
              <option value={1}>1 小时</option>
              <option value={6}>6 小时</option>
              <option value={24}>24 小时</option>
            </select>
            <label className="ml-2 text-xs text-[var(--muted-foreground)]">步长</label>
            <select
              value={step}
              onChange={(e) => setStep(e.target.value)}
              className="rounded border border-[var(--border)] bg-[var(--card)] px-2 py-1 text-sm"
            >
              <option value="15s">15s</option>
              <option value="1m">1m</option>
              <option value="5m">5m</option>
            </select>
          </div>

          {/* 预设查询 */}
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((p) => (
              <button
                key={p.label}
                onClick={() => setQuery(p.query)}
                className="rounded-full border border-[var(--border)] px-3 py-1 text-xs hover:bg-[var(--accent)]/40"
              >
                {p.label}
              </button>
            ))}
          </div>
        </GlassCardContent>
      </GlassCard>

      {/* 图表 */}
      <GlassCard>
        <GlassCardContent className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-medium text-[var(--muted-foreground)]">查询结果</h3>
            <Button variant="ghost" size="sm" onClick={() => setShowRaw(!showRaw)}>
              <Search className="mr-1 h-3 w-3" /> {showRaw ? '隐藏' : '显示'}原始数据
            </Button>
          </div>
          {isLoading ? (
            <Skeleton className="h-64" />
          ) : chartData.length > 0 ? (
            <div style={{ width: '100%', height: 320 }}>
              <ResponsiveContainer>
                <LineChart data={chartData} margin={{ top: 8, right: 8, left: -8, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="time" tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                  <YAxis tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  {seriesKeys.map((key, i) => (
                    <Line
                      key={key}
                      type="monotone"
                      dataKey={key}
                      stroke={COLORS[i % COLORS.length]}
                      strokeWidth={2}
                      dot={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-64 items-center justify-center text-sm text-[var(--muted-foreground)]">
              {submitted ? '无数据或查询失败' : '输入 PromQL 并点击查询'}
            </div>
          )}

          {/* 原始数据表格 */}
          {showRaw && chartData.length > 0 && (
            <div className="mt-4 max-h-[300px] overflow-auto rounded border border-[var(--border)]">
              <table className="w-full text-xs">
                <thead className="sticky top-0 bg-[var(--card)]">
                  <tr>
                    <th className="p-2 text-left">时间</th>
                    {seriesKeys.map((k) => (
                      <th key={k} className="p-2 text-right">{k}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {chartData.slice(-50).map((row, i) => (
                    <tr key={i} className="border-t border-[var(--border)]">
                      <td className="p-2">{row.time}</td>
                      {seriesKeys.map((k) => (
                        <td key={k} className="p-2 text-right">{typeof row[k] === 'number' ? (row[k] as number).toFixed(4) : '-'}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </GlassCardContent>
      </GlassCard>

      {/* 管道 worker 伸缩控制 */}
      <GlassCard>
        <GlassCardContent className="p-5">
          <h3 className="mb-4 text-sm font-medium text-[var(--muted-foreground)]">管道 Worker 控制</h3>
          <div className="grid grid-cols-2 gap-4">
            <WorkerControl
              label="Producer Workers"
              current={pipeline?.producer_workers ?? 0}
              onScale={(n) => scaleMutation.mutate({ producers: n })}
            />
            <WorkerControl
              label="Consumer Workers"
              current={pipeline?.consumer_workers ?? 0}
              onScale={(n) => scaleMutation.mutate({ consumers: n })}
            />
          </div>
        </GlassCardContent>
      </GlassCard>
    </div>
  );
}

function WorkerControl({ label, current, onScale }: {
  label: string; current: number; onScale: (n: number) => void;
}) {
  return (
    <div className="flex items-center justify-between rounded-lg border border-[var(--border)] p-4">
      <div>
        <div className="text-sm font-medium">{label}</div>
        <div className="text-2xl font-bold">{current}</div>
      </div>
      <div className="flex gap-2">
        <Button
          variant="outline"
          size="sm"
          onClick={() => onScale(Math.max(1, current - 1))}
          disabled={current <= 1}
        >
          <Minus className="h-4 w-4" />
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => onScale(current + 1)}
        >
          <Plus className="h-4 w-4" />
        </Button>
      </div>
    </div>
  );
}
