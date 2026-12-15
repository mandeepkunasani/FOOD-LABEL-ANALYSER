import { Link } from "react-router-dom";
import { AlertTriangle, Camera, MessageCircle, ShieldCheck, Sparkles, TrafficCone } from "lucide-react";
import { Logo, ScoreRing } from "../components/ui";

export function Landing() {
  return (
    <div className="min-h-full">
      <header className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
        <Logo />
        <div className="flex gap-2">
          <Link to="/login" className="btn-ghost">
            Sign in
          </Link>
          <Link to="/register" className="btn-primary">
            Get started
          </Link>
        </div>
      </header>

      <section className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-12 lg:grid-cols-[1.1fr_1fr] lg:py-20">
        <div className="animate-rise">
          <span className="chip bg-card text-basil-700">
            <Sparkles className="h-4 w-4" /> Powered by Google Gemini
          </span>
          <h1 className="h-display mt-5 text-5xl font-extrabold leading-[1.02] sm:text-6xl">
            Know what you eat <span className="text-basil-600">before</span> you eat it.
          </h1>
          <p className="mt-5 max-w-lg text-lg text-muted">
            Snap the label on any packaged food. FoodDE reads every ingredient, scores it with a transparent formula, and warns you about
            allergens and anything that clashes with your diet or health.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/register" className="btn-primary px-7 py-3.5 text-base">
              <Camera className="h-5 w-5" /> Scan your first label
            </Link>
            <Link to="/login" className="btn-outline px-7 py-3.5 text-base">
              I have an account
            </Link>
          </div>
        </div>

        {/* Sample result card */}
        <div className="relative animate-rise">
          <div className="absolute -inset-6 -z-10 rounded-[3rem] bg-lime-zest/40 blur-2xl" />
          <div className="card grain shadow-xl">
            <div className="flex items-center gap-5">
              <ScoreRing score={34} size={120} label="Poor" />
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-muted">Cream biscuits · example</p>
                <p className="h-display mt-1 text-2xl font-bold">Ultra-processed treat</p>
                <p className="mt-1 text-sm text-muted">Refined flour and sugar lead the list; high in saturated fat.</p>
              </div>
            </div>
            <div className="mt-5 grid grid-cols-4 gap-2 text-center text-xs font-semibold">
              {[
                ["Fat", "red"],
                ["Sat fat", "red"],
                ["Sugars", "red"],
                ["Salt", "amber"],
              ].map(([l, c]) => (
                <div key={l} className={`rounded-2xl py-3 text-white ${c === "red" ? "bg-tomato" : "bg-saffron"}`}>
                  {l}
                </div>
              ))}
            </div>
            <div className="mt-4 flex items-start gap-3 rounded-2xl bg-red-50 p-3 text-sm text-red-800 dark:bg-red-950/40 dark:text-red-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /> <span><b>Contains milk</b>: you listed a dairy allergy.</span>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-4 px-4 pb-20 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { icon: Camera, t: "Photo or text", d: "Point your camera at the ingredients panel, or paste the list." },
          { icon: TrafficCone, t: "Honest score", d: "0–100 score with every point explained, plus UK FSA traffic lights." },
          { icon: ShieldCheck, t: "Made for you", d: "Allergies, vegan/Jain/halal diets, diabetes, blood pressure and more." },
          { icon: MessageCircle, t: "Ask anything", d: "Chat with an AI nutritionist about the exact product you scanned." },
        ].map(({ icon: Icon, t, d }) => (
          <div key={t} className="card">
            <Icon className="h-6 w-6 text-basil-600" />
            <h3 className="mt-4 font-bold">{t}</h3>
            <p className="mt-1 text-sm text-muted">{d}</p>
          </div>
        ))}
      </section>
    </div>
  );
}
