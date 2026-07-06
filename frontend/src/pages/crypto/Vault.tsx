import React, { useState } from 'react';
import { GlassCard } from '@/components/ui/glass-card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetFooter } from '@/components/ui/sheet';
import { AlertDialog, AlertDialogContent, AlertDialogHeader, AlertDialogTitle, AlertDialogDescription, AlertDialogAction, AlertDialogCancel, AlertDialogTrigger } from '@/components/ui/alert-dialog';
import { Badge } from '@/components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Button } from '@/components/ui/button';
import { toast } from 'sonner';
import { Plus, Pencil, Trash2, Shield, Copy, Search } from 'lucide-react';
import {
  useCryptoVaultRecords,
  useCreateCryptoVaultRecord,
  useUpdateCryptoVaultRecord,
  useDeleteCryptoVaultRecord,
} from '@/hooks/queries';
import { cryptoVaultApi } from '@/services/api';
import type { CryptoVaultRecord, CryptoVaultCategory } from '@/types';
import { copyToClipboard } from '@/lib/clipboard';
import dayjs from 'dayjs';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm, Controller } from 'react-hook-form';
import { z } from 'zod';

const CATEGORY_LABELS: Record<CryptoVaultCategory, string> = {
  api_key: 'API Key',
  password: '密码',
  note: '笔记',
  certificate: '证书',
  other: '其他',
};

const CATEGORY_VARIANTS: Record<CryptoVaultCategory, 'default' | 'secondary' | 'outline' | 'destructive'> = {
  api_key: 'default',
  password: 'destructive',
  note: 'secondary',
  certificate: 'outline',
  other: 'outline',
};

const CATEGORIES: CryptoVaultCategory[] = ['api_key', 'password', 'note', 'certificate', 'other'];

const vaultFormSchema = z.object({
  name: z.string().min(1, '请输入名称'),
  category: z.enum(['api_key', 'password', 'note', 'certificate', 'other']),
  plaintext: z.string().min(1, '请输入内容'),
});
type VaultFormValues = z.infer<typeof vaultFormSchema>;

