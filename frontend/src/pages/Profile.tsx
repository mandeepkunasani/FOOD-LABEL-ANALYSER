import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { Check, HeartPulse, KeyRound, Plus, Sparkles, Trash2, UserRound, X } from "lucide-react";
import { toast } from "sonner";
import { signOut } from "../components/Shell";
import { Modal, Section, Spinner } from "../components/ui";
import { authApi, errorMessage, meApi } from "../lib/api";
import { queryClient } from "../lib/query";
import type { Health } from "../lib/types";
import { useAuth } from "../store/auth";

function HealthForm() {
  const meta = useQuery({ queryKey: ["meta"], queryFn: meApi.meta, staleTime: Infinity });
  const health = useQuery({ queryKey: ["health"], queryFn: meApi.health });
  const [form, setForm] = useState<Health | null>(null);
  const [avoid, setAvoid] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (health.data && !form) setForm(health.data);
  }, [health.data, form]);
  if (!form || !meta.data) return <div className="skeleton h-80 rounded-3xl" />;

  const toggle = (key: "allergies" | "conditions", code: string) =>
    setForm({ ...form, [key]: form[key].includes(code) ? form[key].filter((c) => c !== code) : [...form[key], code] });
  const addAvoid = () => {
    const w = avoid.trim().toLowerCase();
    if (w && !form.avoid_ingredients.includes(w)) setForm({ ...form, avoid_ingredients: [...form.avoid_ingredients, w] });
    setAvoid("");
  };
  const save = async () => {
    setBusy(true);
    try {
      const saved = await meApi.saveHealth(form);
      queryClient.setQueryData(["health"], saved);
      void queryClient.invalidateQueries({ queryKey: ["scan"] });
      void queryClient.invalidateQueries({ queryKey: ["scans"] });
      toast.success("Health profile saved. Your past scans are updated too.");
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Section title="Health profile" icon={<HeartPulse className="h-5 w-5 text-tomato" />}>
      <p className="-mt-2 mb-5 text-sm text-muted">Used to personalise every analysis. Only you can see it.</p>
      <p className="label">Allergies</p>
      <div className="flex flex-wrap gap-2">
        {meta.data.allergens.map((a) => {
          const on = form.allergies.includes(a.code);
          return (
            <button key={a.code} className={clsx("chip", on ? "border-tomato bg-tomato text-white" : "bg-card hover:bg-soft")} onClick={() => toggle("allergies", a.code)} aria-pressed={on}>
              {on && <Check className="h-3.5 w-3.5" />} {a.label}
            </button>
          );
        })}
      </div>
      <p className="label mt-6">Diet</p>
      <div className="grid gap-2 sm:grid-cols-2">
        {meta.data.diets.map((d) => (
          <label key={d.code} className={clsx("flex cursor-pointer items-center gap-3 rounded-2xl border p-3 text-sm transition", form.diet === d.code ? "border-basil-500 bg-basil-50 dark:bg-basil-900/30" : "border-line hover:bg-soft")}>
            <input type="radio" name="diet" className="accent-basil-600" checked={form.diet === d.code} onChange={() => setForm({ ...form, diet: d.code })} />
            {d.label}
          </label>
        ))}
      </div>
      <p className="label mt-6">Health conditions & goals</p>
      <div className="flex flex-wrap gap-2">
        {meta.data.conditions.map((c) => {
          const on = form.conditions.includes(c.code);
          return (
            <button key={c.code} className={clsx("chip", on ? "border-basil-600 bg-basil-600 text-white" : "bg-card hover:bg-soft")} onClick={() => toggle("conditions", c.code)} aria-pressed={on}>
              {on && <Check className="h-3.5 w-3.5" />} {c.label}
            </button>
          );
        })}
      </div>
      <p className="label mt-6">Ingredients I want to avoid</p>
      <div className="flex gap-2">
        <input className="input" placeholder="e.g. palm oil, maida" value={avoid} onChange={(e) => setAvoid(e.target.value)} onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addAvoid())} maxLength={60} />
        <button className="btn-outline shrink-0" onClick={addAvoid} aria-label="Add ingredient"><Plus className="h-4 w-4" /></button>
      </div>
      <div className="mt-2 flex flex-wrap gap-2">
        {form.avoid_ingredients.map((w) => (
          <span key={w} className="chip bg-soft">
            {w}
            <button onClick={() => setForm({ ...form, avoid_ingredients: form.avoid_ingredients.filter((x) => x !== w) })} aria-label={`Remove ${w}`}><X className="h-3.5 w-3.5" /></button>
          </span>
        ))}
      </div>
      <button className="btn-primary mt-6" onClick={save} disabled={busy}>
        {busy && <Spinner className="h-4 w-4" />} Save health profile
      </button>
    </Section>
  );
}

