import React, { useEffect } from 'react';
import { useForm } from 'react-hook-form';
import { toast } from 'sonner';
import { Moon, Sun } from 'lucide-react';
import { useThemeStore } from '@/stores/theme';
import { useMe, useUpdateUser } from '@/hooks/queries';
import type { UserUpdate } from '@/types';
import { GlassCard, GlassCardHeader, GlassCardTitle, GlassCardContent } from '@/components/ui/glass-card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { ThemeToggle } from '@/components/ui/theme-toggle';
import { Skeleton } from '@/components/ui/skeleton';
import { Button } from '@/components/ui/button';

const Settings: React.FC = () => {
  const { mode } = useThemeStore();
  const isDark = mode === 'dark';
  const { data: userInfo } = useMe();
  const updateUser = useUpdateUser();
  const { register, handleSubmit, formState: { errors }, reset } = useForm({
    defaultValues: {
      email: '',
      phone: '',
      avatar: '',
    },
  });

  useEffect(() => {
    if (userInfo) {
      reset({
        email: userInfo.email || '',
        phone: userInfo.phone || '',
        avatar: userInfo.avatar || '',
      });
    }
  }, [userInfo, reset]);

  const handleSave = async (values: any) => {
    if (!userInfo) return;
    const updateData: UserUpdate = {
      email: values.email || undefined,
      phone: values.phone || undefined,
      avatar: values.avatar || undefined,
    };
    updateUser.mutate(
      { id: userInfo.id, data: updateData },
      {
        onSuccess: () => toast.success('保存成功'),
        onError: () => toast.error('保存失败'),
      }
    );
  };

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">设置</h1>
        <p className="text-sm text-muted-foreground mt-1">管理个人资料与外观偏好。</p>
      </div>

      {!userInfo ? (
        <GlassCard>
          <GlassCardHeader>
            <GlassCardTitle>个人信息</GlassCardTitle>
          </GlassCardHeader>
          <GlassCardContent>
            <div className="space-y-4">
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-9 w-full" />
            </div>
          </GlassCardContent>
        </GlassCard>
      ) : (
        <GlassCard>
          <GlassCardHeader>
            <GlassCardTitle>个人信息</GlassCardTitle>
          </GlassCardHeader>
          <GlassCardContent>
            <form onSubmit={handleSubmit(handleSave)} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="email">邮箱</Label>
                <Input id="email" {...register('email')} placeholder="可选" className="w-full" />
                {errors.email && <p className="text-red-500 text-sm">{errors.email.message}</p>}
              </div>
              <div className="space-y-2">
                <Label htmlFor="phone">手机号</Label>
                <Input id="phone" {...register('phone')} placeholder="可选" className="w-full" />
                {errors.phone && <p className="text-red-500 text-sm">{errors.phone.message}</p>}
              </div>
              <div className="space-y-2">
                <Label htmlFor="avatar">头像 URL</Label>
                <Input id="avatar" {...register('avatar')} placeholder="可选" className="w-full" />
                {errors.avatar && <p className="text-red-500 text-sm">{errors.avatar.message}</p>}
              </div>
              <div className="flex justify-end pt-2">
                <Button type="submit" disabled={updateUser.isPending}>
                  {updateUser.isPending ? '保存中...' : '保存'}
                </Button>
              </div>
            </form>
          </GlassCardContent>
        </GlassCard>
      )}

      <GlassCard>
        <GlassCardHeader>
          <GlassCardTitle>外观</GlassCardTitle>
        </GlassCardHeader>
        <GlassCardContent>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <ThemeToggle />
              <span className="text-sm">深色模式</span>
            </div>
            {isDark ? (
              <Moon className="h-4 w-4 text-[var(--warning)]" />
            ) : (
              <Sun className="h-4 w-4 text-[var(--warning)]" />
            )}
          </div>
        </GlassCardContent>
      </GlassCard>
    </div>
  );
};

export default Settings;