import { forwardRef, type InputHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  hint?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ label, hint, id, className, ...props }, ref) => (
    <div className="space-y-1.5">
      {label && (
        <label htmlFor={id} className="block text-sm font-medium text-ink">
          {label}
        </label>
      )}
      <input
        ref={ref}
        id={id}
        className={cn(
          "h-10 w-full rounded-xl border border-line bg-surface px-3.5 text-sm text-ink",
          "placeholder:text-ink-subtle transition-colors",
          "focus:border-brand-violet focus:outline-none focus:ring-2 focus:ring-brand-violet/25",
          "disabled:cursor-not-allowed disabled:opacity-60",
          className,
        )}
        {...props}
      />
      {hint && <p className="text-xs text-ink-subtle">{hint}</p>}
    </div>
  ),
);
Input.displayName = "Input";
