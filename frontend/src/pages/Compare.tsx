import { useSearchParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { GitCompareArrows, Trophy } from "lucide-react";
import { EmptyState, ScoreRing } from "../components/ui";
import { scanApi } from "../lib/api";
import { lightStyle, NOVA } from "../lib/format";
import type { ScanDetail } from "../lib/types";

const METRICS: { key: keyof NonNullable<ScanDetail["nutrition_per_100"]>; label: string; better: "low" | "high" }[] = [
  { key: "energy_kcal", label: "Energy (kcal)", better: "low" },
  { key: "sugars_g", label: "Sugars (g)", better: "low" },
  { key: "saturated_fat_g", label: "Saturated fat (g)", better: "low" },
  { key: "salt_g", label: "Salt (g)", better: "low" },
  { key: "fiber_g", label: "Fibre (g)", better: "high" },
  { key: "protein_g", label: "Protein (g)", better: "high" },
];

export function ComparePage() {
  const [params, setParams] = useSearchParams();
  const a = params.get("a") ?? "";
  const b = params.get("b") ?? "";
  const list = useQuery({ queryKey: ["scans", "compare-options"], queryFn: () => scanApi.list({ limit: 100 }) });
  const qa = useQuery({ queryKey: ["scan", a], queryFn: () => scanApi.get(a), enabled: !!a });
  const qb = useQuery({ queryKey: ["scan", b], queryFn: () => scanApi.get(b), enabled: !!b });
  const set = (k: "a" | "b", v: string) => {
    const next = new URLSearchParams(params);
    if (v) next.set(k, v);
    else next.delete(k);
    setParams(next, { replace: true });
  };

  if (list.data && list.data.total < 2)
    return <EmptyState icon={<GitCompareArrows className="h-7 w-7" />} title="Scan at least two products" body="Then compare them side by side here." action={<Link to="/scan" className="btn-primary">Scan a label</Link>} />;

  const scans = [qa.data, qb.data];
  const both = qa.data && qb.data;
  const winner = both ? (qa.data!.score === qb.data!.score ? null : qa.data!.score > qb.data!.score ? 0 : 1) : null;

  return (
    <div>
      <h1 className="h-display text-4xl font-extrabold">Compare</h1>
      <p className="mt-1 text-muted">Pick two scanned products to see which is the better choice.</p>
      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        {(["a", "b"] as const).map((k, idx) => (
          <select key={k} className="input" value={idx === 0 ? a : b} onChange={(e) => set(k, e.target.value)} aria-label={`Product ${idx + 1}`}>
            <option value="">Choose product {idx + 1}…</option>
            {list.data?.items.map((s) => (
              <option key={s.id} value={s.id} disabled={s.id === (idx === 0 ? b : a)}>
                {s.product_name} ({s.score})
              </option>
            ))}
          </select>
        ))}
      </div>

      {both && (
        <div className="mt-6 space-y-6 animate-rise">
          <div className="grid gap-4 sm:grid-cols-2">
            {scans.map((s, i) => (
              <Link key={s!.id} to={`/scans/${s!.id}`} className={clsx("card flex items-center gap-5 transition", winner === i && "border-basil-500 ring-4 ring-basil-500/15")}>
                <ScoreRing score={s!.score} size={110} label={s!.band} />
                <div className="min-w-0">
                  {winner === i && <p className="mb-1 flex items-center gap-1 text-xs font-bold uppercase tracking-wider text-basil-600"><Trophy className="h-4 w-4" /> Better choice</p>}
                  <p className="h-display truncate text-xl font-bold">{s!.product_name}</p>
                  <p className="text-sm text-muted">{s!.nova_group ? `NOVA ${s!.nova_group} · ${NOVA[s!.nova_group].label}` : ""}</p>
                  <p className="mt-1 text-sm text-muted">{s!.additives.length} additives · {s!.personal_alerts.filter((x) => x.severity === "danger").length} personal alerts</p>
                </div>
              </Link>
            ))}
          </div>
          <div className="card overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wider text-muted">
                  <th className="pb-3">Per 100 g/ml</th>
                  <th className="pb-3 text-right">{qa.data!.product_name}</th>
                  <th className="pb-3 text-right">{qb.data!.product_name}</th>
                </tr>
              </thead>
              <tbody>
                {METRICS.map((m) => {
                  const va = qa.data!.nutrition_per_100?.[m.key] as number | null | undefined;
                  const vb = qb.data!.nutrition_per_100?.[m.key] as number | null | undefined;
                  const best = va != null && vb != null && va !== vb ? ((m.better === "low" ? va < vb : va > vb) ? 0 : 1) : null;
                  return (
                    <tr key={m.key} className="border-t border-line">
                      <td className="py-2.5 font-medium">{m.label}</td>
                      {[va, vb].map((v, i) => (
                        <td key={i} className={clsx("py-2.5 text-right tabular-nums", best === i && "font-bold text-basil-600")}>{v != null ? Math.round(v * 10) / 10 : "—"}</td>
                      ))}
                    </tr>
                  );
                })}
                <tr className="border-t border-line">
                  <td className="py-2.5 font-medium">Traffic lights</td>
                  {scans.map((s, i) => (
                    <td key={i} className="py-2.5">
                      <div className="flex justify-end gap-1">
                        {s!.traffic_lights.length ? s!.traffic_lights.map((g) => <span key={g.key} title={`${g.label}: ${g.value} g`} className={clsx("h-4 w-4 rounded-full", lightStyle[g.light])} />) : <span className="text-muted">—</span>}
                      </div>
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
