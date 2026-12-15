import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useInfiniteQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { AlertOctagon, ClipboardType, History as HistoryIcon, Search, Star } from "lucide-react";
import { EmptyState, ErrorBox, ScanImage, ScoreBadge, Spinner } from "../components/ui";
import { errorMessage, scanApi } from "../lib/api";
import { shortDate } from "../lib/format";

const PAGE = 24;

export function HistoryPage() {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [saved, setSaved] = useState(false);
  const [band, setBand] = useState("");
  const [sort, setSort] = useState("newest");
  useEffect(() => {
    const t = setTimeout(() => setDebounced(q.trim()), 300);
    return () => clearTimeout(t);
  }, [q]);

  const query = useInfiniteQuery({
    queryKey: ["scans", "list", debounced, saved, band, sort],
    queryFn: ({ pageParam }) => scanApi.list({ q: debounced || undefined, saved: saved || undefined, band: band || undefined, sort, limit: PAGE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (last, all) => (all.length * PAGE < last.total ? all.length * PAGE : undefined),
  });
  const items = query.data?.pages.flatMap((p) => p.items) ?? [];
  const total = query.data?.pages[0]?.total ?? 0;

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="h-display text-4xl font-extrabold">History</h1>
          <p className="mt-1 text-muted">{total} scan{total === 1 ? "" : "s"}</p>
        </div>
        <Link to="/compare" className="btn-outline">Compare two products</Link>
      </div>

      <div className="mt-6 flex flex-wrap gap-2">
        <div className="relative min-w-64 flex-1">
          <Search className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input className="input rounded-full pl-10" placeholder="Search products, brands or ingredients" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search scans" />
        </div>
        <button className={clsx("chip", saved ? "border-saffron bg-saffron text-white" : "bg-card")} onClick={() => setSaved((s) => !s)} aria-pressed={saved}>
          <Star className="h-4 w-4" fill={saved ? "currentColor" : "none"} /> Saved
        </button>
        <select className="input w-auto rounded-full py-2" value={band} onChange={(e) => setBand(e.target.value)} aria-label="Filter by rating">
          <option value="">All ratings</option>
          {["Excellent", "Good", "Fair", "Poor", "Very Poor"].map((b) => <option key={b}>{b}</option>)}
        </select>
        <select className="input w-auto rounded-full py-2" value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort">
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
          <option value="score_desc">Healthiest first</option>
          <option value="score_asc">Least healthy first</option>
        </select>
      </div>

      <div className="mt-6">
        {query.isLoading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{[0, 1, 2, 3, 4, 5].map((i) => <div key={i} className="skeleton h-28 rounded-3xl" />)}</div>
        ) : query.error ? (
          <ErrorBox message={errorMessage(query.error)} onRetry={() => query.refetch()} />
        ) : items.length === 0 ? (
          <EmptyState
            icon={<HistoryIcon className="h-7 w-7" />}
            title={debounced || saved || band ? "No matching scans" : "No scans yet"}
            body={debounced || saved || band ? "Try a different search or filter." : "Scan your first food label to start building your history."}
            action={!debounced && !saved && !band ? <Link to="/scan" className="btn-primary">Scan a label</Link> : undefined}
          />
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {items.map((s) => (
                <Link key={s.id} to={`/scans/${s.id}`} className="card flex items-center gap-4 p-4 transition hover:-translate-y-0.5 hover:shadow-lg">
                  {s.has_image ? (
                    <ScanImage id={s.id} className="h-16 w-16 shrink-0 rounded-2xl" />
                  ) : (
                    <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-soft text-muted"><ClipboardType className="h-6 w-6" /></div>
                  )}
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-bold">{s.product_name}</p>
                    <p className="truncate text-xs text-muted">{s.brand ? `${s.brand} · ` : ""}{shortDate(s.created_at)}</p>
                    <div className="mt-1 flex items-center gap-2 text-xs font-semibold">
                      <span>{s.band}</span>
                      {s.saved && <Star className="h-3.5 w-3.5 text-saffron" fill="currentColor" />}
                      {s.alert_count > 0 && <span className="flex items-center gap-1 text-tomato"><AlertOctagon className="h-3.5 w-3.5" />{s.alert_count}</span>}
                    </div>
                  </div>
                  <ScoreBadge score={s.score} />
                </Link>
              ))}
            </div>
            {query.hasNextPage && (
              <button className="btn-outline mx-auto mt-6 flex" onClick={() => query.fetchNextPage()} disabled={query.isFetchingNextPage}>
                {query.isFetchingNextPage && <Spinner className="h-4 w-4" />} Load more
              </button>
            )}
          </>
        )}
      </div>
    </div>
  );
}
