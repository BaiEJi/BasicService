import React, { useState } from 'react';
import { GlassCard } from '@/components/ui/glass-card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetFooter } from '@/components/ui/sheet';
import { AlertDialog, AlertDialogContent, AlertDialogHeader, AlertDialogTitle, AlertDialogDescription, AlertDialogAction, AlertDialogCancel, AlertDialogTrigger } from '@/components/ui/alert-dialog';
import { Badge } from '@/components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Button } from '@/components/ui/button';
import { toast } from 'sonner';
import { Plus, Pencil, Trash2, Users as UsersIcon, RefreshCw, Copy } from 'lucide-react';
import { useAuthStore } from '@/stores/auth';
import { useUsers, useCreateUser, useUpdateUser, useDeleteUser, useRegenerateToken } from '@/hooks/queries';
import type { User } from '@/types';
import { copyToClipboard } from '@/lib/clipboard';
import dayjs from 'dayjs';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm, Controller } from 'react-hook-form';
import { z } from 'zod';

const userSchema = z.object({
  username: z.string().min(1, '请输入用户名'),
  password: z.string().min(1, '请输入密码'),
  role: z.enum(['admin', 'user']),
  email: z.string().optional(),
  phone: z.string().optional(),
});
type UserFormValues = z.infer<typeof userSchema>;

const editUserSchema = z.object({
  role: z.enum(['admin', 'user']),
  status: z.enum(['active', 'disabled']),
  email: z.string().optional(),
  phone: z.string().optional(),
});
type EditUserFormValues = z.infer<typeof editUserSchema>;

