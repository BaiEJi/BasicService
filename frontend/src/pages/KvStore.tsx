import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Eye, Pencil, Trash2, Database } from 'lucide-react';
import { toast } from 'sonner';
import { GlassCard } from '@/components/ui/glass-card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetFooter } from '@/components/ui/sheet';
import { AlertDialog, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogAction, AlertDialogCancel, AlertDialogTrigger } from '@/components/ui/alert-dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { GradientButton } from '@/components/ui/gradient-button';
import { useSpaces, useCreateSpace, useUpdateSpace, useDeleteSpace, usePrefetchSpace } from '@/hooks/queries';
import type { Space, SpaceCreate, SpaceUpdate } from '@/types';
import dayjs from 'dayjs';

const emptyForm: SpaceCreate = { name: '', description: '', visibility: 'private', rate_limit: 100 };

const KvStore: React.FC = () => {
  const navigate = useNavigate();
  const { data: spaces = [], isLoading } = useSpaces();
  const createSpace = useCreateSpace();
  const updateSpace = useUpdateSpace();
  const deleteSpace = useDeleteSpace();
  const prefetchSpace = usePrefetchSpace();

  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [isEditOpen, setIsEditOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [editingSpace, setEditingSpace] = useState<Space | null>(null);
  const [deletingSpaceId, setDeletingSpaceId] = useState<number | null>(null);
  const [formData, setFormData] = useState<SpaceCreate | SpaceUpdate>(emptyForm);

  const handleCreateSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    createSpace.mutate(formData as SpaceCreate, {
      onSuccess: () => { toast.success('创建成功'); setIsCreateOpen(false); setFormData(emptyForm); },
      onError: () => toast.error('创建失败'),
    });
  };

  const handleEditSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingSpace) return;
    updateSpace.mutate(
      { id: editingSpace.id, data: formData as SpaceUpdate },
      {
        onSuccess: () => { toast.success('更新成功'); setIsEditOpen(false); setEditingSpace(null); setFormData(emptyForm); },
        onError: () => toast.error('更新失败'),
      }
    );
  };

  const handleDelete = () => {
    if (!deletingSpaceId) return;
    deleteSpace.mutate(deletingSpaceId, {
      onSuccess: () => { toast.success('删除成功'); setIsDeleteOpen(false); setDeletingSpaceId(null); },
      onError: () => toast.error('删除失败'),
    });
  };

  const handleEdit = (record: Space) => {
    setEditingSpace(record);
    setFormData({ name: record.name, description: record.description || '', visibility: record.visibility, rate_limit: record.rate_limit });
    setIsEditOpen(true);
  };

  const columns: Column<Space>[] = [
    {
      key: 'name', header: '名称', sortable: true,
      render: (row) => (
        <button type="button" onClick={() => navigate(`/kvstore/${row.id}`)} onMouseEnter={() => prefetchSpace(row.id)} className="text-[var(--primary)] hover:underline text-left">
          {row.name}
        </button>
      ),
    },
    {
      key: 'visibility', header: '可见性', sortable: true,
      render: (row) => (
        <Badge variant={row.visibility === 'public' ? 'default' : 'secondary'}>
          {row.visibility === 'public' ? '公开' : '私有'}
        </Badge>
      ),
    },
    { key: 'description', header: '描述', width: 300, sortable: true, render: (row) => <span className="text-muted-foreground">{row.description || '-'}</span> },
    { key: 'rate_limit', header: '限流/分', sortable: true, render: (row) => row.rate_limit },
    { key: 'created_at', header: '创建时间', sortable: true, render: (row) => dayjs(row.created_at).format('YYYY-MM-DD HH:mm') },
    {
      key: 'actions', header: '操作',
      render: (row) => (
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="sm" onClick={() => navigate(`/kvstore/${row.id}`)}><Eye className="h-4 w-4" /></Button>
          <Button variant="ghost" size="sm" onClick={() => handleEdit(row)}><Pencil className="h-4 w-4" /></Button>
          <AlertDialog open={isDeleteOpen && deletingSpaceId === row.id} onOpenChange={(open) => { if (!open) { setIsDeleteOpen(false); setDeletingSpaceId(null); } }}>
            <AlertDialogTrigger asChild>
              <Button variant="ghost" size="sm" onClick={() => { setDeletingSpaceId(row.id); setIsDeleteOpen(true); }}><Trash2 className="h-4 w-4" /></Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader><AlertDialogTitle>删除 Space</AlertDialogTitle><AlertDialogDescription>删除将级联删除其下所有 KV，确定吗？</AlertDialogDescription></AlertDialogHeader>
              <AlertDialogFooter><AlertDialogCancel>取消</AlertDialogCancel><AlertDialogAction onClick={handleDelete}>确认</AlertDialogAction></AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">KV 存储</h1>
          <p className="text-sm text-muted-foreground mt-1">管理你的键值空间。</p>
        </div>
        <Button onClick={() => { setFormData(emptyForm); setIsCreateOpen(true); }}>
          <Plus className="h-4 w-4 mr-2" />新建 Space
        </Button>
      </div>

      <GlassCard className="p-0">
        <DataTable columns={columns} data={spaces} loading={isLoading} rowKey={(row) => row.id}
          emptyIcon={Database} emptyTitle="还没有 Space"
          emptyAction={<GradientButton onClick={() => setIsCreateOpen(true)}>新建 Space</GradientButton>}
        />
      </GlassCard>

      {/* 新建 Space Sheet */}
      <Sheet open={isCreateOpen} onOpenChange={(open) => { setIsCreateOpen(open); if (!open) setFormData(emptyForm); }}>
        <SheetContent className="flex flex-col w-full sm:max-w-2xl">
          <SheetHeader><SheetTitle>新建 Space</SheetTitle></SheetHeader>
          <form onSubmit={handleCreateSubmit} className="flex-1 overflow-y-auto px-4 pb-4 space-y-4">
            <div><Label className="block mb-1.5">名称</Label>
              <Input value={formData.name as string} onChange={(e) => setFormData({ ...formData, name: e.target.value })} required />
            </div>
            <div><Label className="block mb-1.5">描述</Label>
              <Textarea value={formData.description as string} onChange={(e) => setFormData({ ...formData, description: e.target.value })} rows={3} />
            </div>
            <div><Label className="block mb-1.5">可见性</Label>
              <RadioGroup value={formData.visibility as string} onValueChange={(v) => setFormData({ ...formData, visibility: v as 'private' | 'public' })}>
                <div className="flex items-center space-x-2"><RadioGroupItem value="private" id="private" /><Label htmlFor="private">私有</Label></div>
                <div className="flex items-center space-x-2"><RadioGroupItem value="public" id="public" /><Label htmlFor="public">公开</Label></div>
              </RadioGroup>
            </div>
            <div><Label className="block mb-1.5">限流（请求/分钟）</Label>
              <Input type="number" min={1} value={formData.rate_limit as number} onChange={(e) => setFormData({ ...formData, rate_limit: Number(e.target.value) })} />
              <p className="text-xs text-muted-foreground mt-1">所有用户共享此限流值</p>
            </div>
            <SheetFooter className="pt-4">
              <Button type="button" variant="outline" onClick={() => setIsCreateOpen(false)}>取消</Button>
              <Button type="submit" disabled={createSpace.isPending}>{createSpace.isPending ? '创建中...' : '创建'}</Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>

      {/* 编辑 Space Sheet */}
      <Sheet open={isEditOpen} onOpenChange={(open) => { setIsEditOpen(open); if (!open) { setEditingSpace(null); setFormData(emptyForm); } }}>
        <SheetContent className="flex flex-col w-full sm:max-w-2xl">
          <SheetHeader><SheetTitle>编辑 Space</SheetTitle></SheetHeader>
          <form onSubmit={handleEditSubmit} className="flex-1 overflow-y-auto px-4 pb-4 space-y-4">
            <div><Label className="block mb-1.5">名称</Label>
              <Input value={formData.name as string} onChange={(e) => setFormData({ ...formData, name: e.target.value })} required />
            </div>
            <div><Label className="block mb-1.5">描述</Label>
              <Textarea value={formData.description as string} onChange={(e) => setFormData({ ...formData, description: e.target.value })} rows={3} />
            </div>
            <div><Label className="block mb-1.5">可见性</Label>
              <RadioGroup value={formData.visibility as string} onValueChange={(v) => setFormData({ ...formData, visibility: v as 'private' | 'public' })}>
                <div className="flex items-center space-x-2"><RadioGroupItem value="private" id="edit-private" /><Label htmlFor="edit-private">私有</Label></div>
                <div className="flex items-center space-x-2"><RadioGroupItem value="public" id="edit-public" /><Label htmlFor="edit-public">公开</Label></div>
              </RadioGroup>
            </div>
            <div><Label className="block mb-1.5">限流（请求/分钟）</Label>
              <Input type="number" min={1} value={formData.rate_limit as number} onChange={(e) => setFormData({ ...formData, rate_limit: Number(e.target.value) })} />
            </div>
            <SheetFooter className="pt-4">
              <Button type="button" variant="outline" onClick={() => setIsEditOpen(false)}>取消</Button>
              <Button type="submit" disabled={updateSpace.isPending}>{updateSpace.isPending ? '保存中...' : '保存'}</Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>
    </div>
  );
};

export default KvStore;
