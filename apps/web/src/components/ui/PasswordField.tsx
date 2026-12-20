"use client";

import clsx from "clsx";
import { Eye, EyeOff } from "lucide-react";
import { useId, useState, type InputHTMLAttributes } from "react";

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & {
  label: string;
  hint?: string;
  error?: string;
  showLabel?: string;
  hideLabel?: string;
};

/** Accessible password field with Signal Beacon–styled reveal control (remediation §3). */
export function PasswordField({
  label,
  hint,
  error,
  showLabel = "Show password",
  hideLabel = "Hide password",
  className,
  id,
  disabled,
  ...input
}: Props) {
  const autoId = useId();
  const fieldId = id ?? autoId;
  const hintId = hint ? `${fieldId}-hint` : undefined;
  const errorId = error ? `${fieldId}-error` : undefined;
  const [visible, setVisible] = useState(false);

  return (
    <div>
      <label htmlFor={fieldId} className="vl-label">
        {label}
      </label>
      <div className="relative">
        <input
          {...input}
          id={fieldId}
          type={visible ? "text" : "password"}
          disabled={disabled}
          className={clsx("vl-input pr-11", className)}
          aria-invalid={error ? true : undefined}
          aria-describedby={[hintId, errorId].filter(Boolean).join(" ") || undefined}
        />
        <button
          type="button"
          tabIndex={0}
          disabled={disabled}
          aria-pressed={visible}
          aria-label={visible ? hideLabel : showLabel}
          title={visible ? hideLabel : showLabel}
          onClick={() => setVisible((v) => !v)}
          className={clsx(
            "absolute right-1.5 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-lg",
            "text-cyan transition duration-200 hover:bg-cyan/10 hover:text-emerald",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan/60",
            "disabled:cursor-not-allowed disabled:opacity-40",
          )}
        >
          {visible ? <EyeOff size={16} aria-hidden="true" /> : <Eye size={16} aria-hidden="true" />}
        </button>
      </div>
      {hint && (
        <p id={hintId} className="mt-1.5 text-xs text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} role="alert" className="mt-1.5 text-xs text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