const Users: React.FC = () => {
  const currentUser = useAuthStore((state) => state.user);
  const { data: users = [], isLoading } = useUsers();
  const createUser = useCreateUser();
  const updateUser = useUpdateUser();
  const deleteUser = useDeleteUser();
  const regenerateToken = useRegenerateToken();

  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [isEditOpen, setIsEditOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [deletingUserId, setDeletingUserId] = useState<number | null>(null);
  const [editingUser, setEditingUser] = useState<User | null>(null);

  const { control: createControl, handleSubmit: handleCreateSubmit, reset: resetCreateForm } = useForm<UserFormValues>({
    resolver: zodResolver(userSchema),
    defaultValues: { username: '', password: '', role: 'user', email: '', phone: '' },
  });

  const { control: editControl, handleSubmit: handleEditSubmit, reset: resetEditForm } = useForm<EditUserFormValues>({
    resolver: zodResolver(editUserSchema),
  });

  const openEdit = (user: User) => {
    setEditingUser(user);
    resetEditForm({ role: user.role, status: user.status, email: user.email || '', phone: user.phone || '' });
    setIsEditOpen(true);
  };

  const handleCreateUser = (values: UserFormValues) => {
    createUser.mutate(values, {
      onSuccess: () => { toast.success('创建成功'); setIsCreateOpen(false); resetCreateForm(); },
      onError: () => toast.error('创建失败'),
    });
  };

  const handleUpdateUser = (values: EditUserFormValues) => {
    if (!editingUser) return;
    updateUser.mutate(
      { id: editingUser.id, data: values },
      {
        onSuccess: () => { toast.success('更新成功'); setIsEditOpen(false); setEditingUser(null); },
        onError: () => toast.error('更新失败'),
      }
    );
  };

  const handleToggleStatus = (user: User) => {
    const newStatus = user.status === 'active' ? 'disabled' : 'active';
    updateUser.mutate(
      { id: user.id, data: { status: newStatus } },
      {
        onSuccess: () => toast.success(`用户已${newStatus === 'active' ? '启用' : '禁用'}`),
        onError: () => toast.error('操作失败'),
      }
    );
  };

  const handleDeleteUser = (id: number) => {
    deleteUser.mutate(id, {
      onSuccess: () => { toast.success('删除成功'); setIsDeleteOpen(false); setDeletingUserId(null); },
      onError: () => toast.error('删除失败'),
    });
  };

  const handleRegenerateToken = (user: User) => {
    regenerateToken.mutate(user.id, {
      onSuccess: () => toast.success('Token 已重新生成'),
      onError: () => toast.error('生成失败'),
    });
  };

  const handleCopyToken = async (token: string) => {
    const ok = await copyToClipboard(token);
    if (ok) toast.success('已复制到剪贴板');
    else toast.error('复制失败');
  };

  const columns: Column<User>[] = [
    { key: 'username', header: '用户名', sortable: true, render: (row) => row.username },
    {
      key: 'role', header: '角色', sortable: true,
      render: (row) => (
        <Badge variant={row.role === 'admin' ? 'default' : 'outline'}>
          {row.role === 'admin' ? '管理员' : '普通用户'}
        </Badge>
      ),
    },
    {
      key: 'status', header: '状态', sortable: true,
      render: (row) => (
        <Badge variant={row.status === 'active' ? 'default' : 'destructive'}>
          {row.status === 'active' ? '启用' : '禁用'}
        </Badge>
      ),
    },
    { key: 'email', header: '邮箱', sortable: true, render: (row) => row.email || '-' },
    { key: 'created_at', header: '创建时间', sortable: true, render: (row) => dayjs(row.created_at).format('YYYY-MM-DD HH:mm') },
    {
      key: 'actions', header: '操作',
      render: (row) => (
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="sm" onClick={() => openEdit(row)}>
            <Pencil className="h-4 w-4" />
          </Button>
          {/* 管理员不可被禁用 */}
          {row.role === 'admin' ? (
            <Button variant="ghost" size="sm" disabled title="管理员不可禁用">
              {row.status === 'active' ? '禁用' : '启用'}
            </Button>
          ) : (
            <Button variant="ghost" size="sm" onClick={() => handleToggleStatus(row)}>
              {row.status === 'active' ? '禁用' : '启用'}
            </Button>
          )}
          <AlertDialog open={isDeleteOpen && deletingUserId === row.id} onOpenChange={(open) => {
            if (!open) { setIsDeleteOpen(false); setDeletingUserId(null); }
          }}>
            <AlertDialogTrigger asChild>
              <Button variant="ghost" size="sm" disabled={currentUser?.id === row.id}>
                <Trash2 className="h-4 w-4" />
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>确定要删除此用户吗？</AlertDialogTitle>
                <AlertDialogDescription>此操作无法撤销。</AlertDialogDescription>
              </AlertDialogHeader>
              <div className="flex justify-end gap-2 mt-4">
                <AlertDialogCancel>取消</AlertDialogCancel>
                <AlertDialogAction onClick={() => handleDeleteUser(row.id)}>删除</AlertDialogAction>
              </div>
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
          <h1 className="text-2xl font-semibold tracking-tight">用户管理</h1>
          <p className="text-sm text-muted-foreground mt-1">管理系统用户、角色与状态。</p>
        </div>
        <Button onClick={() => { resetCreateForm(); setIsCreateOpen(true); }}>
          <Plus className="h-4 w-4 mr-2" />
          新建用户
        </Button>
      </div>

      <GlassCard className="p-0">
        <DataTable
          columns={columns}
          data={users}
          loading={isLoading}
          rowKey={(row) => row.id}
          emptyIcon={UsersIcon}
          emptyTitle="还没有用户"
        />
      </GlassCard>

      {/* 新建用户 Sheet */}
      <Sheet open={isCreateOpen} onOpenChange={setIsCreateOpen}>
        <SheetContent className="flex flex-col w-full sm:max-w-xl">
          <SheetHeader>
            <SheetTitle>新建用户</SheetTitle>
          </SheetHeader>
          <form onSubmit={handleCreateSubmit(handleCreateUser)} className="flex-1 overflow-y-auto px-4 pb-4 space-y-4">
            <div>
              <Label className="block mb-1.5">用户名</Label>
              <Controller name="username" control={createControl} render={({ field }) => <Input {...field} />} />
            </div>
            <div>
              <Label className="block mb-1.5">密码</Label>
              <Controller name="password" control={createControl} render={({ field }) => <Input type="password" {...field} />} />
            </div>
            <div>
              <Label className="block mb-1.5">角色</Label>
              <Controller name="role" control={createControl} render={({ field }) => (
                <Select onValueChange={field.onChange} defaultValue={field.value}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="user">普通用户</SelectItem>
                    <SelectItem value="admin">管理员</SelectItem>
                  </SelectContent>
                </Select>
              )} />
            </div>
            <div>
              <Label className="block mb-1.5">邮箱</Label>
              <Controller name="email" control={createControl} render={({ field }) => <Input {...field} />} />
            </div>
            <div>
              <Label className="block mb-1.5">手机号</Label>
              <Controller name="phone" control={createControl} render={({ field }) => <Input {...field} />} />
            </div>
            <SheetFooter className="pt-4">
              <Button type="button" variant="outline" onClick={() => setIsCreateOpen(false)}>取消</Button>
              <Button type="submit" disabled={createUser.isPending}>{createUser.isPending ? '创建中...' : '创建'}</Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>

      {/* 编辑用户 Sheet */}
      <Sheet open={isEditOpen} onOpenChange={(open) => { setIsEditOpen(open); if (!open) setEditingUser(null); }}>
        <SheetContent className="flex flex-col w-full sm:max-w-xl">
          <SheetHeader>
            <SheetTitle>编辑用户 {editingUser?.username}</SheetTitle>
          </SheetHeader>
          {editingUser && (
            <div className="px-4 pt-2">
              <Label className="block mb-1.5">API Token</Label>
              <div className="flex items-center gap-2">
                <Input readOnly value={editingUser.api_token} className="font-mono text-xs" />
                <Button type="button" variant="outline" size="icon" onClick={() => handleCopyToken(editingUser.api_token)}>
                  <Copy className="h-4 w-4" />
                </Button>
                <Button type="button" variant="outline" size="icon" onClick={() => handleRegenerateToken(editingUser)} disabled={regenerateToken.isPending}>
                  <RefreshCw className={`h-4 w-4 ${regenerateToken.isPending ? 'animate-spin' : ''}`} />
                </Button>
              </div>
            </div>
          )}
          <form onSubmit={handleEditSubmit(handleUpdateUser)} className="flex-1 overflow-y-auto px-4 pb-4 space-y-4 mt-4">
            <div>
              <Label className="block mb-1.5">角色</Label>
              <Controller name="role" control={editControl} render={({ field }) => (
                <Select onValueChange={field.onChange} value={field.value}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="admin">管理员</SelectItem>
                    <SelectItem value="user">普通用户</SelectItem>
                  </SelectContent>
                </Select>
              )} />
            </div>
            <div>
              <Label className="block mb-1.5">状态</Label>
              <Controller name="status" control={editControl} render={({ field }) => (
                <Select
                  onValueChange={field.onChange}
                  value={field.value}
                  disabled={editingUser?.role === 'admin'}
                >
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="active">启用</SelectItem>
                    <SelectItem value="disabled">禁用</SelectItem>
                  </SelectContent>
                </Select>
              )} />
              {editingUser?.role === 'admin' && (
                <p className="text-xs text-muted-foreground mt-1">管理员账号不可禁用</p>
              )}
            </div>
            <div>
              <Label className="block mb-1.5">邮箱</Label>
              <Controller name="email" control={editControl} render={({ field }) => <Input {...field} />} />
            </div>
            <div>
              <Label className="block mb-1.5">手机号</Label>
              <Controller name="phone" control={editControl} render={({ field }) => <Input {...field} />} />
            </div>
            <SheetFooter className="pt-4">
              <Button type="button" variant="outline" onClick={() => setIsEditOpen(false)}>取消</Button>
              <Button type="submit" disabled={updateUser.isPending}>{updateUser.isPending ? '保存中...' : '保存'}</Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>
    </div>
  );
};

export default Users;
