import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import {
  AlertOctagon, AlertTriangle, ArrowLeft, Calculator, Check, ChevronDown, FlaskConical, Info, Leaf, Lightbulb, Pencil, ShieldAlert,
  Star, ThumbsDown, ThumbsUp, Trash2, Wheat,
} from "lucide-react";
import { toast } from "sonner";
import { Chat } from "../components/Chat";
import { ErrorBox, Modal, ScanImage, ScoreRing, Section, Spinner } from "../components/ui";
import { errorMessage, meApi, scanApi } from "../lib/api";
import { lightStyle, NOVA, ratingStyle, scoreColor, shortDate, titleCase } from "../lib/format";
import { queryClient } from "../lib/query";
import type { Alert, Ingredient, Rating, ScanDetail } from "../lib/types";

const alertStyle = {
  danger: { cls: "border-red-200 bg-red-50 text-red-900 dark:border-red-900 dark:bg-red-950/40 dark:text-red-100", icon: AlertOctagon },
  warning: { cls: "border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-100", icon: AlertTriangle },
  info: { cls: "border-sky-200 bg-sky-50 text-sky-900 dark:border-sky-900 dark:bg-sky-950/30 dark:text-sky-100", icon: Info },
};

function Alerts({ alerts, profileSet }: { alerts: Alert[]; profileSet: boolean }) {
  if (!profileSet)
    return (
      <Link to="/profile" className="card flex items-center gap-3 border-dashed text-sm hover:border-basil-500">
        <ShieldAlert className="h-5 w-5 shrink-0 text-basil-600" />
        <span>
          <b>Add your allergies and health conditions</b> to see personal warnings for every product.
        </span>
      </Link>
    );
  if (!alerts.length)
    return (
      <div className="card flex items-center gap-3 border-basil-200 bg-basil-50 text-sm text-basil-900 dark:border-basil-900 dark:bg-basil-900/30 dark:text-basil-100" data-testid="no-alerts">
        <Check className="h-5 w-5 text-basil-600" /> Nothing here conflicts with your health profile.
      </div>
    );
  return (
    <div className="space-y-2" data-testid="alerts">
      {alerts.map((a, i) => {
        const s = alertStyle[a.severity];
        return (
          <div key={i} className={clsx("flex gap-3 rounded-2xl border p-4 animate-rise", s.cls)}>
            <s.icon className="mt-0.5 h-5 w-5 shrink-0" />
            <div>
              <p className="font-bold">{a.title}</p>
              <p className="text-sm opacity-90">{a.detail}</p>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function IngredientRow({ i, index }: { i: Ingredient; index: number }) {
  const [open, setOpen] = useState(false);
  const r = ratingStyle[i.rating];
  return (
    <li className="border-b border-line last:border-0">
      <button className="flex w-full items-center gap-3 py-3 text-left" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        <span className="w-6 text-right text-xs font-semibold text-muted">{index + 1}</span>
        <span className={clsx("h-2.5 w-2.5 shrink-0 rounded-full", r.dot)} />
        <span className="min-w-0 flex-1">
          <span className="font-semibold">{i.name}</span>
          {i.e_number && <span className="ml-2 rounded-md bg-soft px-1.5 py-0.5 text-xs font-semibold text-muted">{i.e_number}</span>}
          {i.allergens.length > 0 && <span className="ml-2 text-xs font-semibold text-tomato">allergen</span>}
        </span>
        <span className={clsx("rounded-full px-2.5 py-1 text-xs font-bold", r.cls)}>{r.label}</span>
        <ChevronDown className={clsx("h-4 w-4 text-muted transition", open && "rotate-180")} />
      </button>
      {open && (
        <div className="mb-3 ml-11 rounded-2xl bg-soft p-3 text-sm animate-fade">
          {i.plain_name && i.plain_name.toLowerCase() !== i.name.toLowerCase() && <p className="font-semibold">{i.plain_name}</p>}
          <p className="text-muted">{i.reason}</p>
          <p className="mt-2 text-xs text-muted">
            {titleCase(i.category)}
            {i.is_additive && " · additive"}
            {i.ultra_processed_marker && " · ultra-processed marker"}
            {i.allergens.length > 0 && ` · allergens: ${i.allergens.map(titleCase).join(", ")}`}
          </p>
        </div>
      )}
    </li>
  );
}

function Ingredients({ scan }: { scan: ScanDetail }) {
  const [filter, setFilter] = useState<"all" | Rating>("all");
  const counts = scan.ingredients.reduce<Record<string, number>>((a, i) => ((a[i.rating] = (a[i.rating] ?? 0) + 1), a), {});
  const shown = filter === "all" ? scan.ingredients : scan.ingredients.filter((i) => i.rating === filter);
  return (
    <Section title={`Ingredients (${scan.ingredients.length})`} icon={<Wheat className="h-5 w-5 text-basil-600" />}>
      <div className="mb-3 flex flex-wrap gap-2">
        {(["all", "avoid", "caution", "neutral", "good"] as const).map((f) => (
          <button key={f} className={clsx("chip", filter === f ? "border-basil-600 bg-basil-600 text-white" : "hover:bg-soft")} onClick={() => setFilter(f)}>
            {f === "all" ? "All" : ratingStyle[f].label} {f !== "all" && <span className="opacity-70">{counts[f] ?? 0}</span>}
          </button>
        ))}
      </div>
      <ol>
        {shown.map((i) => (
          <IngredientRow key={`${i.name}-${scan.ingredients.indexOf(i)}`} i={i} index={scan.ingredients.indexOf(i)} />
        ))}
      </ol>
      {shown.length === 0 && <p className="py-4 text-sm text-muted">No ingredients in this group.</p>}
      <p className="mt-4 text-xs text-muted">Ingredients are listed by weight: the first few make up most of the product.</p>
    </Section>
  );
}

function NutritionPanel({ scan }: { scan: ScanDetail }) {
  const n = scan.nutrition_per_100;
  if (!scan.traffic_lights.length && !n)
    return (
      <Section title="Nutrition" icon={<FlaskConical className="h-5 w-5 text-basil-600" />}>
        <p className="text-sm text-muted">No nutrition table was found. Include the nutrition panel in your photo (or paste it) to get traffic lights.</p>
      </Section>
    );
  const unit = n?.is_beverage ? "100 ml" : "100 g";
  const rows: [string, number | null | undefined, string][] = n
    ? [
        ["Energy", n.energy_kcal, "kcal"],
        ["Fat", n.fat_g, "g"],
        ["  of which saturates", n.saturated_fat_g, "g"],
        ["  trans fat", n.trans_fat_g, "g"],
        ["Carbohydrate", n.carbohydrate_g, "g"],
        ["  of which sugars", n.sugars_g, "g"],
        ["Fibre", n.fiber_g, "g"],
        ["Protein", n.protein_g, "g"],
        ["Salt", n.salt_g, "g"],
      ]
    : [];
  return (
    <Section title={`Nutrition per ${unit}`} icon={<FlaskConical className="h-5 w-5 text-basil-600" />}>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" data-testid="traffic-lights">
        {scan.traffic_lights.map((g) => (
          <div key={g.key} className={clsx("rounded-2xl p-3 text-center", lightStyle[g.light])}>
            <p className="text-xs font-semibold uppercase tracking-wide opacity-90">{g.label}</p>
            <p className="h-display text-2xl font-bold">{g.value}g</p>
            <p className="text-xs font-semibold capitalize opacity-90">{g.light === "green" ? "low" : g.light === "amber" ? "medium" : "high"}</p>
          </div>
        ))}
      </div>
      {rows.some(([, v]) => v != null) && (
        <table className="mt-4 w-full text-sm">
          <tbody>
            {rows
              .filter(([, v]) => v != null)
              .map(([l, v, u]) => (
                <tr key={l} className="border-b border-line last:border-0">
                  <td className={clsx("py-2", l.startsWith(" ") ? "pl-4 text-muted" : "font-medium")}>{l.trim()}</td>
                  <td className="py-2 text-right font-semibold tabular-nums">
                    {Math.round((v as number) * 10) / 10} {u}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      )}
      <p className="mt-3 text-xs text-muted">Traffic lights use UK Food Standards Agency thresholds.{scan.nutrition?.basis === "per_serving" && " Converted from per-serving values."}</p>
    </Section>
  );
}

export function ResultPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const { data: scan, isLoading, error, refetch } = useQuery({ queryKey: ["scan", id], queryFn: () => scanApi.get(id) });
  const meta = useQuery({ queryKey: ["meta"], queryFn: meApi.meta, staleTime: Infinity });
  const [renaming, setRenaming] = useState(false);
  const [newName, setNewName] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [showMath, setShowMath] = useState(false);

  if (isLoading)
    return (
      <div className="space-y-4">
        <div className="skeleton h-48 rounded-3xl" />
        <div className="skeleton h-64 rounded-3xl" />
      </div>
    );
  if (error || !scan) return <ErrorBox message={errorMessage(error, "Scan not found")} onRetry={() => refetch()} />;

  const allergenLabel = (c: string) => meta.data?.allergens.find((a) => a.code === c)?.label ?? titleCase(c);
  const update = async (d: { saved?: boolean; product_name?: string }) => {
    try {
      const s = await scanApi.update(scan.id, d);
      queryClient.setQueryData(["scan", scan.id], s);
      void queryClient.invalidateQueries({ queryKey: ["scans"] });
    } catch (e) {
      toast.error(errorMessage(e));
    }
  };

  return (
    <div className="space-y-6">
      <button className="btn-ghost -ml-3" onClick={() => navigate(-1)}>
        <ArrowLeft className="h-4 w-4" /> Back
      </button>

      {/* Hero */}
      <section className="card grain relative overflow-hidden">
        <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
          <ScoreRing score={scan.score} size={156} label={scan.band} />
          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold uppercase tracking-wider text-muted">
              {scan.brand ? `${scan.brand} · ` : ""}
              {shortDate(scan.created_at)}
            </p>
            <div className="mt-1 flex items-start gap-2">
              <h1 className="h-display text-3xl font-extrabold sm:text-4xl" data-testid="product-name">
                {scan.product_name}
              </h1>
              <button className="btn-ghost mt-1 p-2" onClick={() => (setNewName(scan.product_name ?? ""), setRenaming(true))} aria-label="Rename">
                <Pencil className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-2 text-muted">{scan.summary}</p>
            <div className="mt-4 flex flex-wrap gap-2">
              <span className="chip font-semibold" style={{ color: scoreColor(scan.score), borderColor: scoreColor(scan.score) }}>
                {scan.band}
              </span>
              {scan.nova_group && (
                <span className="chip" title={NOVA[scan.nova_group].desc}>
                  NOVA {scan.nova_group} · {NOVA[scan.nova_group].label}
                </span>
              )}
              <span className="chip">{scan.additives.length} additive{scan.additives.length === 1 ? "" : "s"}</span>
            </div>
          </div>
          <div className="flex gap-2 sm:flex-col">
            <button className={clsx("btn-outline", scan.saved && "border-saffron text-saffron")} onClick={() => update({ saved: !scan.saved })} aria-pressed={scan.saved}>
              <Star className="h-4 w-4" fill={scan.saved ? "currentColor" : "none"} /> {scan.saved ? "Saved" : "Save"}
            </button>
            <button className="btn-outline text-tomato" onClick={() => setConfirmDelete(true)}>
              <Trash2 className="h-4 w-4" /> Delete
            </button>
          </div>
        </div>
        <button className="mt-5 flex items-center gap-2 text-sm font-semibold text-basil-600" onClick={() => setShowMath((s) => !s)} aria-expanded={showMath}>
          <Calculator className="h-4 w-4" /> How we calculated {scan.score}
          <ChevronDown className={clsx("h-4 w-4 transition", showMath && "rotate-180")} />
        </button>
        {showMath && (
          <div className="mt-3 rounded-2xl bg-soft p-4 text-sm animate-fade" data-testid="breakdown">
            <div className="flex justify-between py-1 font-semibold">
              <span>Starting score</span>
              <span>100</span>
            </div>
            {scan.score_breakdown.map((b) => (
              <div key={b.label} className="flex justify-between gap-4 border-t border-line py-1.5">
                <span className="text-muted">{b.label}</span>
                <span className={clsx("font-semibold tabular-nums", b.points < 0 ? "text-tomato" : "text-basil-600")}>
                  {b.points > 0 ? "+" : ""}
                  {b.points}
                </span>
              </div>
            ))}
            <div className="flex justify-between border-t border-line pt-2 font-bold">
              <span>Final (0–100)</span>
              <span>{scan.score}</span>
            </div>
          </div>
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
        <div className="space-y-6">
          <Alerts alerts={scan.personal_alerts} profileSet={scan.profile_set} />
          <NutritionPanel scan={scan} />
          <Ingredients scan={scan} />

          {(scan.allergens.length > 0 || scan.may_contain.length > 0) && (
            <Section title="Allergens" icon={<AlertTriangle className="h-5 w-5 text-saffron" />}>
              <div className="flex flex-wrap gap-2">
                {scan.allergens.map((a) => (
                  <span key={a} className="chip border-red-200 bg-red-50 font-semibold text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200">
                    Contains {allergenLabel(a)}
                  </span>
                ))}
                {scan.may_contain
                  .filter((a) => !scan.allergens.includes(a))
                  .map((a) => (
                    <span key={a} className="chip border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                      May contain {allergenLabel(a)}
                    </span>
                  ))}
              </div>
              {scan.allergen_statements.length > 0 && <p className="mt-3 text-sm text-muted">Label says: “{scan.allergen_statements.join(" ")}”</p>}
            </Section>
          )}

          <div className="grid gap-6 sm:grid-cols-2">
            <Section title="The good" icon={<ThumbsUp className="h-5 w-5 text-basil-600" />}>
              {scan.positives.length ? (
                <ul className="space-y-2 text-sm">{scan.positives.map((p) => <li key={p} className="flex gap-2"><Check className="mt-0.5 h-4 w-4 shrink-0 text-basil-600" />{p}</li>)}</ul>
              ) : (
                <p className="text-sm text-muted">Not much to highlight.</p>
              )}
            </Section>
            <Section title="Watch out for" icon={<ThumbsDown className="h-5 w-5 text-tomato" />}>
              {scan.concerns.length ? (
                <ul className="space-y-2 text-sm">{scan.concerns.map((p) => <li key={p} className="flex gap-2"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-saffron" />{p}</li>)}</ul>
              ) : (
                <p className="text-sm text-muted">No major concerns.</p>
              )}
            </Section>
          </div>

          {(scan.recommendations.length > 0 || scan.healthier_alternatives.length > 0) && (
            <Section title="What to do" icon={<Lightbulb className="h-5 w-5 text-saffron" />}>
              <ul className="space-y-2 text-sm">{scan.recommendations.map((r) => <li key={r}>• {r}</li>)}</ul>
              {scan.healthier_alternatives.length > 0 && (
                <>
                  <p className="mt-4 flex items-center gap-2 text-sm font-bold">
                    <Leaf className="h-4 w-4 text-basil-600" /> Healthier swaps
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2">{scan.healthier_alternatives.map((a) => <span key={a} className="chip bg-basil-50 text-basil-800 dark:bg-basil-900/30 dark:text-basil-100">{a}</span>)}</div>
                </>
              )}
            </Section>
          )}
        </div>

        <aside className="space-y-6 lg:sticky lg:top-24 lg:self-start">
          <Chat scanId={scan.id} />
          {scan.has_image && (
            <div className="card p-3">
              <ScanImage id={scan.id} className="max-h-80 w-full rounded-2xl object-contain" />
            </div>
          )}
          <p className="px-2 text-xs text-muted">
            Analysed by {scan.ai_model}. AI can misread small print. Always double-check the pack if you have a severe allergy.
          </p>
        </aside>
      </div>

      <Modal
        open={renaming}
        onClose={() => setRenaming(false)}
        title="Rename product"
        footer={
          <>
            <button className="btn-ghost" onClick={() => setRenaming(false)}>Cancel</button>
            <button className="btn-primary" disabled={!newName.trim()} onClick={async () => (await update({ product_name: newName.trim() }), setRenaming(false))}>Save</button>
          </>
        }
      >
        <input className="input" value={newName} onChange={(e) => setNewName(e.target.value)} maxLength={160} autoFocus aria-label="Product name" />
      </Modal>
      <Modal
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        title="Delete this scan?"
        footer={
          <>
            <button className="btn-ghost" onClick={() => setConfirmDelete(false)}>Cancel</button>
            <button
              className="btn-danger"
              onClick={async () => {
                await scanApi.remove(scan.id);
                queryClient.removeQueries({ queryKey: ["scan", scan.id] });
                void queryClient.invalidateQueries({ queryKey: ["scans"] });
                void queryClient.invalidateQueries({ queryKey: ["stats"] });
                toast.success("Scan deleted");
                navigate("/history");
              }}
            >
              Delete
            </button>
          </>
        }
      >
        <p className="text-sm text-muted">The analysis, photo and chat for “{scan.product_name}” will be permanently removed.</p>
      </Modal>
    </div>
  );
}

export { Spinner };
