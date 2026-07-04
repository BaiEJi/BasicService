import { useState } from 'react';
import { toast } from 'sonner';
import { Plus, Pencil, Trash2, Search } from 'lucide-react';
import {
  GlassCard,
  GlassCardHeader,
  GlassCardTitle,
  GlassCardDescription,
  GlassCardContent,
} from '@/components/ui/glass-card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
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
  useCfCategories,
  useCreateCfCategory,
  useUpdateCfCategory,
  useDeleteCfCategory,
} from '@/hooks/queries';
import type { CfCategory } from '@/types';

export default function CrownFlowSettings() {
  const { data: categories, isLoading } = useCfCategories();
  const [editing, setEditing] = useState<CfCategory | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [search, setSearch] = useState('');

  const filtered = (categories ?? []).filter((c) =>
    !search.trim() || c.name.toLowerCase().includes(search.toLowerCase().trim())
  );

  return (
    <div className="space-y-4">
      <GlassCard>
        <GlassCardHeader>
          <div className="flex items-center justify-between">
            <div>
              <GlassCardTitle>分类管理</GlassCardTitle>
              <GlassCardDescription>管理会员订阅的分类（名称、图标、颜色）</GlassCardDescription>
            </div>
            <Button size="sm" onClick={() => setShowCreate(true)}>
              <Plus className="mr-1 h-4 w-4" /> 添加分类
            </Button>
          </div>
        </GlassCardHeader>
        <GlassCardContent>
          <div className="relative mb-4 max-w-xs">
            <Search className="absolute left-2 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--muted-foreground)]" />
            <Input placeholder="搜索分类名称" value={search} onChange={(e) => setSearch(e.target.value)} className="pl-8" />
          </div>

          {isLoading ? (
            <div className="space-y-2">
              {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-12 rounded-lg" />)}
            </div>
          ) : filtered.length === 0 ? (
            <p className="py-12 text-center text-sm text-[var(--muted-foreground)]">
              {search ? '未找到匹配的分类' : '暂无分类，点击右上角创建'}
            </p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-xs text-[var(--muted-foreground)]">
                  <th className="px-3 py-2 text-center font-medium w-16">图标</th>
                  <th className="px-3 py-2 text-left font-medium">名称</th>
                  <th className="px-3 py-2 text-left font-medium">颜色</th>
                  <th className="px-3 py-2 text-left font-medium">创建时间</th>
                  <th className="px-3 py-2 text-right font-medium w-32">操作</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((cat) => (
                  <tr key={cat.id} className="border-b border-[var(--border)]/50 transition-colors last:border-0 hover:bg-[var(--accent)]/20">
                    <td className="px-3 py-2.5 text-center text-xl">{cat.icon || '📦'}</td>
                    <td className="px-3 py-2.5 font-medium">{cat.name}</td>
                    <td className="px-3 py-2.5">
                      {cat.color ? (
                        <div className="flex items-center gap-2">
                          <span className="inline-block h-5 w-5 rounded-full border border-[var(--border)]" style={{ background: cat.color }} />
                          <code className="text-xs text-[var(--muted-foreground)]">{cat.color}</code>
                        </div>
                      ) : <span className="text-[var(--muted-foreground)]">-</span>}
                    </td>
                    <td className="px-3 py-2.5 text-xs text-[var(--muted-foreground)]">
                      {new Date(cat.created_at).toLocaleString('zh-CN')}
                    </td>
                    <td className="px-3 py-2.5">
                      <div className="flex items-center justify-end gap-1">
                        <button onClick={() => setEditing(cat)} className="rounded p-1.5 text-[var(--muted-foreground)] hover:bg-[var(--accent)] hover:text-[var(--foreground)]" title="编辑">
                          <Pencil className="h-4 w-4" />
                        </button>
                        <DeleteButton id={cat.id} name={cat.name} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </GlassCardContent>
      </GlassCard>

      {(showCreate || editing) && (
        <CategoryDialog category={editing} onClose={() => { setShowCreate(false); setEditing(null); }} />
      )}
    </div>
  );
}

function DeleteButton({ id, name }: { id: number; name: string }) {
  const del = useDeleteCfCategory();
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <button className="rounded p-1.5 text-[var(--muted-foreground)] hover:bg-[var(--accent)] hover:text-red-500" title="删除">
          <Trash2 className="h-4 w-4" />
        </button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>删除分类 "{name}"?</AlertDialogTitle>
          <AlertDialogDescription>若该分类下有会员，将无法删除。</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>取消</AlertDialogCancel>
          <AlertDialogAction
            onClick={async () => {
              try { await del.mutateAsync(id); toast.success('分类已删除'); }
              catch { toast.error('删除失败（可能该分类下有会员）'); }
            }}
          >确认</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

function CategoryDialog({ category, onClose }: { category: CfCategory | null; onClose: () => void }) {
  const createMut = useCreateCfCategory();
  const updateMut = useUpdateCfCategory();
  const isEdit = !!category;

  const [name, setName] = useState(category?.name ?? '');
  const [icon, setIcon] = useState(category?.icon ?? '');
  const [color, setColor] = useState(category?.color ?? '#722ed1');

  const handleSubmit = async () => {
    if (!name.trim()) { toast.error('名称不能为空'); return; }
    try {
      const payload = { name: name.trim(), icon: icon || undefined, color };
      if (isEdit && category) {
        await updateMut.mutateAsync({ id: category.id, data: payload });
        toast.success('分类已更新');
      } else {
        await createMut.mutateAsync(payload);
        toast.success('分类已创建');
      }
      onClose();
    } catch { toast.error(isEdit ? '更新失败' : '创建失败（名称可能已存在）'); }
  };

  return (
    <Dialog open={true} onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>{isEdit ? '编辑分类' : '添加分类'}</DialogTitle></DialogHeader>
        <div className="space-y-4">
          <div>
            <Label>分类名称 *</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="分类名称" maxLength={50} />
          </div>
          <div>
            <Label>图标 (Emoji)</Label>
            <Input value={icon} onChange={(e) => setIcon(e.target.value)} placeholder="如: 🎬 🎵 💻" maxLength={10} />
            <p className="mt-1 text-xs text-[var(--muted-foreground)]">
              可在 <a href="https://www.emojiall.com/zh-hans" target="_blank" rel="noopener noreferrer" className="underline">emojiall.com</a> 查找图标
            </p>
          </div>
          <div>
            <Label>颜色</Label>
            <div className="flex items-center gap-3">
              <div className="relative">
                <input
                  type="color"
                  value={color}
                  onChange={(e) => setColor(e.target.value)}
                  className="h-9 w-9 cursor-pointer rounded-md border border-[var(--input)] bg-[var(--background)] p-0.5"
                />
              </div>
              <code className="rounded-md border border-[var(--border)] bg-[var(--accent)]/30 px-2 py-1 text-sm font-mono">{color}</code>
            </div>
          </div>

          {/* 预览 */}
          <div className="rounded-lg border border-[var(--border)] p-3">
            <div className="flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-md text-base" style={{ background: color + '20' }}>
                {icon || '?'}
              </span>
              <span className="rounded-full px-2 py-0.5 text-xs font-medium" style={{ background: color + '20', color }}>
                {name || '分类名称'}
              </span>
            </div>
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
