import React, { useEffect } from 'react';
import { PieChart, Pie, Cell, ResponsiveContainer } from 'recharts';
import { useAuthStore } from '@/stores/auth';
import { useMe, useSpaces } from '@/hooks/queries';
import type { Space } from '@/types';
import { Database, HardDrive, Gauge } from 'lucide-react';
import { KPICard } from '@/components/ui/kpi-card';
import { GlassCard, GlassCardHeader, GlassCardTitle, GlassCardDescription, GlassCardContent } from '@/components/ui/glass-card';
import { Skeleton } from '@/components/ui/skeleton';

const DashboardDonut: React.FC<{ spaces: Space[] }> = ({ spaces }) => {
  const privateCount = spaces.filter(s => s.visibility === 'private').length;
  const publicCount = spaces.filter(s => s.visibility === 'public').length;
  const totalCount = spaces.length;

  const data = [
    { name: '私有', value: privateCount || 0.001, color: 'var(--muted-foreground)' },
    { name: '公开', value: publicCount || 0.001, color: 'var(--primary)' },
  ];

  return (
    <div className="flex flex-col items-center">
      <div style={{ width: 180, height: 180 }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              cx="50%"
              cy="50%"
              innerRadius={55}
              outerRadius={75}
              paddingAngle={2}
              dataKey="value"
              stroke="none"
            >
              {data.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={entry.color} />
              ))}
            </Pie>
          </PieChart>
        </ResponsiveContainer>
      </div>
      <div className="text-center -mt-[calc(50%+15px)] mb-[15px] pointer-events-none">
        <p className="text-2xl font-semibold">{totalCount}</p>
      </div>
      <div className="flex items-center gap-5 mt-4">
        <div className="flex items-center gap-2">
          <div className="w-2.5 h-2.5 rounded-full bg-[var(--muted-foreground)]"></div>
          <span className="text-xs text-muted-foreground">私有 {privateCount}</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-2.5 h-2.5 rounded-full bg-[var(--primary)]"></div>
          <span className="text-xs text-muted-foreground">公开 {publicCount}</span>
        </div>
      </div>
    </div>
  );
};

const Dashboard: React.FC = () => {
  const { user, setUser } = useAuthStore();
  const { data: me } = useMe();
  const { data: spaces = [], isLoading } = useSpaces();

  useEffect(() => {
    if (me) setUser(me);
  }, [me, setUser]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">概览</h1>
        <p className="text-sm text-muted-foreground mt-1">
          欢迎{user ? `，${user.username}` : ''}。这里是你的 KV 存储用量与空间分布。
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <KPICard label="Space 总数" value={spaces.length} icon={Database} />
        <KPICard label="公开 Space" value={spaces.filter(s => s.visibility === 'public').length} icon={HardDrive} />
        <KPICard label="私有 Space" value={spaces.filter(s => s.visibility === 'private').length} icon={Gauge} />
      </div>

      <GlassCard>
        <GlassCardHeader>
          <GlassCardTitle>空间可见性分布</GlassCardTitle>
          <GlassCardDescription>私有空间 vs 公开空间</GlassCardDescription>
        </GlassCardHeader>
        <GlassCardContent>
          {isLoading ? (
            <div className="flex justify-center items-center h-48">
              <Skeleton className="w-44 h-44 rounded-lg" />
            </div>
          ) : (
            <div className="flex justify-center items-center h-48">
              <DashboardDonut spaces={spaces} />
            </div>
          )}
        </GlassCardContent>
      </GlassCard>
    </div>
  );
};

export default Dashboard;
