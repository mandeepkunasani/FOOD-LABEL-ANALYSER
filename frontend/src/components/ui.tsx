import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { ImageOff, Loader2, X } from "lucide-react";
import { scanApi } from "../lib/api";
import { scoreColor } from "../lib/format";

export function Logo({ compact }: { compact?: boolean }) {
  return (
    <span className="flex items-center gap-2">
      <img src="/favicon.svg" alt="" className="h-9 w-9 rounded-xl" />
      {!compact && (
        <span className="h-display text-xl font-extrabold">
          Food<span className="text-basil-600">DE</span>
        </span>
      )}
    </span>
  );
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={clsx("animate-spin", className ?? "h-5 w-5")} />;
}

/** Circular score gauge. */
export function ScoreRing({ score, size = 140, label }: { score: number; size?: number; label?: string }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    const id = requestAnimationFrame(() => setShown(score));
    return () => cancelAnimationFrame(id);
  }, [score]);
  const stroke = size * 0.09;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const color = scoreColor(score);
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} role="img" aria-label={`Health score ${score} out of 100`}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--soft)" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c - (shown / 100) * c}
          style={{ transition: "stroke-dashoffset 1s cubic-bezier(.2,.8,.2,1)" }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="h-display font-extrabold leading-none" style={{ fontSize: size * 0.32, color }} data-testid="score">
          {score}
        </span>
        {label && <span className="mt-1 text-xs font-semibold uppercase tracking-wider text-muted">{label}</span>}
      </div>
    </div>
  );
}

export function ScoreBadge({ score }: { score: number }) {
  return (
    <span className="h-display inline-flex h-11 w-11 items-center justify-center rounded-2xl text-lg font-extrabold text-white" style={{ background: scoreColor(score) }}>
      {score}
    </span>
  );
}

/** Label photo fetched with the auth header (images are private). */
export function ScanImage({ id, className }: { id: string; className?: string }) {
  const { data, isError } = useQuery({
    queryKey: ["scan-image", id],
    queryFn: async () => URL.createObjectURL(await scanApi.image(id)),
    staleTime: Infinity,
  });
  if (isError) return <div className={clsx("flex items-center justify-center bg-soft text-muted", className)}><ImageOff className="h-5 w-5" /></div>;
  if (!data) return <div className={clsx("skeleton", className)} />;
  return <img src={data} alt="Food label" className={clsx("object-cover", className)} />;
}

export function EmptyState({ icon, title, body, action }: { icon: ReactNode; title: string; body?: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center animate-rise">
      <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-3xl bg-basil-50 text-basil-600 dark:bg-basil-900/40">{icon}</div>
      <h3 className="h-display text-xl font-bold">{title}</h3>
      {body && <p className="mt-1 max-w-sm text-sm text-muted">{body}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
      {message}
      {onRetry && (
        <button className="ml-2 font-semibold underline" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Modal({ open, onClose, title, children, footer }: { open: boolean; onClose: () => void; title: string; children: ReactNode; footer?: ReactNode }) {
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [open, onClose]);
  if (!open) return null;
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-0 backdrop-blur-sm animate-fade sm:items-center sm:p-4" onMouseDown={onClose}>
      <div role="dialog" aria-modal="true" aria-label={title} className="w-full max-w-md rounded-t-3xl bg-card p-6 shadow-2xl animate-rise sm:rounded-3xl" onMouseDown={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="h-display text-xl font-bold">{title}</h2>
          <button className="btn-ghost p-2" onClick={onClose} aria-label="Close">
            <X className="h-5 w-5" />
          </button>
        </div>
        {children}
        {footer && <div className="mt-6 flex justify-end gap-2">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}

export function Section({ title, icon, children, className, aside }: { title: string; icon?: ReactNode; children: ReactNode; className?: string; aside?: ReactNode }) {
  return (
    <section className={clsx("card animate-rise", className)}>
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-base font-bold">
          {icon}
          {title}
        </h2>
        {aside}
      </div>
      {children}
    </section>
  );
}
