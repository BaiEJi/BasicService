import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Plus, Pencil, Trash2, Clock } from 'lucide-react';
import { toast } from 'sonner';
import {
  GlassCard,
  GlassCardHeader,
  GlassCardTitle,
  GlassCardContent,
} from '@/components/ui/glass-card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import {
  useCfMember,
  useCfCategories,
  useUpdateCfMember,
  useDeleteCfMember,
  useCreateCfSubscription,
  useUpdateCfSubscription,
  useDeleteCfSubscription,
} from '@/hooks/queries';
import type { CfMember, CfSubscription, CfBillingCycle } from '@/types';

const fmt = (v: number, currency = 'CNY') => {
  const symbols: Record<string, string> = { CNY: '¥', USD: '$', EUR: '€', GBP: '£', JPY: '¥' };
  return `${symbols[currency] || currency} ${v.toFixed(2)}`;
};
const cycleLabel: Record<string, string> = { monthly: '月付', quarterly: '季付', yearly: '年付', custom: '自定义' };

export default function MemberDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const memberId = id ? parseInt(id, 10) : 0;

  const { data: member, isLoading } = useCfMember(memberId);
  const [showEdit, setShowEdit] = useState(false);
  const [editingSub, setEditingSub] = useState<CfSubscription | null>(null);
  const [showAddSub, setShowAddSub] = useState(false);

  return (
    <div className="space-y-4">
      {/* 页面标题 */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="sm" onClick={() => navigate('/crownflow/members')}>
            <ArrowLeft className="mr-1 h-4 w-4" /> 返回
          </Button>
          {isLoading ? (
            <Skeleton className="h-7 w-32" />
          ) : (
            <>
              <h2 className="text-lg font-semibold">{member?.name}</h2>
              {member && (
                <Badge variant={member.status === 'active' ? 'default' : 'secondary'}>
                  {member.status === 'active' ? '有效' : '已过期'}
                </Badge>
              )}
            </>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => setShowEdit(true)}>编辑会员</Button>
          {member && <DeleteMemberButton id={member.id} name={member.name} />}
        </div>
      </div>

      {/* 会员基础信息 */}
      <GlassCard>
        <GlassCardContent className="p-5">
          {isLoading ? (
            <Skeleton className="h-16 w-full" />
          ) : member ? (
            <div className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">
              <div>
                <p className="mb-1.5 text-xs text-[var(--muted-foreground)]">分类</p>
                <div className="flex min-h-[24px] items-center">
                  {member.category ? (
                    <Badge variant="outline" style={{ borderColor: member.category.color || undefined, color: member.category.color || undefined }}>
                      {member.category.icon} {member.category.name}
                    </Badge>
                  ) : (
                    <span className="text-sm text-[var(--muted-foreground)]">未分类</span>
                  )}
                </div>
              </div>
              <div>
                <p className="mb-1.5 text-xs text-[var(--muted-foreground)]">订阅数</p>
                <div className="flex min-h-[24px] items-center">
                  <span className="text-sm font-medium">{member.subscription_count}</span>
                </div>
              </div>
              <div>
                <p className="mb-1.5 text-xs text-[var(--muted-foreground)]">累计花费</p>
                <div className="flex min-h-[24px] items-center">
                  <span className="text-sm font-medium">{fmt(member.total_spending)}</span>
                </div>
              </div>
              <div>
                <p className="mb-1.5 text-xs text-[var(--muted-foreground)]">提前提醒</p>
                <div className="flex min-h-[24px] items-center">
                  <span className="text-sm font-medium">{member.reminder_days} 天</span>
                </div>
              </div>
              {member.notes && (
                <div className="col-span-full border-t border-[var(--border)]/50 pt-3">
                  <p className="mb-1 text-xs text-[var(--muted-foreground)]">备注</p>
                  <p className="text-sm">{member.notes}</p>
                </div>
              )}
            </div>
          ) : null}
        </GlassCardContent>
      </GlassCard>

      {/* 订阅记录 */}
      <GlassCard>
        <GlassCardHeader className="flex-row items-center justify-between space-y-0">
          <GlassCardTitle className="flex items-center gap-2 text-base">
            <Clock className="h-4 w-4" />
            订阅记录
            {member && (
              <span className="text-sm font-normal text-[var(--muted-foreground)]">
                ({member.subscription_count})
              </span>
            )}
          </GlassCardTitle>
          <Button size="sm" onClick={() => setShowAddSub(true)}>
            <Plus className="mr-1 h-4 w-4" /> 添加订阅
          </Button>
        </GlassCardHeader>
        <GlassCardContent className="p-0">
          {isLoading ? (
            <div className="space-y-1 p-4">
              {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-12 rounded-lg" />)}
            </div>
          ) : (member?.subscriptions ?? []).length === 0 ? (
            <p className="py-12 text-center text-sm text-[var(--muted-foreground)]">暂无订阅记录</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-xs text-[var(--muted-foreground)]">
                  <th className="px-4 py-2 text-left font-medium">有效期</th>
                  <th className="px-4 py-2 text-left font-medium">价格</th>
                  <th className="px-4 py-2 text-left font-medium">计费周期</th>
                  <th className="px-4 py-2 text-left font-medium">级别</th>
                  <th className="px-4 py-2 text-left font-medium">渠道</th>
                  <th className="px-4 py-2 text-right font-medium">操作</th>
                </tr>
              </thead>
              <tbody>
                {(member?.subscriptions ?? []).map((s) => (
                  <tr key={s.id} className="border-b border-[var(--border)]/50 last:border-0 hover:bg-[var(--accent)]/20">
                    <td className="px-4 py-3 text-xs">{s.start_date} ~ {s.end_date}</td>
                    <td className="px-4 py-3 font-medium">{fmt(Number(s.price), s.currency)}</td>
                    <td className="px-4 py-3">
                      <Badge variant="outline">{cycleLabel[s.billing_cycle] || s.billing_cycle}</Badge>
                    </td>
                    <td className="px-4 py-3">{s.level || <span className="text-[var(--muted-foreground)]">-</span>}</td>
                    <td className="px-4 py-3 text-xs">{s.channel || <span className="text-[var(--muted-foreground)]">-</span>}</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1">
                        <button onClick={() => setEditingSub(s)} className="rounded p-1 text-[var(--muted-foreground)] hover:text-[var(--foreground)]">
                          <Pencil className="h-4 w-4" />
                        </button>
                        <DeleteSubButton id={s.id} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </GlassCardContent>
      </GlassCard>

      {/* 编辑会员 Dialog */}
      {showEdit && member && (
        <MemberEditDialog member={member} onClose={() => setShowEdit(false)} />
      )}
      {/* 添加订阅 Dialog */}
      {showAddSub && (
        <SubscriptionDialog memberId={memberId} onClose={() => setShowAddSub(false)} />
      )}
      {/* 编辑订阅 Dialog */}
      {editingSub && (
        <SubscriptionDialog memberId={memberId} subscription={editingSub} onClose={() => setEditingSub(null)} />
      )}
    </div>
  );
}

function DeleteMemberButton({ id, name }: { id: number; name: string }) {
  const navigate = useNavigate();
  const del = useDeleteCfMember();
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant="outline" size="sm" className="text-red-500 hover:text-red-600">
          <Trash2 className="mr-1 h-4 w-4" /> 删除
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>删除会员 "{name}"?</AlertDialogTitle>
          <AlertDialogDescription>将同时删除所有订阅记录，此操作不可撤销。</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>取消</AlertDialogCancel>
          <AlertDialogAction
            onClick={async () => {
              try { await del.mutateAsync(id); toast.success('删除成功'); navigate('/crownflow/members'); }
              catch { toast.error('删除失败'); }
            }}
          >确认</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

function DeleteSubButton({ id }: { id: number }) {
  const del = useDeleteCfSubscription();
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <button className="rounded p-1 text-[var(--muted-foreground)] hover:text-red-500">
          <Trash2 className="h-4 w-4" />
        </button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>删除此订阅?</AlertDialogTitle>
          <AlertDialogDescription>此操作不可撤销。</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>取消</AlertDialogCancel>
          <AlertDialogAction
            onClick={async () => {
              try { await del.mutateAsync(id); toast.success('订阅已删除'); }
              catch { toast.error('删除失败'); }
            }}
          >确认</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

// ============================================================
// 编辑会员 Dialog
// ============================================================

function MemberEditDialog({ member, onClose }: { member: CfMember; onClose: () => void }) {
  const { data: categories } = useCfCategories();
  const updateMut = useUpdateCfMember();
  const [name, setName] = useState(member.name);
  const [categoryId, setCategoryId] = useState(member.category_id ? String(member.category_id) : '');
  const [reminderDays, setReminderDays] = useState(String(member.reminder_days));
  const [notes, setNotes] = useState(member.notes ?? '');

  const handleSubmit = async () => {
    if (!name.trim()) { toast.error('名称不能为空'); return; }
    try {
      await updateMut.mutateAsync({
        id: member.id,
        data: {
          name: name.trim(),
          category_id: categoryId ? Number(categoryId) : undefined,
          reminder_days: Number(reminderDays) || 7,
          notes: notes || undefined,
        },
      });
      toast.success('更新成功');
      onClose();
    } catch { toast.error('更新失败'); }
  };

  return (
    <Dialog open={true} onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>编辑会员</DialogTitle></DialogHeader>
        <div className="space-y-3">
          <div>
            <Label>会员名称 *</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div>
            <Label>分类</Label>
            <select value={categoryId} onChange={(e) => setCategoryId(e.target.value)}
              className="flex h-9 w-full rounded-md border border-[var(--input)] bg-[var(--background)] px-3 text-sm">
              <option value="">不分类</option>
              {(categories ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.icon} {c.name}</option>
              ))}
            </select>
          </div>
          <div>
            <Label>提前提醒天数</Label>
            <Input type="number" min={0} max={365} value={reminderDays} onChange={(e) => setReminderDays(e.target.value)} />
          </div>
          <div>
            <Label>备注</Label>
            <Textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" size="sm" onClick={onClose}>取消</Button>
            <Button size="sm" onClick={handleSubmit} disabled={updateMut.isPending}>
              {updateMut.isPending ? '保存中...' : '保存'}
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

// ============================================================
// 订阅创建/编辑 Dialog
// ============================================================

function SubscriptionDialog({
  memberId, subscription, onClose,
}: { memberId: number; subscription?: CfSubscription; onClose: () => void }) {
  const createMut = useCreateCfSubscription();
  const updateMut = useUpdateCfSubscription();
  const isEdit = !!subscription;

  const [level, setLevel] = useState(subscription?.level ?? '');
  const [price, setPrice] = useState(subscription ? String(subscription.price) : '');
  const [currency, setCurrency] = useState(subscription?.currency ?? 'CNY');
  const [billingCycle, setBillingCycle] = useState<CfBillingCycle>(subscription?.billing_cycle ?? 'monthly');
  const [customDays, setCustomDays] = useState(subscription?.custom_days ? String(subscription.custom_days) : '');
  const [startDate, setStartDate] = useState(subscription?.start_date ?? '');
  const [endDate, setEndDate] = useState(subscription?.end_date ?? '');
  const [channel, setChannel] = useState(subscription?.channel ?? '');
  const [notes, setNotes] = useState(subscription?.notes ?? '');

  const handleSubmit = async () => {
    if (!price || !startDate || !endDate) { toast.error('价格、开始日期、结束日期必填'); return; }
    try {
      const payload = {
        level: level || undefined,
        price: Number(price),
        currency,
        billing_cycle: billingCycle,
        custom_days: billingCycle === 'custom' ? Number(customDays) : undefined,
        start_date: startDate,
        end_date: endDate,
        channel: channel || undefined,
        notes: notes || undefined,
      };
      if (isEdit && subscription) {
        await updateMut.mutateAsync({ id: subscription.id, data: payload });
        toast.success('订阅已更新');
      } else {
        await createMut.mutateAsync({ memberId, data: payload });
        toast.success('订阅已添加');
      }
      onClose();
    } catch { toast.error(isEdit ? '更新失败' : '创建失败'); }
  };

  return (
    <Dialog open={true} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader><DialogTitle>{isEdit ? '编辑订阅' : '添加订阅'}</DialogTitle></DialogHeader>
        <div className="space-y-3">
          <div><Label>级别</Label><Input value={level} onChange={(e) => setLevel(e.target.value)} placeholder="如: Pro会员" /></div>
          <div className="grid grid-cols-2 gap-2">
            <div><Label>价格 *</Label><Input type="number" step="0.01" value={price} onChange={(e) => setPrice(e.target.value)} /></div>
            <div>
              <Label>币种</Label>
              <select value={currency} onChange={(e) => setCurrency(e.target.value)} className="flex h-9 w-full rounded-md border border-[var(--input)] bg-[var(--background)] px-3 text-sm">
                <option value="CNY">CNY ¥</option><option value="USD">USD $</option><option value="EUR">EUR €</option><option value="JPY">JPY ¥</option>
              </select>
            </div>
          </div>
          <div>
            <Label>计费周期</Label>
            <select value={billingCycle} onChange={(e) => setBillingCycle(e.target.value as CfBillingCycle)} className="flex h-9 w-full rounded-md border border-[var(--input)] bg-[var(--background)] px-3 text-sm">
              <option value="monthly">月付</option><option value="quarterly">季付</option><option value="yearly">年付</option><option value="custom">自定义</option>
            </select>
          </div>
          {billingCycle === 'custom' && (
            <div><Label>自定义天数 *</Label><Input type="number" value={customDays} onChange={(e) => setCustomDays(e.target.value)} /></div>
          )}
          <div className="grid grid-cols-2 gap-2">
            <div><Label>开始日期 *</Label><Input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} /></div>
            <div><Label>结束日期 *</Label><Input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} /></div>
          </div>
          <div><Label>渠道</Label><Input value={channel} onChange={(e) => setChannel(e.target.value)} placeholder="如: 官方渠道" /></div>
          <div><Label>备注</Label><Textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" size="sm" onClick={onClose}>取消</Button>
            <Button size="sm" onClick={handleSubmit} disabled={createMut.isPending || updateMut.isPending}>
              {createMut.isPending || updateMut.isPending ? '保存中...' : '保存'}
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
