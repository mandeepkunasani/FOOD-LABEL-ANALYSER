import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertOctagon, BarChart3, Trophy, TrendingDown } from "lucide-react";
import { EmptyState, ErrorBox, ScoreBadge } from "../components/ui";
import { errorMessage, scanApi } from "../lib/api";
import { scoreColor } from "../lib/format";

const BANDS = ["Excellent", "Good", "Fair", "Poor", "Very Poor"];
const BAND_SCORE: Record<string, number> = { Excellent: 90, Good: 70, Fair: 50, Poor: 30, "Very Poor": 10 };

export function InsightsPage() {
  const { data, isLoading, error, refetch } = useQuery({ queryKey: ["stats"], queryFn: scanApi.stats });
  if (isLoading) return <div className="grid gap-4 sm:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="skeleton h-32 rounded-3xl" />)}</div>;
  if (error || !data) return <ErrorBox message={errorMessage(error)} onRetry={() => refetch()} />;
  if (data.total === 0)
    return <EmptyState icon={<BarChart3 className="h-7 w-7" />} title="No insights yet" body="Scan a few products and we'll show trends in your food choices." action={<Link to="/scan" className="btn-primary">Scan a label</Link>} />;

  const trend = data.trend.map((t, i) => ({ ...t, n: i + 1 }));
  const bands = BANDS.map((b) => ({ band: b, count: data.bands[b] ?? 0 }));
  const tooltip = { contentStyle: { background: "var(--card)", border: "1px solid var(--line)", borderRadius: 16, color: "var(--ink)" } };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="h-display text-4xl font-extrabold">Insights</h1>
        <p className="mt-1 text-muted">How healthy are the products you scan?</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="card">
          <p className="text-sm font-semibold text-muted">Average score</p>
          <p className="h-display mt-2 text-5xl font-extrabold" style={{ color: scoreColor(data.average_score ?? 0) }}>{data.average_score}</p>
        </div>
        <div className="card">
          <p className="text-sm font-semibold text-muted">Products scanned</p>
          <p className="h-display mt-2 text-5xl font-extrabold">{data.total}</p>
        </div>
        <Link to={`/scans/${data.best?.id}`} className="card hover:shadow-lg">
          <p className="flex items-center gap-1.5 text-sm font-semibold text-muted"><Trophy className="h-4 w-4 text-basil-600" /> Healthiest</p>
          <div className="mt-3 flex items-center gap-3"><ScoreBadge score={data.best!.score} /><p className="truncate font-bold">{data.best!.name}</p></div>
        </Link>
        <Link to={`/scans/${data.worst?.id}`} className="card hover:shadow-lg">
          <p className="flex items-center gap-1.5 text-sm font-semibold text-muted"><TrendingDown className="h-4 w-4 text-tomato" /> Least healthy</p>
          <div className="mt-3 flex items-center gap-3"><ScoreBadge score={data.worst!.score} /><p className="truncate font-bold">{data.worst!.name}</p></div>
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card">
          <h2 className="font-bold">Score of each scan</h2>
          <div className="mt-4 h-64">
            <ResponsiveContainer>
              <AreaChart data={trend}>
                <defs>
                  <linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#2f9e5f" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="#2f9e5f" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--line)" />
                <XAxis dataKey="n" tick={{ fill: "var(--muted)", fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fill: "var(--muted)", fontSize: 12 }} />
                <Tooltip {...tooltip} labelFormatter={(_, p) => p?.[0]?.payload?.name ?? ""} />
                <Area type="monotone" dataKey="score" stroke="#1f7a4a" strokeWidth={2.5} fill="url(#g)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="card">
          <h2 className="font-bold">Ratings breakdown</h2>
          <div className="mt-4 h-64">
            <ResponsiveContainer>
              <BarChart data={bands}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--line)" vertical={false} />
                <XAxis dataKey="band" tick={{ fill: "var(--muted)", fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fill: "var(--muted)", fontSize: 12 }} />
                <Tooltip {...tooltip} cursor={{ fill: "var(--soft)" }} />
                <Bar dataKey="count" radius={[10, 10, 0, 0]}>
                  {bands.map((b) => <Cell key={b.band} fill={scoreColor(BAND_SCORE[b.band])} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card">
          <h2 className="font-bold">Ingredients you meet most often (to limit or avoid)</h2>
          <ul className="mt-4 space-y-3">
            {data.top_flagged.map((f) => (
              <li key={f.name}>
                <div className="flex justify-between text-sm"><span className="font-medium">{f.name}</span><span className="text-muted">{f.count}×</span></div>
                <div className="mt-1 h-2 rounded-full bg-soft"><div className="h-2 rounded-full bg-saffron" style={{ width: `${(f.count / data.top_flagged[0].count) * 100}%` }} /></div>
              </li>
            ))}
            {!data.top_flagged.length && <p className="text-sm text-muted">Nothing flagged. Nice!</p>}
          </ul>
        </section>
        <section className="card">
          <h2 className="font-bold">Processing levels</h2>
          <div className="mt-4 space-y-3">
            {[1, 2, 3, 4].map((n) => {
              const count = data.nova[String(n)] ?? 0;
              return (
                <div key={n}>
                  <div className="flex justify-between text-sm"><span className="font-medium">NOVA {n}</span><span className="text-muted">{count}</span></div>
                  <div className="mt-1 h-2 rounded-full bg-soft"><div className="h-2 rounded-full" style={{ width: `${(count / data.total) * 100}%`, background: ["#1f9d55", "#7cb342", "#f2a516", "#e5483b"][n - 1] }} /></div>
                </div>
              );
            })}
          </div>
          {data.danger_alerts > 0 && (
            <p className="mt-5 flex items-center gap-2 rounded-2xl bg-red-50 p-3 text-sm text-red-800 dark:bg-red-950/40 dark:text-red-200">
              <AlertOctagon className="h-4 w-4" /> {data.danger_alerts} serious alert{data.danger_alerts === 1 ? "" : "s"} across your scans, based on your health profile.
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
