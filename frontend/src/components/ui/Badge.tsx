import type { HTMLAttributes } from "react";
import { cn } from "@/lib/cn";

type Tone = "neutral" | "brand" | "ok" | "warn" | "error";

const toneClasses: Record<Tone, string> = {
  neutral: "bg-surface-muted text-ink-muted border-line",
  brand: "bg-brand-violet/10 text-brand-violet border-brand-violet/25",
  ok: "bg-status-ok/10 text-status-ok border-status-ok/25",
  warn: "bg-status-warn/10 text-status-warn border-status-warn/25",
  error: "bg-status-error/10 text-status-error border-status-error/25",
};

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: Tone;
}

export function Badge({ tone = "neutral", className, ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
        toneClasses[tone],
        className,
      )}
      {...props}
    />
  );
}
