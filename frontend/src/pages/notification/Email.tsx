/**
 * 通知发送 — 邮件发送页。
 *
 * 表格展示发送日志 + 创建邮件 Dialog + 重发 + 删除（admin）。
 * 收件人输入支持回车/逗号转 tag。
 */

import { useState, KeyboardEvent } from 'react';
import { Mail, Plus, RotateCw, Trash2, X, Send } from 'lucide-react';
import { toast } from 'sonner';

import { GlassCard, GlassCardContent } from '@/components/ui/glass-card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
} from '@/components/ui/dialog';
import {
  useEmails, useSendEmail, useResendEmail, useDeleteEmail,
} from '@/hooks/queries';
import { useAuthStore } from '@/stores/auth';
import type { EmailLog, EmailSendRequest, EmailContentType } from '@/types';

const STATUS_CONFIG: Record<string, { label: string; cls: string }> = {
  sent: { label: '已发送', cls: 'bg-green-500/20 text-green-600' },
  failed: { label: '失败', cls: 'bg-red-500/20 text-red-600' },
  pending: { label: '发送中', cls: 'bg-[var(--muted)] text-[var(--muted-foreground)]' },
};

interface RecipientInputProps {
  value: string[];
  onChange: (v: string[]) => void;
  placeholder?: string;
}

/** 收件人多值输入：回车 / 逗号 / 空格 触发入列；Backspace 在空输入下删末尾。 */
function RecipientInput({ value, onChange, placeholder }: RecipientInputProps) {
  const [draft, setDraft] = useState('');

  function commit(raw: string) {
    const addr = raw.trim().replace(/,$/, '').trim();
    if (addr && !value.includes(addr)) {
      onChange([...value, addr]);
    }
    setDraft('');
  }

  function handleKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter' || e.key === ',' || e.key === ' ') {
      e.preventDefault();
      if (draft.trim()) commit(draft);
    } else if (e.key === 'Backspace' && !draft && value.length) {
      onChange(value.slice(0, -1));
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-1 rounded-md border border-[var(--border)] bg-transparent px-2 py-1.5 focus-within:border-ring">
      {value.map((addr) => (
        <span
          key={addr}
          className="inline-flex items-center gap-1 rounded bg-[var(--accent)] px-2 py-0.5 text-xs"
        >
          {addr}
          <button
            type="button"
            onClick={() => onChange(value.filter((x) => x !== addr))}
            className="text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
          >
            <X className="h-3 w-3" />
          </button>
        </span>
      ))}
      <input
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={handleKeyDown}
        onBlur={() => draft.trim() && commit(draft)}
        placeholder={value.length === 0 ? placeholder : ''}
        className="flex-1 min-w-[120px] bg-transparent text-sm outline-none placeholder:text-[var(--muted-foreground)]"
      />
    </div>
  );
}

