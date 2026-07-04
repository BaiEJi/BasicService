/**
 * Metrics 告警规则管理页。
 *
 * 规则表格 + 创建/编辑 Dialog + 启停切换 + 删除。
 */

import { useState } from 'react';
import { Bell, Plus, Pencil, Trash2 } from 'lucide-react';

import { GlassCard, GlassCardContent } from '@/components/ui/glass-card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
} from '@/components/ui/dialog';
import {
  useMetricsRules, useCreateMetricRule, useUpdateMetricRule,
  useDeleteMetricRule, useToggleMetricRule,
} from '@/hooks/queries';
import type { MetricAlertRule, MetricAlertRuleCreate } from '@/types';

const SEVERITY_LABEL: Record<string, string> = { info: '信息', warning: '警告', critical: '严重' };

export default function Alerts() {
  const { data, isLoading } = useMetricsRules({ page: 1, page_size: 100 });
  const createMut = useCreateMetricRule();
  const updateMut = useUpdateMetricRule();
  const deleteMut = useDeleteMetricRule();
  const toggleMut = useToggleMetricRule();

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<MetricAlertRule | null>(null);
  const [form, setForm] = useState<MetricAlertRuleCreate>({
    name: '', metric: '', condition: '', severity: 'warning',
    duration: '5m', cooldown: '10m', enabled: true,
  });

  function openCreate() {
    setEditing(null);
    setForm({ name: '', metric: '', condition: '', severity: 'warning', duration: '5m', cooldown: '10m', enabled: true });
    setDialogOpen(true);
  }

  function openEdit(rule: MetricAlertRule) {
    setEditing(rule);
    setForm({
      name: rule.name, description: rule.description ?? '', metric: rule.metric,
      condition: rule.condition, duration: rule.duration, cooldown: rule.cooldown,
      enabled: rule.enabled, severity: rule.severity, channels: rule.channels ?? '',
    });
    setDialogOpen(true);
  }

  async function handleSubmit() {
    if (editing) {
      await updateMut.mutateAsync({ id: editing.id, data: form });
    } else {
      await createMut.mutateAsync(form);
    }
    setDialogOpen(false);
  }

  async function handleDelete(id: number) {
    if (confirm('确定删除此规则？')) {
      await deleteMut.mutateAsync(id);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">告警规则</h1>
        <Button onClick={openCreate}>
          <Plus className="mr-1 h-4 w-4" /> 新建规则
        </Button>
      </div>

      <GlassCard>
        <GlassCardContent className="p-0">
          {isLoading ? (
            <Skeleton className="h-64" />
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-left text-xs text-[var(--muted-foreground)]">
                  <th className="p-3">名称</th>
                  <th className="p-3">PromQL</th>
                  <th className="p-3">条件</th>
                  <th className="p-3">持续</th>
                  <th className="p-3">级别</th>
                  <th className="p-3">状态</th>
                  <th className="p-3 text-right">操作</th>
                </tr>
              </thead>
              <tbody>
                {data?.items?.map((rule) => (
                  <tr key={rule.id} className="border-b border-[var(--border)] hover:bg-[var(--accent)]/40">
                    <td className="p-3 font-medium">{rule.name}</td>
                    <td className="max-w-[200px] truncate p-3 font-mono text-xs text-[var(--muted-foreground)]" title={rule.metric}>
                      {rule.metric}
                    </td>
                    <td className="p-3 font-mono text-xs">{rule.condition}</td>
                    <td className="p-3 text-xs">{rule.duration}</td>
                    <td className="p-3">
                      <Badge variant={rule.severity === 'critical' ? 'destructive' : 'secondary'}>
                        {SEVERITY_LABEL[rule.severity] ?? rule.severity}
                      </Badge>
                    </td>
                    <td className="p-3">
                      <button
                        onClick={() => toggleMut.mutate(rule.id)}
                        className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                          rule.enabled
                            ? 'bg-green-500/20 text-green-600'
                            : 'bg-[var(--muted)] text-[var(--muted-foreground)]'
                        }`}
                      >
                        {rule.enabled ? '启用' : '禁用'}
                      </button>
                    </td>
                    <td className="p-3">
                      <div className="flex justify-end gap-2">
                        <Button variant="ghost" size="sm" onClick={() => openEdit(rule)}>
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => handleDelete(rule.id)}>
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
                {data?.items?.length === 0 && (
                  <tr>
                    <td colSpan={7} className="p-8 text-center text-[var(--muted-foreground)]">
                      <Bell className="mx-auto mb-2 h-8 w-8 opacity-30" />
                      暂无告警规则
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          )}
        </GlassCardContent>
      </GlassCard>

      {/* 创建/编辑 Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{editing ? '编辑规则' : '新建规则'}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <Field label="名称">
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Field>
            <Field label="描述（可选）">
              <Input value={form.description ?? ''} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </Field>
            <Field label="PromQL 表达式">
              <Input
                value={form.metric}
                onChange={(e) => setForm({ ...form, metric: e.target.value })}
                className="font-mono text-sm"
                placeholder="rate(http_requests_total[5m])"
              />
            </Field>
            <div className="grid grid-cols-3 gap-3">
              <Field label="条件">
                <Input
                  value={form.condition}
                  onChange={(e) => setForm({ ...form, condition: e.target.value })}
                  className="font-mono"
                  placeholder="> 80"
                />
              </Field>
              <Field label="持续">
                <Input value={form.duration} onChange={(e) => setForm({ ...form, duration: e.target.value })} placeholder="5m" />
              </Field>
              <Field label="冷却">
                <Input value={form.cooldown} onChange={(e) => setForm({ ...form, cooldown: e.target.value })} placeholder="10m" />
              </Field>
            </div>
            <Field label="严重级别">
              <select
                value={form.severity}
                onChange={(e) => setForm({ ...form, severity: e.target.value as MetricAlertRuleCreate['severity'] })}
                className="w-full rounded border border-[var(--border)] bg-[var(--card)] px-3 py-2 text-sm"
              >
                <option value="info">信息</option>
                <option value="warning">警告</option>
                <option value="critical">严重</option>
              </select>
            </Field>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)}>取消</Button>
            <Button
              onClick={handleSubmit}
              disabled={!form.name.trim() || !form.metric.trim() || !form.condition.trim()}
            >
              保存
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">{label}</label>
      {children}
    </div>
  );
}
