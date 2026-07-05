/**
 * Metrics 指标浏览页。
 *
 * 列出所有指标名，点击查看序列、标签键、当前值。
 */

import { useState } from 'react';
import { Activity, ChevronRight, Tag, Layers } from 'lucide-react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip as RTooltip,
} from 'recharts';

import { GlassCard, GlassCardContent } from '@/components/ui/glass-card';
import { Skeleton } from '@/components/ui/skeleton';
import { Badge } from '@/components/ui/badge';
import {
  useAllMetricNames, useMetricSeries, useMetricValue, useMetricLabelKeys,
} from '@/hooks/queries';

const TOOLTIP_STYLE = {
  backgroundColor: 'var(--card)',
  border: '1px solid var(--border)',
  borderRadius: '8px',
  fontSize: '12px',
};

export default function Explorer() {
  const [selected, setSelected] = useState<string | null>(null);

  const { data: namesData, isLoading: namesLoading } = useAllMetricNames();
  const { data: valueData, isLoading: valueLoading } = useMetricValue(selected);
  const { data: seriesData, isLoading: seriesLoading } = useMetricSeries(selected);
  const { data: labelsData } = useMetricLabelKeys(selected);

  const names = namesData?.values ?? [];

  const valueChart = (valueData?.results ?? []).map((r) => ({
    label: Object.entries(r.metric)
      .filter(([k]) => k !== '__name__')
      .map(([k, v]) => `${k}=${v}`).join(' ') || 'total',
    value: parseFloat(r.value[1]) || 0,
  }));

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">指标浏览</h1>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* 左侧：指标列表 */}
        <GlassCard className="lg:col-span-1">
          <GlassCardContent className="p-4">
            <h3 className="mb-3 text-sm font-medium text-[var(--muted-foreground)]">
              指标列表（{names.length}）
            </h3>
            {namesLoading ? (
              <Skeleton className="h-64" />
            ) : (
              <div className="max-h-[600px] space-y-1 overflow-y-auto">
                {names.map((name) => (
                  <button
                    key={name}
                    onClick={() => setSelected(name)}
                    className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition-colors ${
                      selected === name
                        ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
                        : 'hover:bg-[var(--accent)]/40'
                    }`}
                  >
                    <span className="font-mono">{name}</span>
                    <ChevronRight className="h-3.5 w-3.5 opacity-50" />
                  </button>
                ))}
                {names.length === 0 && (
                  <p className="py-8 text-center text-sm text-[var(--muted-foreground)]">暂无指标</p>
                )}
              </div>
            )}
          </GlassCardContent>
        </GlassCard>

        {/* 右侧：详情 */}
        <div className="space-y-4 lg:col-span-2">
          {!selected ? (
            <GlassCard>
              <GlassCardContent className="flex h-96 items-center justify-center p-5">
                <div className="text-center">
                  <Activity className="mx-auto mb-3 h-12 w-12 opacity-20" />
                  <p className="text-sm text-[var(--muted-foreground)]">选择左侧指标查看详情</p>
                </div>
              </GlassCardContent>
            </GlassCard>
          ) : (
            <>
              {/* 标签键 */}
              <GlassCard>
                <GlassCardContent className="p-5">
                  <h3 className="mb-3 flex items-center gap-2 text-sm font-medium text-[var(--muted-foreground)]">
                    <Tag className="h-4 w-4" /> 标签键
                  </h3>
                  <div className="flex flex-wrap gap-2">
                    {(labelsData?.values ?? []).map((k) => (
                      <Badge key={k} variant="secondary">{k}</Badge>
                    ))}
                    {!(labelsData?.values?.length) && (
                      <span className="text-xs text-[var(--muted-foreground)]">无标签</span>
                    )}
                  </div>
                </GlassCardContent>
              </GlassCard>

              {/* 当前值 */}
              <GlassCard>
                <GlassCardContent className="p-5">
                  <h3 className="mb-3 text-sm font-medium text-[var(--muted-foreground)]">
                    当前值（{valueData?.results?.length ?? 0} 个序列）
                  </h3>
                  {valueLoading ? (
                    <Skeleton className="h-48" />
                  ) : valueChart.length > 0 ? (
                    <div style={{ width: '100%', height: 200 }}>
                      <ResponsiveContainer>
                        <BarChart data={valueChart} layout="vertical" margin={{ left: 80, right: 20 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                          <XAxis type="number" tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                          <YAxis type="category" dataKey="label" tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} width={120} />
                          <RTooltip contentStyle={TOOLTIP_STYLE} />
                          <Bar dataKey="value" fill="var(--primary)" />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  ) : (
                    <p className="py-8 text-center text-sm text-[var(--muted-foreground)]">无数据</p>
                  )}
                </GlassCardContent>
              </GlassCard>

              {/* 序列列表 */}
              <GlassCard>
                <GlassCardContent className="p-5">
                  <h3 className="mb-3 flex items-center gap-2 text-sm font-medium text-[var(--muted-foreground)]">
                    <Layers className="h-4 w-4" /> 序列（{seriesData?.series?.length ?? 0}）
                  </h3>
                  {seriesLoading ? (
                    <Skeleton className="h-32" />
                  ) : (
                    <div className="max-h-[300px] space-y-1 overflow-y-auto">
                      {(seriesData?.series ?? []).map((s, i) => (
                        <div key={i} className="rounded-lg border border-[var(--border)] p-2 text-xs">
                          <div className="flex flex-wrap gap-1">
                            {Object.entries(s).map(([k, v]) => (
                              <span key={k} className="rounded bg-[var(--accent)]/40 px-1.5 py-0.5 font-mono">
                                {k}={v}
                              </span>
                            ))}
                          </div>
                        </div>
                      ))}
                      {!(seriesData?.series?.length) && (
                        <p className="py-4 text-center text-sm text-[var(--muted-foreground)]">无序列</p>
                      )}
                    </div>
                  )}
                </GlassCardContent>
              </GlassCard>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