const Vault: React.FC = () => {
  const { data: records = [], isLoading } = useCryptoVaultRecords();
  const createRecord = useCreateCryptoVaultRecord();
  const updateRecord = useUpdateCryptoVaultRecord();
  const deleteRecord = useDeleteCryptoVaultRecord();

  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [isEditOpen, setIsEditOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [deletingRecordId, setDeletingRecordId] = useState<number | null>(null);
  const [editingRecord, setEditingRecord] = useState<CryptoVaultRecord | null>(null);
  const [search, setSearch] = useState('');
  const [copyingId, setCopyingId] = useState<number | null>(null);

  const { control, handleSubmit, reset } = useForm<VaultFormValues>({
    resolver: zodResolver(vaultFormSchema),
    defaultValues: { name: '', category: 'api_key', plaintext: '' },
  });

  const openCreate = () => {
    reset({ name: '', category: 'api_key', plaintext: '' });
    setIsCreateOpen(true);
  };

  const openEdit = (record: CryptoVaultRecord) => {
    setEditingRecord(record);
    reset({ name: record.name, category: record.category, plaintext: '' });
    setIsEditOpen(true);
  };

  const handleCreate = (values: VaultFormValues) => {
    createRecord.mutate(values, {
      onSuccess: () => {
        toast.success('保存成功');
        setIsCreateOpen(false);
        reset();
      },
      onError: () => toast.error('保存失败'),
    });
  };

  const handleUpdate = (values: VaultFormValues) => {
    if (!editingRecord) return;
    const data: { name: string; category: CryptoVaultCategory; plaintext?: string } = {
      name: values.name,
      category: values.category,
    };
    if (values.plaintext) {
      data.plaintext = values.plaintext;
    }
    updateRecord.mutate(
      { id: editingRecord.id, data },
      {
        onSuccess: () => {
          toast.success('更新成功');
          setIsEditOpen(false);
          setEditingRecord(null);
        },
        onError: () => toast.error('更新失败'),
      }
    );
  };

  const handleDelete = (id: number) => {
    deleteRecord.mutate(id, {
      onSuccess: () => {
        toast.success('删除成功');
        setIsDeleteOpen(false);
        setDeletingRecordId(null);
      },
      onError: () => toast.error('删除失败'),
    });
  };

  const handleCopy = async (record: CryptoVaultRecord) => {
    setCopyingId(record.id);
    try {
      const { plaintext } = await cryptoVaultApi.copy(record.id);
      const ok = await copyToClipboard(plaintext);
      if (ok) toast.success('已复制到剪贴板');
      else toast.error('复制失败');
    } catch {
      toast.error('获取明文失败');
    } finally {
      setCopyingId(null);
    }
  };

  const filteredRecords = React.useMemo(() => {
    if (!search.trim()) return records;
    const kw = search.trim().toLowerCase();
    return records.filter(
      (r) =>
        r.name.toLowerCase().includes(kw) ||
        CATEGORY_LABELS[r.category].toLowerCase().includes(kw)
    );
  }, [records, search]);

  const columns: Column<CryptoVaultRecord>[] = [
    {
      key: 'name',
      header: '名称',
      sortable: true,
      render: (row) => row.name,
    },
    {
      key: 'category',
      header: '分类',
      sortable: true,
      render: (row) => (
        <Badge variant={CATEGORY_VARIANTS[row.category]}>
          {CATEGORY_LABELS[row.category]}
        </Badge>
      ),
    },
    {
      key: 'updated_at',
      header: '更新时间',
      sortable: true,
      sortValue: (row) => row.updated_at || row.created_at,
      render: (row) =>
        dayjs(row.updated_at || row.created_at).format('YYYY-MM-DD HH:mm'),
    },
    {
      key: 'actions',
      header: '操作',
      render: (row) => (
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => handleCopy(row)}
            disabled={copyingId === row.id}
          >
            <Copy className="h-4 w-4" />
          </Button>
          <Button variant="ghost" size="sm" onClick={() => openEdit(row)}>
            <Pencil className="h-4 w-4" />
          </Button>
          <AlertDialog
            open={isDeleteOpen && deletingRecordId === row.id}
            onOpenChange={(open) => {
              if (!open) {
                setIsDeleteOpen(false);
                setDeletingRecordId(null);
              }
            }}
          >
            <AlertDialogTrigger asChild>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setDeletingRecordId(row.id)}
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>确定删除此记录？</AlertDialogTitle>
                <AlertDialogDescription>
                  删除后无法恢复，请确认已备份重要内容。
                </AlertDialogDescription>
              </AlertDialogHeader>
              <div className="flex justify-end gap-2 mt-4">
                <AlertDialogCancel>取消</AlertDialogCancel>
                <AlertDialogAction onClick={() => handleDelete(row.id)}>
                  删除
                </AlertDialogAction>
              </div>
            </AlertDialogContent>
          </AlertDialog>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:justify-between sm:items-center gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">保险库</h1>
          <p className="text-sm text-muted-foreground mt-1">
            加密存储 API Key、密码、证书等敏感内容。明文仅允许复制到剪贴板，不在页面上显示。
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4 mr-2" />
          新建记录
        </Button>
      </div>

      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="搜索名称或分类..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      <GlassCard className="p-0">
        <DataTable
          columns={columns}
          data={filteredRecords}
          loading={isLoading}
          rowKey={(row) => row.id}
          emptyIcon={Shield}
          emptyTitle="还没有加密记录"
          emptyDescription="点击右上角新建记录开始存储敏感数据。"
        />
      </GlassCard>

      {/* 新建记录 Sheet */}
      <Sheet open={isCreateOpen} onOpenChange={setIsCreateOpen}>
        <SheetContent className="flex flex-col w-full sm:max-w-xl">
          <SheetHeader>
            <SheetTitle>新建加密记录</SheetTitle>
          </SheetHeader>
          <form
            onSubmit={handleSubmit(handleCreate)}
            className="flex-1 overflow-y-auto px-4 pb-4 space-y-4"
          >
            <div>
              <Label className="block mb-1.5">名称</Label>
              <Controller
                name="name"
                control={control}
                render={({ field }) => <Input {...field} placeholder="例如：GitHub API Key" />}
              />
            </div>
            <div>
              <Label className="block mb-1.5">分类</Label>
              <Controller
                name="category"
                control={control}
                render={({ field }) => (
                  <Select onValueChange={field.onChange} defaultValue={field.value}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {CATEGORIES.map((cat) => (
                        <SelectItem key={cat} value={cat}>
                          {CATEGORY_LABELS[cat]}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            </div>
            <div>
              <Label className="block mb-1.5">明文内容</Label>
              <Controller
                name="plaintext"
                control={control}
                render={({ field }) => (
                  <Textarea {...field} rows={6} placeholder="输入要加密的敏感内容..." />
                )}
              />
            </div>
            <SheetFooter className="pt-4">
              <Button type="button" variant="outline" onClick={() => setIsCreateOpen(false)}>
                取消
              </Button>
              <Button type="submit" disabled={createRecord.isPending}>
                {createRecord.isPending ? '保存中...' : '保存'}
              </Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>

      {/* 编辑记录 Sheet */}
      <Sheet
        open={isEditOpen}
        onOpenChange={(open) => {
          setIsEditOpen(open);
          if (!open) setEditingRecord(null);
        }}
      >
        <SheetContent className="flex flex-col w-full sm:max-w-xl">
          <SheetHeader>
            <SheetTitle>编辑加密记录</SheetTitle>
          </SheetHeader>
          <form
            onSubmit={handleSubmit(handleUpdate)}
            className="flex-1 overflow-y-auto px-4 pb-4 space-y-4"
          >
            <div>
              <Label className="block mb-1.5">名称</Label>
              <Controller
                name="name"
                control={control}
                render={({ field }) => <Input {...field} />}
              />
            </div>
            <div>
              <Label className="block mb-1.5">分类</Label>
              <Controller
                name="category"
                control={control}
                render={({ field }) => (
                  <Select onValueChange={field.onChange} value={field.value}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {CATEGORIES.map((cat) => (
                        <SelectItem key={cat} value={cat}>
                          {CATEGORY_LABELS[cat]}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            </div>
            <div>
              <Label className="block mb-1.5">新的明文内容（留空则不修改）</Label>
              <Controller
                name="plaintext"
                control={control}
                render={({ field }) => (
                  <Textarea {...field} rows={6} placeholder="输入新的敏感内容以重新加密..." />
                )}
              />
            </div>
            <SheetFooter className="pt-4">
              <Button type="button" variant="outline" onClick={() => setIsEditOpen(false)}>
                取消
              </Button>
              <Button type="submit" disabled={updateRecord.isPending}>
                {updateRecord.isPending ? '保存中...' : '保存'}
              </Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>
    </div>
  );
};

export default Vault;
