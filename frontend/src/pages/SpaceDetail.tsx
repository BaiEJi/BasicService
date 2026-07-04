import React, { useState, useEffect, useCallback } from 'react';
import { GlassCard } from '@/components/ui/glass-card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Badge } from '@/components/ui/badge';
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from '@/components/ui/alert-dialog';
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetFooter } from '@/components/ui/sheet';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Skeleton } from '@/components/ui/skeleton';
import { toast } from 'sonner';
import { ArrowLeft, Plus, Pencil, Trash2, Upload, Download, Search, Maximize2, Copy, Check, Wand2, ShieldCheck } from 'lucide-react';
import { useNavigate, useParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import dayjs from 'dayjs';
import { useSpace, useKeys, useCreateKey, useUpdateKey, useDeleteKey, useImportKeys, useExportKeys } from '@/hooks/queries';
import type { KvEntry, KvCreate, KvUpdate } from '@/types';
import { useDebouncedValue } from '@/hooks/use-debounced-value';
import { copyToClipboard } from '@/lib/clipboard';

const kvSchema = z.object({
  key: z.string().min(1, '请输入 Key'),
  value: z.string().min(1, '请输入 Value'),
  description: z.string().optional(),
  value_type: z.enum(['string', 'json']),
});
type KvFormValues = z.infer<typeof kvSchema>;

const importSchema = z.object({
  importText: z.string().min(1, '请输入有效的 JSON 数组'),
  importStrategy: z.enum(['skip', 'overwrite']),
});
type ImportFormValues = z.infer<typeof importSchema>;

/** 带 JSON 格式化、校验、放大、复制的值编辑器。 */
const ValueEditor: React.FC<{
  value: string;
  onChange: (v: string) => void;
  isJson: boolean;
  error?: string;
}> = ({ value, onChange, isJson, error }) => {
  const [fullscreen, setFullscreen] = useState(false);
  const [copied, setCopied] = useState(false);
  const [jsonValid, setJsonValid] = useState<boolean | null>(null);

  useEffect(() => {
    if (!isJson || !value) { setJsonValid(null); return; }
    try { JSON.parse(value); setJsonValid(true); } catch { setJsonValid(false); }
  }, [value, isJson]);

  const formatJson = useCallback(() => {
    if (!value) return;
    try {
      const parsed = JSON.parse(value);
      onChange(JSON.stringify(parsed, null, 2));
      toast.success('已格式化');
    } catch {
      toast.error('JSON 格式错误，无法格式化');
    }
  }, [value, onChange]);

  const validateJson = useCallback(() => {
    if (!value) { toast.warning('内容为空'); return; }
    try { JSON.parse(value); toast.success('JSON 校验通过'); }
    catch (e) { toast.error(`JSON 校验失败: ${(e as Error).message}`); }
  }, [value]);

  const copyValue = useCallback(async () => {
    const ok = await copyToClipboard(value);
    if (ok) {
      setCopied(true);
      toast.success('已复制');
      setTimeout(() => setCopied(false), 2000);
    } else {
      toast.error('复制失败');
    }
  }, [value]);

  const Toolbar = (
    <div className="flex items-center gap-1 mb-1.5">
      {isJson && (
        <>
          <Button type="button" variant="ghost" size="sm" onClick={formatJson} title="格式化 JSON">
            <Wand2 className="h-3.5 w-3.5" />
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={validateJson} title="校验 JSON">
            <ShieldCheck className={`h-3.5 w-3.5 ${jsonValid === false ? 'text-[var(--destructive)]' : jsonValid === true ? 'text-[var(--success)]' : ''}`} />
          </Button>
          {jsonValid !== null && (
            <span className={`text-xs ${jsonValid ? 'text-[var(--success)]' : 'text-[var(--destructive)]'}`}>
              {jsonValid ? '有效' : '无效'}
            </span>
          )}
        </>
      )}
      <div className="ml-auto flex items-center gap-1">
        <Button type="button" variant="ghost" size="sm" onClick={copyValue} title="复制">
          {copied ? <Check className="h-3.5 w-3.5 text-[var(--success)]" /> : <Copy className="h-3.5 w-3.5" />}
        </Button>
        <Button type="button" variant="ghost" size="sm" onClick={() => setFullscreen(true)} title="放大编辑">
          <Maximize2 className="h-3.5 w-3.5" />
        </Button>
      </div>
    </div>
  );

  return (
    <div>
      {Toolbar}
      <Textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        rows={isJson ? 10 : 5}
        placeholder={isJson ? '{"key": "value"}' : '输入值...'}
        className={`font-mono text-sm ${isJson && jsonValid === false ? 'border-[var(--destructive)]' : ''}`}
      />
      {error && <p className="text-sm text-[var(--destructive)] mt-1">{error}</p>}
      <Dialog open={fullscreen} onOpenChange={setFullscreen}>
        <DialogContent className="max-w-4xl h-[80vh]">
          <DialogHeader>
            <DialogTitle>放大编辑{isJson ? ' (JSON)' : ''}</DialogTitle>
          </DialogHeader>
          {isJson && (
            <div className="flex items-center gap-2 px-1 pb-2">
              <Button type="button" variant="outline" size="sm" onClick={formatJson}><Wand2 className="h-3.5 w-3.5 mr-1" />格式化</Button>
              <Button type="button" variant="outline" size="sm" onClick={validateJson}><ShieldCheck className="h-3.5 w-3.5 mr-1" />校验</Button>
              <Button type="button" variant="outline" size="sm" onClick={copyValue}><Copy className="h-3.5 w-3.5 mr-1" />复制</Button>
            </div>
          )}
          <Textarea
            value={value}
            onChange={(e) => onChange(e.target.value)}
            className="font-mono text-sm flex-1 resize-none"
            style={{ minHeight: 'calc(80vh - 140px)' }}
          />
          <div className="flex justify-end pt-2">
            <Button onClick={() => setFullscreen(false)}>完成</Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
};

const SpaceDetail: React.FC = () => {
  const { sid } = useParams<{ sid: string }>();
  const navigate = useNavigate();
  const spaceId = Number(sid);

  const [search, setSearch] = useState('');
  const debouncedSearch = useDebouncedValue(search, 300);

  const { data: space, isLoading: spaceLoading } = useSpace(spaceId);
  const { data: keys = [], isLoading: keysLoading } = useKeys(spaceId, debouncedSearch);

  const createKey = useCreateKey(spaceId);
  const updateKey = useUpdateKey(spaceId);
  const deleteKey = useDeleteKey(spaceId);
  const importKeys = useImportKeys(spaceId);
  const exportKeys = useExportKeys(spaceId);

  const [crudOpen, setCrudOpen] = useState(false);
  const [editingEntry, setEditingEntry] = useState<KvEntry | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<string | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [formValue, setFormValue] = useState('');

  const { register, handleSubmit, reset, watch, setValue, formState: { errors } } = useForm<KvFormValues>({
    resolver: zodResolver(kvSchema), defaultValues: { key: '', value: '', description: '', value_type: 'string' },
  });
  const valueType = watch('value_type');

  const { register: registerImport, handleSubmit: handleSubmitImport, reset: resetImport, formState: { errors: importErrors } } = useForm<ImportFormValues>({
    resolver: zodResolver(importSchema), defaultValues: { importText: '', importStrategy: 'skip' },
  });

  const openCreate = () => {
    setEditingEntry(null);
    reset({ key: '', value: '', description: '', value_type: 'string' });
    setFormValue('');
    setCrudOpen(true);
  };

  const openEdit = (entry: KvEntry) => {
    setEditingEntry(entry);
    reset({ key: entry.key, value: entry.value, description: entry.description || '', value_type: entry.value_type });
    setFormValue(entry.value);
    setCrudOpen(true);
  };

  const handleValueChange = (v: string) => {
    setFormValue(v);
    setValue('value', v);
  };

  const onCrudSubmit = (values: KvFormValues) => {
    if (editingEntry) {
      const data: KvUpdate = { value: values.value, description: values.description, value_type: values.value_type };
      updateKey.mutate({ key: editingEntry.key, data }, {
        onSuccess: () => { toast.success('更新成功'); setCrudOpen(false); },
        onError: () => toast.error('更新失败'),
      });
    } else {
      createKey.mutate(values as KvCreate, {
        onSuccess: () => { toast.success('创建成功'); setCrudOpen(false); },
        onError: () => toast.error('创建失败'),
      });
    }
  };

  const onDeleteConfirm = () => {
    if (!deleteTarget) return;
    deleteKey.mutate(deleteTarget, {
      onSuccess: () => { toast.success('删除成功'); setDeleteTarget(null); },
      onError: () => toast.error('删除失败'),
    });
  };

  const onImportSubmit = (values: ImportFormValues) => {
    let parsed: unknown;
    try { parsed = JSON.parse(values.importText); } catch { toast.error('导入失败: 请检查 JSON 格式'); return; }
    if (!Array.isArray(parsed)) { toast.error('请输入有效的 JSON 数组'); return; }
    const payload = {
      keys: parsed.map((item: any) => ({
        key: String(item.key),
        value: String(item.value),
        description: item.description ? String(item.description) : undefined,
        value_type: (item.value_type === 'json' ? 'json' : 'string') as 'string' | 'json',
      })),
      strategy: values.importStrategy,
    };
    importKeys.mutate(payload, {
      onSuccess: (res) => { toast.success(`导入成功: 已导入 ${res.imported}，跳过 ${res.skipped}，覆盖 ${res.overwritten}`); setImportOpen(false); resetImport(); },
      onError: () => toast.error('导入失败'),
    });
  };

  const onExport = () => {
    exportKeys.mutate(undefined, {
      onSuccess: (data) => {
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a'); a.href = url; a.download = `space-${spaceId}-export.json`; a.click();
        URL.revokeObjectURL(url); toast.success('导出成功');
      },
      onError: () => toast.error('导出失败'),
    });
  };

  const columns: Column<KvEntry>[] = [
    { key: 'key', header: 'Key', sortable: true, width: 200, render: (row) => <span className="font-medium">{row.key}</span> },
    { key: 'value', header: 'Value', sortable: true, render: (row) => <div className="truncate" style={{ maxWidth: 280 }}>{row.value}</div> },
    { key: 'description', header: '描述', sortable: true, width: 200, render: (row) => <span className="text-muted-foreground">{row.description || '-'}</span> },
    { key: 'value_type', header: '类型', sortable: true, width: 90, render: (row) => <Badge variant={row.value_type === 'json' ? 'default' : 'outline'}>{row.value_type}</Badge> },
    { key: 'updated_at', header: '更新时间', sortable: true, width: 160, render: (row) => <span className="text-muted-foreground text-sm">{dayjs(row.updated_at).format('YYYY-MM-DD HH:mm')}</span> },
    {
      key: 'actions', header: '操作', width: 100,
      render: (row) => (
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="sm" onClick={() => openEdit(row)}><Pencil className="h-4 w-4" /></Button>
          <AlertDialog open={deleteTarget === row.key} onOpenChange={(open) => { if (!open) setDeleteTarget(null); }}>
            <AlertDialogTrigger asChild>
              <Button variant="ghost" size="sm" className="text-[var(--destructive)]" onClick={() => setDeleteTarget(row.key)}><Trash2 className="h-4 w-4" /></Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader><AlertDialogTitle>删除此 KV？</AlertDialogTitle><AlertDialogDescription>KV「{row.key}」将被永久删除。</AlertDialogDescription></AlertDialogHeader>
              <AlertDialogFooter><AlertDialogCancel>取消</AlertDialogCancel><AlertDialogAction onClick={onDeleteConfirm}>确认</AlertDialogAction></AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="sm" onClick={() => navigate('/kvstore')}><ArrowLeft className="h-4 w-4" /></Button>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{spaceLoading ? <Skeleton className="h-7 w-40" /> : (space?.name || 'Space 详情')}</h1>
          {space && <p className="text-sm text-muted-foreground mt-0.5">限流 {space.rate_limit}/分 · {space.visibility === 'public' ? '公开' : '私有'} · {keys.length}/50 KV</p>}
        </div>
        <div className="ml-auto flex items-center gap-2">
          <Button size="sm" onClick={openCreate}><Plus className="h-4 w-4 mr-1.5" />新建 KV</Button>
          <Button size="sm" variant="outline" onClick={() => { resetImport(); setImportOpen(true); }}><Upload className="h-4 w-4 mr-1.5" />导入</Button>
          <Button size="sm" variant="outline" onClick={onExport} disabled={exportKeys.isPending}><Download className="h-4 w-4 mr-1.5" />导出</Button>
        </div>
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input placeholder="搜索 Key..." value={search} onChange={(e) => setSearch(e.target.value)} className="pl-9" />
      </div>

      <GlassCard className="p-0">
        <DataTable
          columns={columns}
          data={keys}
          loading={keysLoading}
          rowKey={(row) => row.id}
          emptyTitle={debouncedSearch ? '没有匹配的 KV' : '该 Space 下还没有 KV'}
        />
      </GlassCard>

      {/* 新建/编辑 KV Sheet */}
      <Sheet open={crudOpen} onOpenChange={(open) => { setCrudOpen(open); if (!open) setEditingEntry(null); }}>
        <SheetContent className="flex flex-col w-full sm:max-w-2xl">
          <SheetHeader><SheetTitle>{editingEntry ? '编辑 KV' : '新建 KV'}</SheetTitle></SheetHeader>
          <form onSubmit={handleSubmit(onCrudSubmit)} className="flex-1 overflow-y-auto px-4 pb-4 space-y-4">
            <div>
              <Label className="block mb-1.5">Key</Label>
              <Input {...register('key')} disabled={!!editingEntry} placeholder="唯一标识" />
              {errors.key && <p className="text-sm text-[var(--destructive)] mt-1">{errors.key.message}</p>}
            </div>
            <div>
              <Label className="block mb-1.5">描述</Label>
              <Input {...register('description')} placeholder="可选，便于理解此 KV 的用途" />
            </div>
            <div>
              <Label className="block mb-1.5">类型</Label>
              <div className="flex items-center gap-4">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="radio" {...register('value_type')} value="string" className="h-4 w-4" /><span className="text-sm">string</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="radio" {...register('value_type')} value="json" className="h-4 w-4" /><span className="text-sm">json</span>
                </label>
              </div>
            </div>
            <div>
              <Label className="block mb-1.5">Value</Label>
              <ValueEditor value={formValue} onChange={handleValueChange} isJson={valueType === 'json'} error={errors.value?.message} />
            </div>
            <SheetFooter className="pt-4">
              <Button type="button" variant="outline" onClick={() => setCrudOpen(false)}>取消</Button>
              <Button type="submit" disabled={createKey.isPending || updateKey.isPending}>
                {(createKey.isPending || updateKey.isPending) ? '保存中...' : editingEntry ? '更新' : '创建'}
              </Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>

      {/* 导入 Sheet */}
      <Sheet open={importOpen} onOpenChange={setImportOpen}>
        <SheetContent className="flex flex-col w-full sm:max-w-2xl">
          <SheetHeader><SheetTitle>批量导入 KV</SheetTitle></SheetHeader>
          <form onSubmit={handleSubmitImport(onImportSubmit)} className="flex-1 overflow-y-auto px-4 pb-4 space-y-4">
            <div>
              <Label className="block mb-1.5">JSON 数组</Label>
              <Textarea {...registerImport('importText')} rows={12} placeholder={'[\n  { "key": "name", "value": "value", "description": "描述", "value_type": "string" }\n]'} className="font-mono text-sm" />
              {importErrors.importText && <p className="text-sm text-[var(--destructive)] mt-1">{importErrors.importText.message}</p>}
            </div>
            <div>
              <Label className="block mb-1.5">冲突策略</Label>
              <div className="flex items-center gap-4">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="radio" {...registerImport('importStrategy')} value="skip" className="h-4 w-4" /><span className="text-sm">跳过已存在</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="radio" {...registerImport('importStrategy')} value="overwrite" className="h-4 w-4" /><span className="text-sm">覆盖已存在</span>
                </label>
              </div>
            </div>
            <SheetFooter className="pt-4">
              <Button type="button" variant="outline" onClick={() => setImportOpen(false)}>取消</Button>
              <Button type="submit" disabled={importKeys.isPending}>{importKeys.isPending ? '导入中...' : '导入'}</Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>
    </div>
  );
};

export default SpaceDetail;
