import { Users, UserCheck, TrendingUp, Calendar, AlertCircle } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { KPICard } from '@/components/ui/kpi-card';
import {
  GlassCard,
  GlassCardHeader,
  GlassCardTitle,
  GlassCardDescription,
  GlassCardContent,
} from '@/components/ui/glass-card';
import { Skeleton } from '@/components/ui/skeleton';
import { Badge } from '@/components/ui/badge';
import {
  useCfOverview,
  useCfCategorySummary,
  useCfUpcoming,
  useCfMembers,
} from '@/hooks/queries';

const fmt = (v: number) => `¥${v.toFixed(2)}`;

export default function Overview() {
  const { data: overview, isLoading } = useCfOverview();
  const { data: catSummary, isLoading: catLoading } = useCfCategorySummary();
  const { data: reminders } = useCfUpcoming();
  const { data: membersData } = useCfMembers({ page: 1, page_size: 100, sort_by: 'created_at', order: 'desc' });

  const chartData = (catSummary?.categories ?? []).map((c) => ({
    name: c.category_name,
    yearly: Number(c.yearly_spending.toFixed(2)),
    color: c.category_color || 'var(--primary)',
  }));

  // 会员支出排行 Top 10
  const ranked = [...(membersData?.items ?? [])]
    .sort((a, b) => b.total_spending - a.total_spending)
    .slice(0, 10);

  return (
    <div className="space-y-6">
      {/* KPI + 分类汇总表 */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-stretch">
        {/* KPI 卡片 2x2 */}
        <div className="grid flex-1 grid-cols-2 gap-4">
          {isLoading ? (
            Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-[88px] rounded-xl" />
            ))
          ) : (
            <>
              <KPICard icon={Users} label="会员总数" value={overview?.total_members ?? 0} />
              <KPICard icon={UserCheck} label="活跃会员" value={overview?.active_members ?? 0} />
              <KPICard icon={TrendingUp} label="月度支出" value={fmt(overview?.monthly_spending ?? 0)} />
              <KPICard icon={Calendar} label="年度支出" value={fmt(overview?.yearly_spending ?? 0)} />
            </>
          )}
        </div>

        {/* 分类汇总表 */}
        <GlassCard className="flex-1 p-5">
          <h3 className="mb-3 text-sm font-semibold">分类支出汇总</h3>
          {catLoading ? (
            <Skeleton className="h-[180px] rounded-lg" />
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-xs text-[var(--muted-foreground)]">
                  <th className="pb-2 text-left font-medium">分类</th>
                  <th className="pb-2 text-right font-medium">本月</th>
                  <th className="pb-2 text-right font-medium">年度</th>
                </tr>
              </thead>
              <tbody>
                {(catSummary?.categories ?? []).map((c) => (
                  <tr key={c.category_id} className="border-b border-[var(--border)]/50 last:border-0">
                    <td className="py-2">
                      <span className="mr-1">{c.category_icon}</span>
                      {c.category_name}
                    </td>
                    <td className="py-2 text-right tabular-nums">{fmt(c.monthly_spending)}</td>
                    <td className="py-2 text-right tabular-nums">{fmt(c.yearly_spending)}</td>
                  </tr>
                ))}
              </tbody>
              {(catSummary?.categories ?? []).length > 0 && (
                <tfoot>
                  <tr className="border-t-2 border-[var(--border)] font-semibold">
                    <td className="pt-2">合计</td>
                    <td className="pt-2 text-right tabular-nums">{fmt(catSummary?.total_monthly ?? 0)}</td>
                    <td className="pt-2 text-right tabular-nums">{fmt(catSummary?.total_yearly ?? 0)}</td>
                  </tr>
                </tfoot>
              )}
            </table>
          )}
        </GlassCard>
      </div>

      {/* 分类年度支出柱状图 */}
      <GlassCard>
        <GlassCardHeader>
          <GlassCardTitle>分类年度支出</GlassCardTitle>
          <GlassCardDescription>各分类的年度支出对比</GlassCardDescription>
        </GlassCardHeader>
        <GlassCardContent className="pt-2">
          {chartData.length === 0 ? (
            <p className="py-8 text-center text-sm text-[var(--muted-foreground)]">暂无数据</p>
          ) : (
            <div style={{ width: '100%', height: 240 }}>
              <ResponsiveContainer>
                <BarChart data={chartData} margin={{ top: 4, right: 4, left: -16, bottom: 4 }}>
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} interval={0} angle={-30} textAnchor="end" height={50} />
                  <YAxis tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                  <Tooltip
                    contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)', borderRadius: '8px', fontSize: '12px' }}
                    formatter={(v) => [`¥${Number(v).toFixed(2)}`, '支出']}
                    cursor={{ fill: 'var(--accent)', fillOpacity: 0.3 }}
                  />
                  <Bar dataKey="yearly" radius={[4, 4, 0, 0]}>
                    {chartData.map((d, i) => (
                      <Cell key={i} fill={d.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </GlassCardContent>
      </GlassCard>

      {/* 到期提醒 + 会员排行 */}
      <div className="grid gap-4 lg:grid-cols-2">
        {/* 到期提醒 */}
        <GlassCard>
          <GlassCardHeader>
            <GlassCardTitle className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 text-yellow-500" />
              即将到期提醒
            </GlassCardTitle>
          </GlassCardHeader>
          <GlassCardContent>
            {(reminders?.reminders ?? []).length === 0 ? (
              <p className="py-8 text-center text-sm text-[var(--muted-foreground)]">暂无即将到期的订阅</p>
            ) : (
              <div className="space-y-1 max-h-[320px] overflow-y-auto">
                {(reminders?.reminders ?? []).map((r) => (
                  <div key={r.subscription_id} className="flex items-center gap-3 rounded-lg px-3 py-2 transition-colors hover:bg-[var(--accent)]/40">
                    <span className="text-xl shrink-0">{r.category_icon || '📦'}</span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium truncate">{r.member_name}</span>
                        {r.level && <span className="text-xs text-[var(--muted-foreground)]">{r.level}</span>}
                      </div>
                      <div className="text-xs text-[var(--muted-foreground)]">到期: {r.end_date} · {fmt(Number(r.price))} {r.currency}</div>
                    </div>
                    <Badge variant={r.days_remaining <= 3 ? 'destructive' : 'secondary'} className="shrink-0">
                      {r.days_remaining === 0 ? '今天到期' : `${r.days_remaining}天后`}
                    </Badge>
                  </div>
                ))}
              </div>
            )}
          </GlassCardContent>
        </GlassCard>

        {/* 会员支出排行 */}
        <GlassCard>
          <GlassCardHeader>
            <GlassCardTitle>会员支出排行榜</GlassCardTitle>
            <GlassCardDescription>按累计花费排序（折合 CNY）</GlassCardDescription>
          </GlassCardHeader>
          <GlassCardContent>
            {ranked.length === 0 ? (
              <p className="py-8 text-center text-sm text-[var(--muted-foreground)]">暂无数据</p>
            ) : (
              <div className="space-y-1 max-h-[320px] overflow-y-auto">
                {ranked.map((m, i) => (
                  <div key={m.id} className="flex items-center gap-3 rounded-lg px-3 py-2 transition-colors hover:bg-[var(--accent)]/40">
                    <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                      i < 3 ? 'bg-[var(--primary)] text-[var(--primary-foreground)]' : 'bg-[var(--accent)] text-[var(--muted-foreground)]'
                    }`}>
                      {i + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <span className="text-sm font-medium">{m.name}</span>
                      {m.category && (
                        <span className="ml-2 text-xs" style={{ color: m.category.color || undefined }}>
                          {m.category.icon} {m.category.name}
                        </span>
                      )}
                    </div>
                    <div className="text-right shrink-0">
                      <div className="text-sm font-semibold tabular-nums">{fmt(m.total_spending)}</div>
                      <div className="text-xs text-[var(--muted-foreground)]">{m.subscription_count} 条订阅</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </GlassCardContent>
        </GlassCard>
      </div>
    </div>
  );
}
