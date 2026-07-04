import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Trash2, Pencil, Eye, Search } from 'lucide-react';
import { toast } from 'sonner';
import { GlassCard, GlassCardContent } from '@/components/ui/glass-card';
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
  useCfMembers,
  useCfCategories,
  useCreateCfMember,
  useUpdateCfMember,
  useDeleteCfMember,
} from '@/hooks/queries';
import type { CfMember } from '@/types';

const fmt = (v: number, currency = 'CNY') => {
  const symbols: Record<string, string> = { CNY: '¥', USD: '$', EUR: '€', GBP: '£', JPY: '¥' };
  return `${symbols[currency] || ''}${v.toFixed(2)}`;
};

export default function Members() {
  const navigate = useNavigate();
  const [page, setPage] = useState(1);
  const [keyword, setKeyword] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [editMember, setEditMember] = useState<CfMember | null>(null);

  const { data, isLoading } = useCfMembers({
    page,
    page_size: 20,
    keyword: keyword || undefined,
    category_id: categoryId ? Number(categoryId) : undefined,
    status: statusFilter || undefined,
    sort_by: 'created_at',
    order: 'desc',
  });

  return (
    <div className="space-y-4">
      {/* 工具栏 */}
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative">
          <Search className="absolute left-2 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--muted-foreground)]" />
          <Input
            placeholder="搜索会员名称..."
            value={keyword}
            onChange={(e) => { setKeyword(e.target.value); setPage(1); }}
            className="max-w-xs pl-8"
          />
        </div>
        <select value={categoryId} onChange={(e) => { setCategoryId(e.target.value); setPage(1); }}
          className="h-9 rounded-md border border-[var(--input)] bg-[var(--background)] px-3 text-sm">
          <option value="">全部分类</option>
          <CategoryOptions />
        </select>
        <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
          className="h-9 rounded-md border border-[var(--input)] bg-[var(--background)] px-3 text-sm">
          <option value="">全部状态</option>
          <option value="active">有效</option>
          <option value="expired">已过期</option>
        </select>
        <div className="ml-auto">
          <Button onClick={() => setShowCreate(true)}>
            <Plus className="mr-1 h-4 w-4" /> 添加会员
          </Button>
        </div>
      </div>

      {/* 表格 */}
      <GlassCard>
        <GlassCardContent className="p-0">
          {isLoading ? (
            <div className="space-y-1 p-2">
              {Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-12 rounded-lg" />)}
            </div>
          ) : (data?.items ?? []).length === 0 ? (
            <p className="py-16 text-center text-sm text-[var(--muted-foreground)]">暂无会员数据</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-xs text-[var(--muted-foreground)]">
                  <th className="px-4 py-2 text-left font-medium">名称</th>
                  <th className="px-4 py-2 text-left font-medium">分类</th>
                  <th className="px-4 py-2 text-left font-medium">最新订阅</th>
                  <th className="px-4 py-2 text-center font-medium">订阅数</th>
                  <th className="px-4 py-2 text-right font-medium">累计花费</th>
                  <th className="px-4 py-2 text-center font-medium">状态</th>
                  <th className="px-4 py-2 text-right font-medium">操作</th>
                </tr>
              </thead>
              <tbody>
                {(data?.items ?? []).map((m) => (
                  <tr
                    key={m.id}
                    className="cursor-pointer border-b border-[var(--border)]/50 transition-colors last:border-0 hover:bg-[var(--accent)]/30"
                    onClick={() => navigate(`/crownflow/members/${m.id}`)}
                  >
                    <td className="px-4 py-2.5 font-medium text-[var(--primary)]">{m.name}</td>
                    <td className="px-4 py-2.5">
                      {m.category ? (
                        <Badge variant="outline" style={{ borderColor: m.category.color || undefined, color: m.category.color || undefined }}>
                          {m.category.icon} {m.category.name}
                        </Badge>
                      ) : <span className="text-[var(--muted-foreground)]">-</span>}
                    </td>
                    <td className="px-4 py-2.5">
                      {m.latest_subscription ? (
                        <div className="text-xs">
                          <div className="font-medium">{m.latest_subscription.level || '标准版'}</div>
                          <div className="text-[var(--muted-foreground)]">
                            {fmt(Number(m.latest_subscription.price), m.latest_subscription.currency)}
                          </div>
                        </div>
                      ) : <span className="text-[var(--muted-foreground)]">无订阅</span>}
                    </td>
                    <td className="px-4 py-2.5 text-center tabular-nums">{m.subscription_count}</td>
                    <td className="px-4 py-2.5 text-right font-medium tabular-nums">{fmt(m.total_spending)}</td>
                    <td className="px-4 py-2.5 text-center">
                      <Badge variant={m.status === 'active' ? 'default' : 'secondary'}>
                        {m.status === 'active' ? '有效' : '已过期'}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="flex items-center justify-end gap-1" onClick={(e) => e.stopPropagation()}>
                        <button onClick={() => navigate(`/crownflow/members/${m.id}`)}
                          className="rounded p-1 text-[var(--muted-foreground)] hover:bg-[var(--accent)] hover:text-[var(--foreground)]" title="详情">
                          <Eye className="h-4 w-4" />
                        </button>
                        <button onClick={() => setEditMember(m)}
                          className="rounded p-1 text-[var(--muted-foreground)] hover:bg-[var(--accent)] hover:text-[var(--foreground)]" title="编辑">
                          <Pencil className="h-4 w-4" />
                        </button>
                        <DeleteButton id={m.id} name={m.name} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </GlassCardContent>
      </GlassCard>

      {/* 分页 */}
      {(data?.total ?? 0) > 20 && (
        <div className="flex items-center justify-center gap-2">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>上一页</Button>
          <span className="text-sm text-[var(--muted-foreground)]">
            {page} / {Math.ceil((data?.total ?? 0) / 20)}
          </span>
          <Button variant="outline" size="sm" disabled={(data?.total ?? 0) <= page * 20} onClick={() => setPage((p) => p + 1)}>下一页</Button>
        </div>
      )}

      {/* 创建/编辑 Dialog */}
      {showCreate && <MemberDialog onClose={() => setShowCreate(false)} />}
      {editMember && <MemberDialog member={editMember} onClose={() => setEditMember(null)} />}
    </div>
  );
}

function CategoryOptions() {
  const { data: categories } = useCfCategories();
  return (
    <>
      {(categories ?? []).map((c) => (
        <option key={c.id} value={c.id}>{c.icon} {c.name}</option>
      ))}
    </>
  );
}

function DeleteButton({ id, name }: { id: number; name: string }) {
  const del = useDeleteCfMember();
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <button className="rounded p-1 text-[var(--muted-foreground)] hover:bg-[var(--accent)] hover:text-red-500" title="删除">
          <Trash2 className="h-4 w-4" />
        </button>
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
              try { await del.mutateAsync(id); toast.success('删除成功'); }
              catch { toast.error('删除失败'); }
            }}
          >确认</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

// ============================================================
// 会员创建/编辑 Dialog
// ============================================================

function MemberDialog({ member, onClose }: { member?: CfMember; onClose: () => void }) {
  const { data: categories } = useCfCategories();
  const createMut = useCreateCfMember();
  const updateMut = useUpdateCfMember();
  const isEdit = !!member;

  const [name, setName] = useState(member?.name ?? '');
  const [categoryId, setCategoryId] = useState(member?.category_id ? String(member.category_id) : '');
  const [reminderDays, setReminderDays] = useState(String(member?.reminder_days ?? 7));
  const [notes, setNotes] = useState(member?.notes ?? '');

  const handleSubmit = async () => {
    if (!name.trim()) { toast.error('名称不能为空'); return; }
    try {
      const payload = {
        name: name.trim(),
        category_id: categoryId ? Number(categoryId) : undefined,
        reminder_days: Number(reminderDays) || 7,
        notes: notes || undefined,
      };
      if (isEdit && member) {
        await updateMut.mutateAsync({ id: member.id, data: payload });
        toast.success('更新成功');
      } else {
        await createMut.mutateAsync(payload);
        toast.success('创建成功');
      }
      onClose();
    } catch { toast.error(isEdit ? '更新失败' : '创建失败'); }
  };

  return (
    <Dialog open={true} onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>{isEdit ? '编辑会员' : '添加会员'}</DialogTitle></DialogHeader>
        <div className="space-y-3">
          <div>
            <Label>会员名称 *</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="如: QQ音乐、Netflix" />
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
            <Textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} placeholder="备注信息" />
          </div>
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
