import { useState } from 'react';
import dayjs from 'dayjs';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, PieChart, Pie, Cell, Legend,
} from 'recharts';
import {
  GlassCard,
  GlassCardHeader,
  GlassCardTitle,
  GlassCardDescription,
  GlassCardContent,
} from '@/components/ui/glass-card';
import { Button } from '@/components/ui/button';
import { useCfTrend, useCfSpending, useCfCategorySummary } from '@/hooks/queries';

const fmt = (v: number) => `¥${v.toFixed(2)}`;

export default function Statistics() {
  const today = dayjs();
  const [startDate, setStartDate] = useState(today.subtract(6, 'month').format('YYYY-MM-DD'));
  const [endDate, setEndDate] = useState(today.format('YYYY-MM-DD'));
  const [granularity, setGranularity] = useState('month');
  const [appliedRange, setAppliedRange] = useState({ start: startDate, end: endDate, gran: granularity });

  const trendQ = useCfTrend({ start_date: appliedRange.start, end_date: appliedRange.end, granularity: appliedRange.gran });
  const spendingQ = useCfSpending({ start_date: appliedRange.start, end_date: appliedRange.end });
  const { data: catSummary } = useCfCategorySummary();

  const trendData = (trendQ.data?.trend ?? []).map((t) => ({ name: t.date, amount: Number(t.amount.toFixed(2)) }));

  const pieData = (spendingQ.data?.categories ?? [])
    .filter((c: { total: number; category_name: string; category_color?: string; percentage: number }) => c.total > 0)
    .map((c: { total: number; category_name: string; category_color?: string; percentage: number }) => ({
      name: c.category_name,
      value: Number(c.total.toFixed(2)),
      percentage: c.percentage,
      color: c.category_color || '#999',
    }));

  const handleQuickSelect = (type: 'week' | 'month' | 'quarter' | 'year') => {
    const ranges: Record<string, [string, string]> = {
      week: [today.startOf('week').format('YYYY-MM-DD'), today.endOf('week').format('YYYY-MM-DD')],
      month: [today.startOf('month').format('YYYY-MM-DD'), today.endOf('month').format('YYYY-MM-DD')],
      quarter: [today.month(today.month() - (today.month() % 3)).startOf('month').format('YYYY-MM-DD'), today.month(today.month() - (today.month() % 3) + 2).endOf('month').format('YYYY-MM-DD')],
      year: [today.startOf('year').format('YYYY-MM-DD'), today.endOf('year').format('YYYY-MM-DD')],
    };
    const [s, e] = ranges[type];
    setStartDate(s); setEndDate(e);
    setAppliedRange({ start: s, end: e, gran: type === 'week' ? 'day' : type === 'year' ? 'month' : 'week' });
  };

  return (
    <div className="space-y-6">
      {/* 筛选控制栏 */}
      <GlassCard className="p-4">
        <div className="flex flex-wrap items-center gap-3">
            <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)}
              className="h-9 rounded-md border border-[var(--input)] bg-[var(--background)] px-3 text-sm" />
            <span className="text-[var(--muted-foreground)]">~</span>
            <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)}
              className="h-9 rounded-md border border-[var(--input)] bg-[var(--background)] px-3 text-sm" />
            <select value={granularity} onChange={(e) => setGranularity(e.target.value)}
              className="h-9 rounded-md border border-[var(--input)] bg-[var(--background)] px-3 text-sm">
              <option value="day">按天</option><option value="week">按周</option>
              <option value="month">按月</option><option value="quarter">按季度</option>
            </select>
            <Button size="sm" onClick={() => setAppliedRange({ start: startDate, end: endDate, gran: granularity })}>查询</Button>
            <div className="flex items-center gap-1">
              <Button size="sm" variant="ghost" onClick={() => handleQuickSelect('week')}>本周</Button>
              <Button size="sm" variant="ghost" onClick={() => handleQuickSelect('month')}>本月</Button>
              <Button size="sm" variant="ghost" onClick={() => handleQuickSelect('quarter')}>本季度</Button>
              <Button size="sm" variant="ghost" onClick={() => handleQuickSelect('year')}>本年</Button>
            </div>
          </div>
      </GlassCard>

      {/* 趋势图 + 饼图 */}
      <div className="grid gap-4 lg:grid-cols-3">
        {/* 趋势 AreaChart */}
        <GlassCard className="lg:col-span-2">
          <GlassCardHeader>
            <GlassCardTitle>支出趋势</GlassCardTitle>
            <GlassCardDescription>按时间粒度展示支出变化</GlassCardDescription>
          </GlassCardHeader>
          <GlassCardContent>
            {trendQ.isLoading ? (
              <div className="flex h-[360px] items-center justify-center text-sm text-[var(--muted-foreground)]">加载中...</div>
            ) : trendData.length === 0 ? (
              <p className="py-16 text-center text-sm text-[var(--muted-foreground)]">暂无数据</p>
            ) : (
              <div style={{ width: '100%', height: 360 }}>
                <ResponsiveContainer>
                  <AreaChart data={trendData} margin={{ top: 8, right: 8, left: -8, bottom: 8 }}>
                    <defs>
                      <linearGradient id="colorExpense" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="var(--primary)" stopOpacity={0.6} />
                        <stop offset="95%" stopColor="var(--primary)" stopOpacity={0.05} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} angle={-30} textAnchor="end" height={50} interval="preserveStartEnd" />
                    <YAxis tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                    <Tooltip
                      contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)', borderRadius: '8px', fontSize: '12px' }}
                      formatter={(v) => [fmt(Number(v)), '支出']}
                    />
                    <Area type="monotone" dataKey="amount" stroke="var(--primary)" strokeWidth={2} fill="url(#colorExpense)" dot={{ fill: 'var(--primary)', r: 3 }} activeDot={{ r: 5 }} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </GlassCardContent>
        </GlassCard>

        {/* 环形饼图 */}
        <GlassCard>
          <GlassCardHeader>
            <GlassCardTitle>分类支出占比</GlassCardTitle>
            <GlassCardDescription>
              总计 {fmt(spendingQ.data?.total ?? 0)}
            </GlassCardDescription>
          </GlassCardHeader>
          <GlassCardContent>
            {pieData.length === 0 ? (
              <p className="py-16 text-center text-sm text-[var(--muted-foreground)]">暂无数据</p>
            ) : (
              <div style={{ width: '100%', height: 360 }}>
                <ResponsiveContainer>
                  <PieChart>
                    <Pie
                      data={pieData}
                      cx="50%"
                      cy="40%"
                      innerRadius={60}
                      outerRadius={100}
                      dataKey="value"
                      isAnimationActive={true}
                      animationDuration={500}
                    >
                      {pieData.map((d: { color: string }, i: number) => (
                        <Cell key={i} fill={d.color} stroke="var(--card)" strokeWidth={2} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)', borderRadius: '8px', fontSize: '12px' }}
                      formatter={(v, _name, props) => {
                        const p = props?.payload?.percentage ?? 0;
                        return [`${fmt(Number(v))} (${p}%)`, props?.payload?.name ?? ''];
                      }}
                    />
                    <Legend
                      layout="horizontal"
                      align="center"
                      verticalAlign="bottom"
                      iconType="circle"
                      formatter={(value: string) => {
                        const item = pieData.find((p: { name: string }) => p.name === value);
                        return `${value} (${item?.percentage ?? 0}%)`;
                      }}
                      wrapperStyle={{ fontSize: 11, paddingTop: 8 }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </GlassCardContent>
        </GlassCard>
      </div>

      {/* 分类明细表 */}
      <GlassCard>
        <GlassCardHeader>
          <GlassCardTitle>分类明细</GlassCardTitle>
          <GlassCardDescription>月度/年度支出汇总</GlassCardDescription>
        </GlassCardHeader>
        <GlassCardContent>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-[var(--border)] text-xs text-[var(--muted-foreground)]">
                <th className="pb-2 text-left font-medium">分类</th>
                <th className="pb-2 text-right font-medium">本月支出</th>
                <th className="pb-2 text-right font-medium">年度支出</th>
              </tr>
            </thead>
            <tbody>
              {(catSummary?.categories ?? []).map((c) => (
                <tr key={c.category_id} className="border-b border-[var(--border)]/50 last:border-0">
                  <td className="py-2">
                    <span className="mr-1.5 inline-block h-3 w-3 rounded-full align-middle" style={{ background: c.category_color || '#999' }} />
                    <span className="mr-1">{c.category_icon}</span>
                    {c.category_name}
                  </td>
                  <td className="py-2 text-right tabular-nums">{fmt(c.monthly_spending)}</td>
                  <td className="py-2 text-right tabular-nums font-medium">{fmt(c.yearly_spending)}</td>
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
        </GlassCardContent>
      </GlassCard>
    </div>
  );
}