function PersonalForm() {
  const user = useAuth((s) => s.user)!;
  const [form, setForm] = useState({ full_name: user.full_name, age: user.age ?? "", gender: user.gender ?? "", location: user.location ?? "" });
  const [busy, setBusy] = useState(false);
  return (
    <Section title="Personal details" icon={<UserRound className="h-5 w-5 text-basil-600" />}>
      <form
        className="grid gap-4 sm:grid-cols-2"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          try {
            const u = await meApi.update({ full_name: form.full_name, age: form.age === "" ? null : Number(form.age), gender: form.gender || null, location: form.location || null });
            useAuth.getState().setUser(u);
            toast.success("Profile saved");
          } catch (err) {
            toast.error(errorMessage(err));
          } finally {
            setBusy(false);
          }
        }}
      >
        <label className="block sm:col-span-2"><span className="label">Full name</span><input className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required maxLength={100} /></label>
        <label className="block"><span className="label">Email</span><input className="input opacity-70" value={user.email} disabled /></label>
        <label className="block"><span className="label">Age</span><input className="input" type="number" min={1} max={149} value={form.age} onChange={(e) => setForm({ ...form, age: e.target.value })} /></label>
        <label className="block">
          <span className="label">Gender</span>
          <select className="input" value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })}>
            <option value="">Not set</option><option value="female">Female</option><option value="male">Male</option><option value="other">Other</option><option value="prefer-not-to-say">Prefer not to say</option>
          </select>
        </label>
        <label className="block"><span className="label">Location</span><input className="input" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} maxLength={100} /></label>
        <div className="sm:col-span-2"><button className="btn-primary" disabled={busy}>{busy && <Spinner className="h-4 w-4" />} Save details</button></div>
      </form>
    </Section>
  );
}

function Security() {
  const [pw, setPw] = useState({ current: "", next: "" });
  const [del, setDel] = useState(false);
  const [delPw, setDelPw] = useState("");
  const navigate = useNavigate();
  return (
    <Section title="Security" icon={<KeyRound className="h-5 w-5 text-basil-600" />}>
      <form
        className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]"
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            await authApi.changePassword(pw.current, pw.next);
            setPw({ current: "", next: "" });
            toast.success("Password changed. Other devices were signed out.");
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }}
      >
        <input className="input" type="password" placeholder="Current password" autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} required />
        <input className="input" type="password" placeholder="New password" autoComplete="new-password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} required minLength={8} />
        <button className="btn-outline">Change</button>
      </form>
      <button className="btn-ghost mt-6 text-tomato" onClick={() => setDel(true)}><Trash2 className="h-4 w-4" /> Delete my account</button>
      <Modal
        open={del}
        onClose={() => setDel(false)}
        title="Delete account?"
        footer={
          <>
            <button className="btn-ghost" onClick={() => setDel(false)}>Cancel</button>
            <button
              className="btn-danger"
              disabled={!delPw}
              onClick={async () => {
                try {
                  await meApi.remove(delPw);
                  await signOut();
                  navigate("/");
                } catch (err) {
                  toast.error(errorMessage(err));
                }
              }}
            >
              Delete forever
            </button>
          </>
        }
      >
        <p className="mb-4 text-sm text-muted">All scans, photos, chats and your health profile will be permanently deleted.</p>
        <input className="input" type="password" placeholder="Confirm with your password" value={delPw} onChange={(e) => setDelPw(e.target.value)} />
      </Modal>
    </Section>
  );
}

export function ProfilePage() {
  const [params] = useSearchParams();
  const welcome = params.get("welcome") === "1";
  return (
    <div className="space-y-6">
      <div>
        <h1 className="h-display text-4xl font-extrabold">Your profile</h1>
        {welcome && (
          <p className="mt-3 flex items-center gap-2 rounded-2xl bg-lime-zest/50 p-4 text-sm text-basil-900">
            <Sparkles className="h-5 w-5" /> Welcome! Set up your health profile below so every scan is personalised. Then head to <b>Scan</b>.
          </p>
        )}
      </div>
      <HealthForm />
      <PersonalForm />
      <Security />
    </div>
  );
}
