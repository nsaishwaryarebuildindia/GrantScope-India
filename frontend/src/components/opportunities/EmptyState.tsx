import Link from "next/link";
import { AlertCircle, Inbox } from "lucide-react";

interface EmptyStateProps {
  title: string;
  description: string;
  variant?: "empty" | "error";
  actionLabel?: string;
  actionHref?: string;
}

export function EmptyState({
  title,
  description,
  variant = "empty",
  actionLabel,
  actionHref,
}: EmptyStateProps) {
  const Icon = variant === "error" ? AlertCircle : Inbox;

  return (
    <div
      className={`rounded-xl border px-6 py-12 text-center ${
        variant === "error"
          ? "border-amber-200 bg-amber-50/50"
          : "border-slate-200 bg-slate-50/70"
      }`}
    >
      <div
        className={`mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full ${
          variant === "error"
            ? "bg-amber-100 text-amber-700"
            : "bg-white text-navy-800 border border-slate-200"
        }`}
      >
        <Icon className="h-5 w-5" aria-hidden="true" />
      </div>
      <h3 className="text-base font-semibold text-navy-900">{title}</h3>
      <p className="mx-auto mt-2 max-w-lg text-sm leading-relaxed text-slate-600">
        {description}
      </p>
      {actionLabel && actionHref && (
        <div className="mt-5">
          <Link
            href={actionHref}
            className="inline-flex items-center justify-center rounded-lg bg-navy-900 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-navy-800"
          >
            {actionLabel}
          </Link>
        </div>
      )}
    </div>
  );
}