export default function EmailPage() {
  const user = useAuthStore((s) => s.user);
  const isAdmin = user?.role === 'admin';

  const [statusFilter, setStatusFilter] = useState<string>('');
  const { data, isLoading } = useEmails({
    page: 1, page_size: 50,
    ...(statusFilter ? { status: statusFilter as 'sent' | 'failed' | 'pending' } : {}),
  });
  const sendMut = useSendEmail();
  const resendMut = useResendEmail();
  const deleteMut = useDeleteEmail();

  const [dialogOpen, setDialogOpen] = useState(false);
  const [showCopies, setShowCopies] = useState(false);
  const [to, setTo] = useState<string[]>([]);
  const [cc, setCc] = useState<string[]>([]);
  const [bcc, setBcc] = useState<string[]>([]);
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [contentType, setContentType] = useState<EmailContentType>('text/plain');

  function openCreate() {
    setTo([]); setCc([]); setBcc([]);
    setSubject(''); setBody('');
    setContentType('text/plain');
    setShowCopies(false);
    setDialogOpen(true);
  }

  async function handleSend() {
    const payload: EmailSendRequest = {
      to, subject, body, content_type: contentType,
      ...(cc.length ? { cc } : {}),
      ...(bcc.length ? { bcc } : {}),
    };
    try {
      const log = await sendMut.mutateAsync(payload);
      if (log.status === 'sent') {
        toast.success(`邮件已发送（${log.to_recipients.length} 个收件人）`);
      } else {
        toast.error(`发送失败：${log.error ?? '未知错误'}`);
      }
      setDialogOpen(false);
    } catch {
      toast.error('发送请求失败');
    }
  }

  async function handleResend(log: EmailLog) {
    try {
      const newLog = await resendMut.mutateAsync(log.id);
      if (newLog.status === 'sent') toast.success('重发成功');
      else toast.error(`重发失败：${newLog.error ?? '未知错误'}`);
    } catch {
      toast.error('重发请求失败');
    }
  }

  async function handleDelete(id: number) {
    if (!confirm('确定删除此日志？')) return;
    try {
      await deleteMut.mutateAsync(id);
      toast.success('已删除');
    } catch {
      toast.error('删除失败');
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">邮件发送</h1>
        <Button onClick={openCreate}>
          <Plus className="mr-1 h-4 w-4" /> 新建邮件
        </Button>
      </div>

      {/* 状态过滤 */}
      <div className="flex gap-2">
        {['', 'sent', 'failed', 'pending'].map((s) => (
          <button
            key={s}
            onClick={() => setStatusFilter(s)}
            className={`rounded-full px-3 py-1 text-xs ${
              statusFilter === s
                ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
                : 'border border-[var(--border)] hover:bg-[var(--accent)]/40'
            }`}
          >
            {s ? (STATUS_CONFIG[s]?.label ?? s) : '全部'}
          </button>
        ))}
      </div>

      <GlassCard>
        <GlassCardContent className="p-0">
          {isLoading ? (
            <Skeleton className="h-64" />
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-left text-xs text-[var(--muted-foreground)]">
                  <th className="p-3">收件人</th>
                  <th className="p-3">主题</th>
                  <th className="p-3">类型</th>
                  <th className="p-3">状态</th>
                  <th className="p-3">发送时间</th>
                  <th className="p-3 text-right">操作</th>
                </tr>
              </thead>
              <tbody>
                {data?.items?.map((log) => {
                  const cfg = STATUS_CONFIG[log.status] ?? {
                    label: log.status, cls: 'bg-[var(--muted)]',
                  };
                  return (
                    <tr
                      key={log.id}
                      className="border-b border-[var(--border)] hover:bg-[var(--accent)]/40"
                    >
                      <td className="max-w-[200px] truncate p-3" title={log.to_recipients.join(', ')}>
                        {log.to_recipients.join(', ')}
                      </td>
                      <td className="max-w-[220px] truncate p-3" title={log.subject}>
                        {log.subject}
                      </td>
                      <td className="p-3 text-xs text-[var(--muted-foreground)]">
                        {log.content_type === 'text/html' ? 'HTML' : '纯文本'}
                      </td>
                      <td className="p-3">
                        <span
                          className={`rounded-full px-2 py-0.5 text-xs font-medium ${cfg.cls}`}
                          title={log.status === 'failed' ? log.error ?? '' : undefined}
                        >
                          {cfg.label}
                        </span>
                      </td>
                      <td className="p-3 text-xs text-[var(--muted-foreground)]">
                        {log.sent_at
                          ? new Date(log.sent_at).toLocaleString('zh-CN', { hour12: false })
                          : '—'}
                      </td>
                      <td className="p-3">
                        <div className="flex justify-end gap-2">
                          <Button
                            variant="ghost" size="sm"
                            onClick={() => handleResend(log)}
                            title="重发"
                          >
                            <RotateCw className="h-3.5 w-3.5" />
                          </Button>
                          {isAdmin && (
                            <Button
                              variant="ghost" size="sm"
                              onClick={() => handleDelete(log.id)}
                              title="删除"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
                {data?.items?.length === 0 && (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-[var(--muted-foreground)]">
                      <Mail className="mx-auto mb-2 h-8 w-8 opacity-30" />
                      暂无邮件日志
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          )}
        </GlassCardContent>
      </GlassCard>

      {/* 发送邮件 Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>新建邮件</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-2 max-h-[60vh] overflow-y-auto">
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">
                收件人 <span className="text-red-500">*</span>
              </label>
              <RecipientInput
                value={to}
                onChange={setTo}
                placeholder="输入邮箱后回车，或用逗号分隔"
              />
            </div>

            {!showCopies ? (
              <button
                type="button"
                onClick={() => setShowCopies(true)}
                className="text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
              >
                + 添加抄送 / 密送
              </button>
            ) : (
              <>
                <div>
                  <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">抄送</label>
                  <RecipientInput value={cc} onChange={setCc} placeholder="cc@example.com" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">密送</label>
                  <RecipientInput value={bcc} onChange={setBcc} placeholder="bcc@example.com" />
                </div>
              </>
            )}

            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--muted-foreground)]">
                主题 <span className="text-red-500">*</span>
              </label>
              <Input
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="邮件主题"
              />
            </div>

            <div>
              <div className="mb-1 flex items-center justify-between">
                <label className="text-xs font-medium text-[var(--muted-foreground)]">
                  正文 <span className="text-red-500">*</span>
                </label>
                <div className="flex gap-1">
                  {(['text/plain', 'text/html'] as const).map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setContentType(t)}
                      className={`rounded px-2 py-0.5 text-xs ${
                        contentType === t
                          ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
                          : 'border border-[var(--border)] hover:bg-[var(--accent)]/40'
                      }`}
                    >
                      {t === 'text/html' ? 'HTML' : '纯文本'}
                    </button>
                  ))}
                </div>
              </div>
              <Textarea
                value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder={contentType === 'text/html' ? '<h1>Hello</h1>' : '邮件正文'}
                className="min-h-[160px] font-mono text-sm"
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)}>取消</Button>
            <Button
              onClick={handleSend}
              disabled={to.length === 0 || !subject.trim() || !body.trim() || sendMut.isPending}
            >
              <Send className="mr-1 h-4 w-4" />
              {sendMut.isPending ? '发送中…' : '发送'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
