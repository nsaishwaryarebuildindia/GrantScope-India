import { CalendarClock, CalendarRange, CheckCircle2, Clock, XCircle } from "lucide-react";
import { getDeadlineMeta } from "@/lib/format";

interface StatusBadgeProps {
  deadline?: string | null;
  openingDate?: string | null;
  labelOverride?: string;
  toneOverride?: "open" | "upcoming" | "soon" | "expired" | "unspecified";
}

const TONE_CONFIG: Record<
  string,
  { classes: string; dot: string; Icon: typeof CheckCircle2 }
> = {
  open: {
    classes: "bg-emerald-50 text-emerald-900 border-emerald-300",
    dot: "bg-emerald-600",
    Icon: CheckCircle2,
  },
  upcoming: {
    classes: "bg-sky-50 text-sky-900 border-sky-300",
    dot: "bg-sky-600",
    Icon: CalendarClock,
  },
  soon: {
    classes: "bg-amber-50 text-amber-900 border-amber-300",
    dot: "bg-amber-500",
    Icon: Clock,
  },
  expired: {
    classes: "bg-slate-100 text-slate-600 border-slate-300",
    dot: "bg-slate-400",
    Icon: XCircle,
  },
  unspecified: {
    classes: "bg-teal-50 text-teal-900 border-teal-200",
    dot: "bg-teal-600",
    Icon: CalendarRange,
  },
};

export function StatusBadge({
  deadline,
  openingDate,
  labelOverride,
  toneOverride,
}: StatusBadgeProps) {
  const meta = getDeadlineMeta(deadline, openingDate);
  const tone = toneOverride ?? meta.tone;
  const label = labelOverride ?? meta.label;
  const config = TONE_CONFIG[tone] ?? TONE_CONFIG.unspecified;
  const Icon = config.Icon;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${config.classes}`}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      {label}
    </span>
  );
}
