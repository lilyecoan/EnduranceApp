"use client";
import { useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { Check, X } from "lucide-react";
import { editSession, type PlanSession, type SessionEdit, type WeekPlan } from "@/lib/trainingApi";
import { dayLabel } from "@/lib/weekPlan";

const SPORTS = [
  { id: "Swim", label: "Swim" },
  { id: "Bike", label: "Bike" },
  { id: "Run", label: "Run" },
  { id: "Strength", label: "Strength" },
  { id: "Cross", label: "Low-impact cardio" },
  { id: "Mobility", label: "Mobility" },
];

const inputCls =
  "w-full text-sm bg-bg border border-stroke rounded-xl px-3 py-2 text-fg focus:outline-none focus:border-muted";

type Props = {
  session: PlanSession;
  weekDates: string[];
  todayIso: string;
  onSaved: (plan: WeekPlan) => void;
  onClose: () => void;
};

/** Inline editor for one planned session: move day, change sport or length, or skip. */
export function SessionEditor({ session, weekDates, todayIso, onSaved, onClose }: Props) {
  const { getToken } = useAuth();
  const [day, setDay] = useState(session.date);
  const [sport, setSport] = useState(session.sport);
  const [minutes, setMinutes] = useState(String(session.duration_min));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(edit: SessionEdit) {
    setSaving(true);
    setError(null);
    try {
      onSaved(await editSession(await getToken(), session.id, edit));
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't save the change.");
    } finally {
      setSaving(false);
    }
  }

  function apply() {
    const edit: SessionEdit = {};
    if (day !== session.date) edit.date = day;
    if (sport !== session.sport) edit.sport = sport;
    const m = Number(minutes);
    if (m && m !== session.duration_min) edit.duration_min = m;
    if (!Object.keys(edit).length) return onClose();
    save(edit);
  }

  return (
    <div className="mt-3 rounded-[18px] border border-stroke bg-bg/60 p-3 space-y-3">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <label className="text-[11px] font-semibold text-muted space-y-1">
          <span>Day</span>
          <select className={inputCls} value={day} onChange={(e) => setDay(e.target.value)}>
            {weekDates.filter((d) => d >= todayIso).map((d) => (
              <option key={d} value={d}>{dayLabel(d)} {new Date(d + "T12:00:00").getDate()}</option>
            ))}
          </select>
        </label>
        <label className="text-[11px] font-semibold text-muted space-y-1">
          <span>Workout</span>
          <select className={inputCls} value={sport} onChange={(e) => setSport(e.target.value)}>
            {SPORTS.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
        </label>
        <label className="text-[11px] font-semibold text-muted space-y-1">
          <span>Minutes</span>
          <input className={inputCls} type="number" min={10} max={480} step={5} inputMode="numeric"
            value={minutes} onChange={(e) => setMinutes(e.target.value)} />
        </label>
      </div>
      <p className="text-[11px] text-muted">
        Moving onto a day that already has a session swaps the two. Changing the workout keeps the same effort (easy stays easy).
      </p>
      {error && <p className="text-[11px] text-[#f87171]">{error}</p>}
      <div className="flex flex-wrap gap-2">
        <button onClick={apply} disabled={saving}
          className="inline-flex items-center gap-1.5 bg-lime text-ink rounded-full px-4 py-2 text-[12px] font-semibold disabled:opacity-60">
          <Check className="size-3.5" /> Save
        </button>
        <button onClick={() => save({ skipped: true })} disabled={saving}
          className="rounded-full px-4 py-2 text-[12px] font-semibold border border-stroke text-fg hover:border-muted">
          Skip this session
        </button>
        <button onClick={onClose} className="inline-flex items-center gap-1 rounded-full px-3 py-2 text-[12px] font-semibold text-muted hover:text-fg">
          <X className="size-3.5" /> Cancel
        </button>
      </div>
    </div>
  );
}
