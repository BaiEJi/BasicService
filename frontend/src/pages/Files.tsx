import React, { useRef, useState } from 'react';
import { Upload, Download, Pencil, Trash2, HardDrive, Search, FileText, Image, FileCode, FileArchive, File as FileIcon } from 'lucide-react';
import { toast } from 'sonner';
import dayjs from 'dayjs';
import { GlassCard } from '@/components/ui/glass-card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetFooter } from '@/components/ui/sheet';
import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Button } from '@/components/ui/button';
import { GradientButton } from '@/components/ui/gradient-button';
import { useDebouncedValue } from '@/hooks/use-debounced-value';
import {
  useFiles,
  useFileQuota,
  useUploadFile,
  useUpdateFile,
  useDeleteFile,
} from '@/hooks/queries';
import { fileApi } from '@/services/api';
import type { FileEntry } from '@/types';

/** 将字节数格式化为人类可读字符串。 */
function formatSize(size: number): string {
  if (size < 1024) return `${size} B`;
  const units = ['KB', 'MB', 'GB', 'TB'];
  let val = size;
  for (const unit of units) {
    val /= 1024;
    if (val < 1024) return `${val.toFixed(1)} ${unit}`;
  }
  return `${val.toFixed(1)} TB`;
}

/** 根据 content_type 返回文件图标。 */
function FileIconByType({ contentType }: { contentType: string | null }) {
  const ct = contentType || '';
  if (ct.startsWith('image/')) return <Image className="h-4 w-4 text-blue-500" />;
  if (ct.includes('json') || ct.includes('xml') || ct.includes('javascript') || ct.includes('text/'))
    return <FileCode className="h-4 w-4 text-green-500" />;
  if (ct.includes('zip') || ct.includes('compressed') || ct.includes('tar') || ct.includes('gz'))
    return <FileArchive className="h-4 w-4 text-orange-500" />;
  if (ct.startsWith('text/')) return <FileText className="h-4 w-4 text-gray-500" />;
  return <FileIcon className="h-4 w-4 text-muted-foreground" />;
}

