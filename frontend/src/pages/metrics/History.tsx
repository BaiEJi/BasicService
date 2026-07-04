/**
 * Metrics 告警历史页。
 *
 * 告警事件时间线，支持按规则/状态/时间范围筛选。
 */

import { useState } from 'react';
import { History as HistoryIcon } from 'lucide-react';

import { GlassCard, GlassCardContent } from '@/components/ui/glass-card';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { useMetricsEvents } from '@/hooks/queries';

const STATE_CONFIG: Record<string, { label: string; color: string; dot: string }> = {
  firing: { label: '触发', color: 'destructive', dot: 'bg-red-500' },
  pending: { label: '待定', color: 'secondary', dot: 'bg-yellow-500' },
  ok: { label: '恢复', color: 'secondary', dot: 'bg-green-500' },
};

const SEVERITY_LABEL: Record<string, string> = { info: '信息', warning: '警告', critical: '严重' };

export default function History() {
  const [stateFilter, setStateFilter] = useState<string>('');
  const { data, isLoading } = useMetricsEvents({
    page: 1, page_size: 50,
    ...(stateFilter ? { state: stateFilter } : {}),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">告警历史</h1>
        <div className="flex gap-2">
          {['', 'firing', 'pending', 'ok'].map((s) => (
            <button
              key={s}
              onClick={() => setStateFilter(s)}
              className={`rounded-full px-3 py-1 text-xs ${
                stateFilter === s
                  ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
                  : 'border border-[var(--border)] hover:bg-[var(--accent)]/40'
              }`}
            >
              {s ? (STATE_CONFIG[s]?.label ?? s) : '全部'}
            </button>
          ))}
        </div>
      </div>

      <GlassCard>
        <GlassCardContent className="p-5">
          {isLoading ? (
            <Skeleton className="h-64" />
          ) : data?.items?.length ? (
            <div className="relative space-y-1">
              {/* 时间线竖线 */}
              <div className="absolute left-[7px] top-2 bottom-2 w-0.5 bg-[var(--border)]" />

              {data.items.map((evt) => {
                const cfg = STATE_CONFIG[evt.state] ?? STATE_CONFIG.ok;
                return (
                  <div key={evt.id} className="relative flex gap-4 pl-6 pb-4">
                    {/* 时间线圆点 */}
                    <div className={`absolute left-0 top-1.5 h-4 w-4 rounded-full border-2 border-[var(--card)] ${cfg.dot}`} />

                    <div className="flex-1 rounded-lg border border-[var(--border)] p-3">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-medium">{evt.rule_name}</span>
                          <Badge variant={cfg.color as 'destructive' | 'secondary'}>
                            {cfg.label}
                          </Badge>
                          <span className="text-xs text-[var(--muted-foreground)]">
                            {SEVERITY_LABEL[evt.severity] ?? evt.severity}
                          </span>
                        </div>
                        <span className="text-xs text-[var(--muted-foreground)]">
                          {new Date(evt.created_at).toLocaleString('zh-CN')}
                        </span>
                      </div>
                      <div className="mt-1 text-xs text-[var(--muted-foreground)]">
                        当前值 <span className="font-mono">{evt.value.toFixed(4)}</span>
                        {' → '}阈值 <span className="font-mono">{evt.threshold.toFixed(2)}</span>
                        {evt.fired_at && (
                          <span className="ml-3">
                            触发于 {new Date(evt.fired_at).toLocaleTimeString('zh-CN')}
                          </span>
                        )}
                        {evt.resolved_at && (
                          <span className="ml-3">
                            恢复于 {new Date(evt.resolved_at).toLocaleTimeString('zh-CN')}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="flex h-64 items-center justify-center text-sm text-[var(--muted-foreground)]">
              <div className="text-center">
                <HistoryIcon className="mx-auto mb-2 h-8 w-8 opacity-30" />
                暂无告警事件
              </div>
            </div>
          )}
        </GlassCardContent>
      </GlassCard>
    </div>
  );
}
