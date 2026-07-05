/**
 * Metrics 时间范围选择器组件。
 *
 * 支持快捷预设（15m/1h/6h/24h/7d）+ 自定义起止时间 + 步长。
 */

import { Clock, Calendar } from 'lucide-react';

export interface TimeRangeValue {
  preset: string;
  start: string;
  end: string;
  step: string;
}

const PRESETS = [
  { value: '15m', label: '15 分钟' },
  { value: '1h', label: '1 小时' },
  { value: '6h', label: '6 小时' },
  { value: '24h', label: '24 小时' },
  { value: '7d', label: '7 天' },
  { value: 'custom', label: '自定义' },
];

const STEPS = ['15s', '30s', '1m', '5m', '15m', '1h'];

export const computeTimeRange = (value: TimeRangeValue): { start: string; end: string; step: string } | null => {
  const now = new Date();
  const step = value.step || '1m';
  if (value.preset === 'custom') {
    if (!value.start || !value.end) return null;
    return { start: value.start, end: value.end, step };
  }
  const start = new Date(now);
  const map: Record<string, number> = { '15m': 15, '1h': 60, '6h': 360, '24h': 1440, '7d': 10080 };
  const minutes = map[value.preset] || 60;
  start.setMinutes(start.getMinutes() - minutes);
  return { start: start.toISOString(), end: now.toISOString(), step };
};

export function TimeRangePicker({ value, onChange }: {
  value: TimeRangeValue; onChange: (v: TimeRangeValue) => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <div className="flex items-center gap-1">
        <Clock className="mr-1 h-3.5 w-3.5 text-[var(--muted-foreground)]" />
        {PRESETS.map((p) => (
          <button
            key={p.value}
            onClick={() => onChange({ ...value, preset: p.value })}
            className={`rounded-full px-3 py-1 text-xs transition-colors ${
              value.preset === p.value
                ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
                : 'border border-[var(--border)] hover:bg-[var(--accent)]/40'
            }`}
          >
            {p.label}
          </button>
        ))}
      </div>

      {value.preset === 'custom' && (
        <div className="flex items-center gap-2">
          <Calendar className="h-3.5 w-3.5 text-[var(--muted-foreground)]" />
          <input
            type="datetime-local"
            value={value.start ? toLocalInput(value.start) : ''}
            onChange={(e) => onChange({ ...value, start: fromLocalInput(e.target.value) })}
            className="rounded border border-[var(--border)] bg-[var(--card)] px-2 py-1 text-xs"
          />
          <span className="text-xs text-[var(--muted-foreground)]">→</span>
          <input
            type="datetime-local"
            value={value.end ? toLocalInput(value.end) : ''}
            onChange={(e) => onChange({ ...value, end: fromLocalInput(e.target.value) })}
            className="rounded border border-[var(--border)] bg-[var(--card)] px-2 py-1 text-xs"
          />
        </div>
      )}

      <div className="flex items-center gap-1">
        <span className="text-xs text-[var(--muted-foreground)]">步长</span>
        <select
          value={value.step}
          onChange={(e) => onChange({ ...value, step: e.target.value })}
          className="rounded border border-[var(--border)] bg-[var(--card)] px-2 py-1 text-xs"
        >
          {STEPS.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>
    </div>
  );
}

function toLocalInput(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function fromLocalInput(local: string): string {
  if (!local) return '';
  return new Date(local).toISOString();
}
