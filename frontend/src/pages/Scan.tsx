import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { Camera, ClipboardType, ImagePlus, Lightbulb, ScanLine, Sparkles, X } from "lucide-react";
import { ErrorBox, ScoreBadge, Spinner } from "../components/ui";
import { errorMessage, meApi, scanApi } from "../lib/api";
import { compressImage, shortDate } from "../lib/format";
import { queryClient } from "../lib/query";

const STEPS = ["Uploading label…", "Reading the ingredients…", "Checking additives & allergens…", "Calculating your score…"];

export function ScanPage() {
  const [mode, setMode] = useState<"photo" | "text">("photo");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [drag, setDrag] = useState(false);
  const cameraInput = useRef<HTMLInputElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const recent = useQuery({ queryKey: ["scans", "recent"], queryFn: () => scanApi.list({ limit: 4 }) });
  const health = useQuery({ queryKey: ["health"], queryFn: meApi.health });
  const profileEmpty = health.data && !health.data.allergies.length && !health.data.conditions.length && health.data.diet === "none";

  useEffect(() => {
    if (!file) return setPreview(null);
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  useEffect(() => {
    if (!busy) return;
    setStep(0);
    const t = setInterval(() => setStep((s) => Math.min(STEPS.length - 1, s + 1)), 2200);
    return () => clearInterval(t);
  }, [busy]);

  function pick(f: File | undefined | null) {
    setError(null);
    if (!f) return;
    if (!f.type.startsWith("image/")) return setError("Please choose a photo (JPG, PNG or WebP).");
    if (f.size > 25 * 1024 * 1024) return setError("That photo is too large.");
    setFile(f);
  }

  async function analyse() {
    setBusy(true);
    setError(null);
    try {
      const payload =
        mode === "photo" && file ? { image: await compressImage(file), product_name: name || undefined } : { text, product_name: name || undefined };
      const scan = await scanApi.create(payload);
      await queryClient.invalidateQueries({ queryKey: ["scans"] });
      await queryClient.invalidateQueries({ queryKey: ["stats"] });
      queryClient.setQueryData(["scan", scan.id], scan);
      navigate(`/scans/${scan.id}`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  const ready = mode === "photo" ? !!file : text.trim().length >= 3;

  return (
    <div className="grid gap-8 lg:grid-cols-[1.4fr_1fr]">
      <div>
        <h1 className="h-display text-4xl font-extrabold sm:text-5xl">Scan a label</h1>
        <p className="mt-2 text-muted">Photograph the ingredients panel, or paste the ingredients list.</p>

        {profileEmpty && (
          <Link to="/profile" className="mt-5 flex items-center gap-3 rounded-2xl border border-basil-200 bg-basil-50 p-4 text-sm text-basil-900 dark:border-basil-900 dark:bg-basil-900/30 dark:text-basil-100">
            <Sparkles className="h-5 w-5 shrink-0 text-basil-600" />
            <span>
              <b>Personalise your results:</b> add allergies, diet and health conditions to get alerts made for you.
            </span>
          </Link>
        )}

        <div className="mt-6 inline-flex rounded-full bg-soft p-1">
          {(
            [
              ["photo", Camera, "Photo"],
              ["text", ClipboardType, "Paste text"],
            ] as const
          ).map(([m, Icon, label]) => (
            <button key={m} className={clsx("flex items-center gap-2 rounded-full px-5 py-2 text-sm font-semibold transition", mode === m ? "bg-card shadow" : "text-muted")} onClick={() => setMode(m)}>
              <Icon className="h-4 w-4" /> {label}
            </button>
          ))}
        </div>

        <div className="card mt-4">
          {mode === "photo" ? (
            preview ? (
              <div className="relative overflow-hidden rounded-2xl bg-soft">
                <img src={preview} alt="Selected label" className="mx-auto max-h-96 object-contain" />
                {!busy && (
                  <button className="absolute right-3 top-3 rounded-full bg-black/60 p-2 text-white" onClick={() => setFile(null)} aria-label="Remove photo">
                    <X className="h-4 w-4" />
                  </button>
                )}
                {busy && <div className="absolute inset-x-0 top-0 h-1 animate-pulse bg-basil-500" />}
              </div>
            ) : (
              <div
                className={clsx("flex flex-col items-center rounded-2xl border-2 border-dashed px-6 py-12 text-center transition", drag ? "border-basil-500 bg-basil-50 dark:bg-basil-900/20" : "border-line")}
                onDragOver={(e) => (e.preventDefault(), setDrag(true))}
                onDragLeave={() => setDrag(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDrag(false);
                  pick(e.dataTransfer.files[0]);
                }}
              >
                <div className="flex h-16 w-16 items-center justify-center rounded-3xl bg-lime-zest text-basil-900">
                  <ScanLine className="h-8 w-8" />
                </div>
                <p className="mt-4 font-semibold">Drop a photo here</p>
                <p className="text-sm text-muted">JPG, PNG or WebP</p>
                <div className="mt-5 flex flex-wrap justify-center gap-2">
                  <button className="btn-primary" onClick={() => cameraInput.current?.click()}>
                    <Camera className="h-4 w-4" /> Take photo
                  </button>
                  <button className="btn-outline" onClick={() => fileInput.current?.click()}>
                    <ImagePlus className="h-4 w-4" /> Choose file
                  </button>
                </div>
                <input ref={cameraInput} type="file" accept="image/*" capture="environment" className="hidden" onChange={(e) => pick(e.target.files?.[0])} />
                <input ref={fileInput} type="file" accept="image/jpeg,image/png,image/webp,image/heic" className="hidden" onChange={(e) => pick(e.target.files?.[0])} data-testid="file-input" />
              </div>
            )
          ) : (
            <textarea
              className="input min-h-48 resize-y leading-relaxed"
              placeholder={"Ingredients: Whole wheat flour (atta), sugar, edible vegetable oil (palm), salt, raising agent (INS 500(ii))…\n\nOptionally paste the nutrition table too."}
              value={text}
              maxLength={6000}
              onChange={(e) => setText(e.target.value)}
              aria-label="Ingredients text"
            />
          )}

          <label className="mt-4 block">
            <span className="label">Product name (optional)</span>
            <input className="input" placeholder="e.g. Masala oats" value={name} onChange={(e) => setName(e.target.value)} maxLength={160} />
          </label>

          {error && (
            <div className="mt-4">
              <ErrorBox message={error} />
            </div>
          )}

          <button className="btn-primary mt-5 w-full py-3.5 text-base" disabled={!ready || busy} onClick={analyse}>
            {busy ? (
              <>
                <Spinner className="h-5 w-5" /> {STEPS[step]}
              </>
            ) : (
              <>
                <Sparkles className="h-5 w-5" /> Analyse label
              </>
            )}
          </button>
        </div>
      </div>

      <aside className="space-y-4">
        <div className="card">
          <h2 className="flex items-center gap-2 font-bold">
            <Lightbulb className="h-5 w-5 text-saffron" /> For the best results
          </h2>
          <ul className="mt-3 space-y-2 text-sm text-muted">
            <li>• Fill the frame with the <b className="text-ink">ingredients list</b>; include the nutrition table if it fits.</li>
            <li>• Use good light and avoid glare on shiny packets.</li>
            <li>• Hold steady so the small print is sharp.</li>
            <li>• Curved packets? Take two photos and scan the clearer one.</li>
          </ul>
        </div>
        <div className="card">
          <div className="flex items-center justify-between">
            <h2 className="font-bold">Recent scans</h2>
            <Link to="/history" className="text-sm font-semibold text-basil-600">
              See all
            </Link>
          </div>
          <div className="mt-3 space-y-2">
            {recent.isLoading && [0, 1].map((i) => <div key={i} className="skeleton h-14 rounded-2xl" />)}
            {recent.data?.items.length === 0 && <p className="py-4 text-sm text-muted">Nothing yet. Your first scan will show up here.</p>}
            {recent.data?.items.map((s) => (
              <Link key={s.id} to={`/scans/${s.id}`} className="flex items-center gap-3 rounded-2xl p-2 hover:bg-soft">
                <ScoreBadge score={s.score} />
                <div className="min-w-0">
                  <p className="truncate font-semibold">{s.product_name}</p>
                  <p className="text-xs text-muted">
                    {s.band} · {shortDate(s.created_at)}
                  </p>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </aside>
    </div>
  );
}
