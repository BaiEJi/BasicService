import { GlassCard } from "@/components/ui/glass-card"
import { cn } from "@/lib/utils"
import type { LucideIcon } from "lucide-react"

export interface KPICardProps {
  label: string
  value: string | number
  icon: LucideIcon
  iconColor?: string
  className?: string
}

function KPICard({ label, value, icon: Icon, iconColor, className }: KPICardProps) {
  return (
    <GlassCard className={cn("p-5", className)}>
      <div className="flex items-start justify-between">
        <div className="space-y-1">
          <p className="text-sm text-muted-foreground">{label}</p>
          <p className="text-2xl font-semibold tracking-tight">{value}</p>
        </div>
        <div
          className={cn(
            "flex h-9 w-9 items-center justify-center rounded-md border border-[var(--border)] bg-[var(--muted)]"
          )}
        >
          <Icon className={cn("h-[18px] w-[18px]", iconColor || "text-[var(--primary)]")} />
        </div>
      </div>
    </GlassCard>
  )
}

export { KPICard }