const Files: React.FC = () => {
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebouncedValue(search, 300);

  const { data: fileData, isLoading } = useFiles(
    debouncedSearch ? { search: debouncedSearch } : undefined
  );
  const { data: quota } = useFileQuota();
  const uploadFile = useUploadFile();
  const updateFile = useUpdateFile();
  const deleteFile = useDeleteFile();

  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isEditOpen, setIsEditOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [editingFile, setEditingFile] = useState<FileEntry | null>(null);
  const [deletingFileId, setDeletingFileId] = useState<number | null>(null);
  const [editFilename, setEditFilename] = useState('');
  const [editDescription, setEditDescription] = useState('');

  const files = fileData?.items ?? [];
  const quotaUsed = quota?.used ?? 0;
  const quotaLimit = quota?.limit ?? 1;
  const quotaPercent = Math.min(100, (quotaUsed / quotaLimit) * 100);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0];
    if (!selected) return;
    uploadFile.mutate(
      { file: selected },
      {
        onSuccess: () => {
          toast.success('上传成功');
          if (fileInputRef.current) fileInputRef.current.value = '';
        },
        onError: (err: unknown) => {
          const msg =
            (err as { response?: { data?: { message?: string } } })?.response?.data?.message ||
            '上传失败';
          toast.error(msg);
          if (fileInputRef.current) fileInputRef.current.value = '';
        },
      }
    );
  };

  const handleDownload = async (file: FileEntry) => {
    try {
      const blob = await fileApi.download(file.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = file.filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch {
      toast.error('下载失败');
    }
  };

  const handleEdit = (file: FileEntry) => {
    setEditingFile(file);
    setEditFilename(file.filename);
    setEditDescription(file.description || '');
    setIsEditOpen(true);
  };

  const handleEditSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingFile) return;
    updateFile.mutate(
      {
        id: editingFile.id,
        data: { filename: editFilename, description: editDescription },
      },
      {
        onSuccess: () => {
          toast.success('更新成功');
          setIsEditOpen(false);
          setEditingFile(null);
        },
        onError: () => toast.error('更新失败'),
      }
    );
  };

  const handleDelete = () => {
    if (!deletingFileId) return;
    deleteFile.mutate(deletingFileId, {
      onSuccess: () => {
        toast.success('删除成功');
        setIsDeleteOpen(false);
        setDeletingFileId(null);
      },
      onError: () => toast.error('删除失败'),
    });
  };

  const columns: Column<FileEntry>[] = [
    {
      key: 'filename',
      header: '文件名',
      sortable: true,
      render: (row) => (
        <div className="flex items-center gap-2">
          <FileIconByType contentType={row.content_type} />
          <span className="font-medium">{row.filename}</span>
        </div>
      ),
    },
    {
      key: 'size',
      header: '大小',
      sortable: true,
      render: (row) => <span className="text-muted-foreground">{formatSize(row.size)}</span>,
    },
    {
      key: 'content_type',
      header: '类型',
      render: (row) => (
        <span className="text-muted-foreground text-xs">{row.content_type || '未知'}</span>
      ),
    },
    {
      key: 'description',
      header: '描述',
      width: 200,
      render: (row) => (
        <span className="text-muted-foreground">{row.description || '-'}</span>
      ),
    },
    {
      key: 'created_at',
      header: '上传时间',
      sortable: true,
      render: (row) => dayjs(row.created_at).format('YYYY-MM-DD HH:mm'),
    },
    {
      key: 'actions',
      header: '操作',
      render: (row) => (
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="sm" onClick={() => handleDownload(row)}>
            <Download className="h-4 w-4" />
          </Button>
          <Button variant="ghost" size="sm" onClick={() => handleEdit(row)}>
            <Pencil className="h-4 w-4" />
          </Button>
          <AlertDialog
            open={isDeleteOpen && deletingFileId === row.id}
            onOpenChange={(open) => {
              if (!open) {
                setIsDeleteOpen(false);
                setDeletingFileId(null);
              }
            }}
          >
            <AlertDialogTrigger asChild>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setDeletingFileId(row.id);
                  setIsDeleteOpen(true);
                }}
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>删除文件</AlertDialogTitle>
                <AlertDialogDescription>
                  确定删除「{row.filename}」？此操作不可恢复。
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>取消</AlertDialogCancel>
                <AlertDialogAction onClick={handleDelete}>确认删除</AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      {/* 标题 + 上传 */}
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">文件存储</h1>
          <p className="text-sm text-muted-foreground mt-1">管理你的个人文件。</p>
        </div>
        <div>
          <input
            ref={fileInputRef}
            type="file"
            className="hidden"
            onChange={handleFileSelect}
          />
          <Button onClick={() => fileInputRef.current?.click()} disabled={uploadFile.isPending}>
            <Upload className="h-4 w-4 mr-2" />
            {uploadFile.isPending ? '上传中...' : '上传文件'}
          </Button>
        </div>
      </div>

      {/* 配额进度条 */}
      <GlassCard className="p-4">
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-2">
            <HardDrive className="h-4 w-4 text-muted-foreground" />
            <span className="text-sm font-medium">存储用量</span>
          </div>
          <span className="text-sm text-muted-foreground">
            {formatSize(quotaUsed)} / {formatSize(quotaLimit)}
            {quota && (
              <span className="ml-2 text-xs">（{quota.file_count} 个文件）</span>
            )}
          </span>
        </div>
        <div className="h-2 w-full rounded-full bg-[var(--muted)] overflow-hidden">
          <div
            className={`h-full rounded-full transition-all ${
              quotaPercent > 90
                ? 'bg-red-500'
                : quotaPercent > 70
                  ? 'bg-yellow-500'
                  : 'bg-[var(--primary)]'
            }`}
            style={{ width: `${quotaPercent}%` }}
          />
        </div>
      </GlassCard>

      {/* 搜索 */}
      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="搜索文件名..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      {/* 文件列表 */}
      <GlassCard className="p-0">
        <DataTable
          columns={columns}
          data={files}
          loading={isLoading}
          rowKey={(row) => row.id}
          emptyIcon={HardDrive}
          emptyTitle="还没有文件"
          emptyDescription="上传你的第一个文件吧"
          emptyAction={
            <GradientButton onClick={() => fileInputRef.current?.click()}>
              <Upload className="h-4 w-4 mr-2" /> 上传文件
            </GradientButton>
          }
        />
      </GlassCard>

      {/* 编辑 Sheet */}
      <Sheet
        open={isEditOpen}
        onOpenChange={(open) => {
          setIsEditOpen(open);
          if (!open) setEditingFile(null);
        }}
      >
        <SheetContent className="flex flex-col w-full sm:max-w-md">
          <SheetHeader>
            <SheetTitle>编辑文件</SheetTitle>
          </SheetHeader>
          <form onSubmit={handleEditSubmit} className="flex-1 overflow-y-auto px-4 pb-4 space-y-4">
            <div>
              <Label className="block mb-1.5">文件名</Label>
              <Input
                value={editFilename}
                onChange={(e) => setEditFilename(e.target.value)}
                required
              />
            </div>
            <div>
              <Label className="block mb-1.5">描述</Label>
              <Textarea
                value={editDescription}
                onChange={(e) => setEditDescription(e.target.value)}
                rows={3}
              />
            </div>
            <SheetFooter className="pt-4">
              <Button type="button" variant="outline" onClick={() => setIsEditOpen(false)}>
                取消
              </Button>
              <Button type="submit" disabled={updateFile.isPending}>
                {updateFile.isPending ? '保存中...' : '保存'}
              </Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>
    </div>
  );
};

export default Files;
