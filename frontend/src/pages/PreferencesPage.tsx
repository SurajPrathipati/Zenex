import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Plus, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import {
  discoveryApi,
  type LearningGoal,
  type PeerPreferences,
  type Skill,
  type UserSkill,
} from "@/lib/discoveryApi";

const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const SLOTS = ["morning", "afternoon", "evening", "night"];

export function PreferencesPage() {
  const [catalog, setCatalog] = useState<Skill[]>([]);
  const [mySkills, setMySkills] = useState<UserSkill[]>([]);
  const [goals, setGoals] = useState<LearningGoal[]>([]);
  const [prefs, setPrefs] = useState<PeerPreferences>({
    mode: "both",
    session_format: "any",
    availability_days: [],
    availability_slots: [],
    timezone: "UTC",
    open_to_connections: true,
  });

  const [selectedSkillId, setSelectedSkillId] = useState("");
  const [selectedKind, setSelectedKind] = useState<"learn" | "teach" | "interest">("learn");
  const [selectedProf, setSelectedProf] = useState<"beginner" | "intermediate" | "advanced">(
    "intermediate",
  );
  const [goalTitle, setGoalTitle] = useState("");
  const [goalSkillId, setGoalSkillId] = useState("");

  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [skills, mine, goalList, prefData] = await Promise.all([
        discoveryApi.listSkills(),
        discoveryApi.getMySkills(),
        discoveryApi.listMyGoals(),
        discoveryApi.getPreferences(),
      ]);
      setCatalog(skills);
      setMySkills(mine);
      setGoals(goalList);
      setPrefs(prefData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load preferences.");
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleAddSkill() {
    if (!selectedSkillId) return;
    setMessage(null);
    setError(null);
    const next = [
      ...mySkills.map((s) => ({
        skill_id: s.skill_id,
        kind: s.kind,
        proficiency: s.proficiency,
      })),
      { skill_id: selectedSkillId, kind: selectedKind, proficiency: selectedProf },
    ];
    try {
      const updated = await discoveryApi.replaceMySkills(next);
      setMySkills(updated);
      setMessage("Skills updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update skills.");
    }
  }

  async function handleRemoveSkill(skillId: string, kind: string) {
    const next = mySkills
      .filter((s) => !(s.skill_id === skillId && s.kind === kind))
      .map((s) => ({ skill_id: s.skill_id, kind: s.kind, proficiency: s.proficiency }));
    try {
      const updated = await discoveryApi.replaceMySkills(next);
      setMySkills(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove skill.");
    }
  }

  async function handleAddGoal(event: FormEvent) {
    event.preventDefault();
    if (!goalTitle.trim()) return;
    setMessage(null);
    setError(null);
    try {
      await discoveryApi.createGoal({
        title: goalTitle.trim(),
        target_skill_id: goalSkillId || null,
      });
      setGoalTitle("");
      setGoalSkillId("");
      setMessage("Learning goal added.");
      setGoals(await discoveryApi.listMyGoals());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add goal.");
    }
  }

  async function handleDeleteGoal(goalId: string) {
    try {
      await discoveryApi.deleteGoal(goalId);
      setGoals((prev) => prev.filter((g) => g.id !== goalId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete goal.");
    }
  }

  async function handleSavePrefs(event: FormEvent) {
    event.preventDefault();
    setMessage(null);
    setError(null);
    try {
      const saved = await discoveryApi.updatePreferences(prefs);
      setPrefs(saved);
      setMessage("Availability & matching preferences saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save preferences.");
    }
  }

  function toggleItem(list: string[], value: string) {
    return list.includes(value) ? list.filter((i) => i !== value) : [...list, value];
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
          Learning Preferences
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          Set your skills, goals, and availability to power explainable peer matching.
        </p>
      </div>

      {message && (
        <div className="flex items-start gap-2.5 rounded-xl border border-status-ok/30 bg-status-ok/10 p-3 text-sm text-ink">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-ok" />
          <span>{message}</span>
        </div>
      )}
      {error && (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-status-error" />
          <span>{error}</span>
        </div>
      )}

      {/* Skills */}
      <Card>
        <CardHeader>
          <h2 className="font-display text-lg font-semibold">Skills &amp; Interests</h2>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-4">
            <select
              aria-label="Skill"
              value={selectedSkillId}
              onChange={(e) => setSelectedSkillId(e.target.value)}
              className="h-10 rounded-xl border border-line bg-surface px-3 text-sm text-ink"
            >
              <option value="">Choose skill…</option>
              {catalog.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Skill role"
              value={selectedKind}
              onChange={(e) => setSelectedKind(e.target.value as "learn" | "teach" | "interest")}
              className="h-10 rounded-xl border border-line bg-surface px-3 text-sm text-ink"
            >
              <option value="learn">Want to learn</option>
              <option value="teach">Can teach</option>
              <option value="interest">Interest</option>
            </select>
            <select
              aria-label="Proficiency"
              value={selectedProf}
              onChange={(e) =>
                setSelectedProf(e.target.value as "beginner" | "intermediate" | "advanced")
              }
              className="h-10 rounded-xl border border-line bg-surface px-3 text-sm text-ink"
            >
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
            <Button onClick={() => void handleAddSkill()}>
              <Plus className="h-4 w-4" />
              Add Skill
            </Button>
          </div>

          <div className="flex flex-wrap gap-2">
            {mySkills.length === 0 ? (
              <p className="text-sm text-ink-subtle">No skills added yet.</p>
            ) : (
              mySkills.map((s) => (
                <Badge
                  key={s.id}
                  tone={s.kind === "teach" ? "ok" : s.kind === "learn" ? "brand" : "neutral"}
                  className="gap-2 py-1"
                >
                  <span>
                    {s.kind}: {s.name} ({s.proficiency})
                  </span>
                  <button
                    type="button"
                    onClick={() => void handleRemoveSkill(s.skill_id, s.kind)}
                    aria-label={`Remove ${s.name}`}
                    className="hover:text-status-error"
                  >
                    ×
                  </button>
                </Badge>
              ))
            )}
          </div>
        </CardContent>
      </Card>

      {/* Goals */}
      <Card>
        <CardHeader>
          <h2 className="font-display text-lg font-semibold">Learning Goals</h2>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleAddGoal} className="grid gap-3 sm:grid-cols-3">
            <Input
              id="goal-title"
              placeholder="e.g., Crack Data Structures interviews"
              value={goalTitle}
              onChange={(e) => setGoalTitle(e.target.value)}
              required
            />
            <select
              aria-label="Target skill"
              value={goalSkillId}
              onChange={(e) => setGoalSkillId(e.target.value)}
              className="h-10 rounded-xl border border-line bg-surface px-3 text-sm text-ink"
            >
              <option value="">Linked skill (optional)</option>
              {catalog.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            <Button type="submit">Add Goal</Button>
          </form>

          <div className="space-y-2">
            {goals.map((g) => (
              <div
                key={g.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface-muted/50 px-3.5 py-2.5 text-sm"
              >
                <div>
                  <span className="font-medium text-ink">{g.title}</span>
                  {g.target_skill_name && (
                    <Badge tone="brand" className="ml-2">
                      {g.target_skill_name}
                    </Badge>
                  )}
                </div>
                <Button variant="ghost" size="sm" onClick={() => void handleDeleteGoal(g.id)}>
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Availability & Mode */}
      <Card>
        <CardHeader>
          <h2 className="font-display text-lg font-semibold">Availability &amp; Mode</h2>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSavePrefs} className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="pref-mode" className="block text-sm font-medium text-ink">
                  Peer mode
                </label>
                <select
                  id="pref-mode"
                  value={prefs.mode}
                  onChange={(e) =>
                    setPrefs({ ...prefs, mode: e.target.value as PeerPreferences["mode"] })
                  }
                  className="h-10 w-full rounded-xl border border-line bg-surface px-3 text-sm text-ink"
                >
                  <option value="both">Learn &amp; Teach</option>
                  <option value="learn">Primarily Learn</option>
                  <option value="teach">Primarily Teach</option>
                </select>
              </div>
              <div className="space-y-1.5">
                <label htmlFor="pref-format" className="block text-sm font-medium text-ink">
                  Preferred session format
                </label>
                <select
                  id="pref-format"
                  value={prefs.session_format}
                  onChange={(e) =>
                    setPrefs({
                      ...prefs,
                      session_format: e.target.value as PeerPreferences["session_format"],
                    })
                  }
                  className="h-10 w-full rounded-xl border border-line bg-surface px-3 text-sm text-ink"
                >
                  <option value="any">Any format</option>
                  <option value="chat">Text chat</option>
                  <option value="voice">Voice</option>
                  <option value="video">Video</option>
                </select>
              </div>
            </div>

            <div className="space-y-2">
              <p className="text-sm font-medium text-ink">Available days</p>
              <div className="flex flex-wrap gap-2">
                {DAYS.map((d) => {
                  const active = prefs.availability_days.includes(d);
                  return (
                    <button
                      key={d}
                      type="button"
                      onClick={() =>
                        setPrefs({
                          ...prefs,
                          availability_days: toggleItem(prefs.availability_days, d),
                        })
                      }
                      className={`rounded-lg border px-3 py-1.5 text-xs font-medium uppercase transition-colors ${
                        active
                          ? "border-brand-violet bg-brand-violet text-white"
                          : "border-line bg-surface text-ink-muted hover:text-ink"
                      }`}
                    >
                      {d}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-2">
              <p className="text-sm font-medium text-ink">Preferred time slots</p>
              <div className="flex flex-wrap gap-2">
                {SLOTS.map((slot) => {
                  const active = prefs.availability_slots.includes(slot);
                  return (
                    <button
                      key={slot}
                      type="button"
                      onClick={() =>
                        setPrefs({
                          ...prefs,
                          availability_slots: toggleItem(prefs.availability_slots, slot),
                        })
                      }
                      className={`rounded-lg border px-3 py-1.5 text-xs font-medium capitalize transition-colors ${
                        active
                          ? "border-brand-blue bg-brand-blue text-white"
                          : "border-line bg-surface text-ink-muted hover:text-ink"
                      }`}
                    >
                      {slot}
                    </button>
                  );
                })}
              </div>
            </div>

            <label className="flex items-center gap-3 text-sm text-ink">
              <input
                type="checkbox"
                checked={prefs.open_to_connections}
                onChange={(e) => setPrefs({ ...prefs, open_to_connections: e.target.checked })}
                className="h-4 w-4 rounded border-line text-brand-violet"
              />
              <span>Open to new peer connection requests</span>
            </label>

            <Button type="submit">Save Preferences</Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
