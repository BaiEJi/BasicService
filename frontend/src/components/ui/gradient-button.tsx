import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

/**
 * 主操作按钮。
 *
 * 扁平实心风格，保留 primary / success / destructive 三种语义色。
 * 去掉渐变与大阴影，保留轻量 hover/active 反馈。
 */
const buttonVariants = cva(
  [
    "inline-flex items-center justify-center gap-2 whitespace-nowrap",
    "rounded-[var(--radius)] text-sm font-medium",
    "transition-colors duration-150",
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--background)]",
    "disabled:pointer-events-none disabled:opacity-50",
    "cursor-pointer select-none",
  ].join(" "),
  {
    variants: {
      variant: {
        default: [
          "bg-[var(--primary)] text-[var(--primary-foreground)]",
          "hover:bg-[var(--primary)]/90 active:bg-[var(--primary)]/80",
        ].join(" "),
        success: [
          "bg-[var(--success)] text-[var(--success-foreground)]",
          "hover:bg-[var(--success)]/90 active:bg-[var(--success)]/80",
        ].join(" "),
        destructive: [
          "bg-[var(--destructive)] text-[var(--destructive-foreground)]",
          "hover:bg-[var(--destructive)]/90 active:bg-[var(--destructive)]/80",
        ].join(" "),
      },
      size: {
        default: "h-9 px-4 py-2",
        sm: "h-8 px-3 text-xs",
        lg: "h-10 px-6 text-sm",
        icon: "h-9 w-9",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

export interface GradientButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

const GradientButton = React.forwardRef<HTMLButtonElement, GradientButtonProps>(
  ({ className, variant, size, ...props }, ref) => (
    <button
      ref={ref}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  )
)
GradientButton.displayName = "GradientButton"

export { GradientButton, buttonVariants as gradientButtonVariants }