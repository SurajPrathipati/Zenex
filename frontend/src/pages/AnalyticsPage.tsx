import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertCircle, BarChart3, CheckCircle2, Clock, Plus, Target, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { apiRequest } from "@/lib/api";
import { discoveryApi, type Skill } from "@/lib/discoveryApi";

interface SummaryData {
  totals: {
    study_minutes_logged: number;
    room_attendance_minutes: number;
    sessions_count: number;
    weekly_minutes: number;
    monthly_minutes: number;
    active_goals: number;
    completed_goals: number;
    active_paths: number;
    completed_paths: number;
  };
  streaks: { current_streak: number; longest_streak: number; active_days_total: number };
  weekly_series: Array<{ date: string; minutes: number }>;
  monthly_series: Array<{ date: string; minutes: number }>;
  skill_breakdown: Array<{ skill_id: string; skill_name: string; minutes: number; sessions: number }>;
}

interface GoalItem {
  id: string;
  title: string;
  status: string;
  progress_pct: number;
  target_minutes: number;
  logged_minutes: number;
  target_skill_name: string | null;
}

interface LearningPath {
  id: string;
  title: string;
  status: string;
  progress_pct: number;
  completed_items: number;
  total_items: number;
  items: Array<{ id: string; title: string; item_type: string; is_completed: boolean; estimated_minutes: number }>;
}

interface ActivityItem {
  id: string;
  title: string;
  duration_minutes: number;
  source: string;
  skill_name: string | null;
  occurred_at: string;
}

interface RoomSessionItem {
  room_id: string;
  title: string;
  topic: string | null;
  role: string;
  joined_at: string;
  duration_minutes: number;
}

export function AnalyticsPage() {
  const [summary, setSummary] = useState<SummaryData | null>(null);
  const [goals, setGoals] = useState<GoalItem[]>([]);
  const [paths, setPaths] = useState<LearningPath[]>([]);
  const [activities, setActivities] = useState<ActivityItem[]>([]);
  const [roomHistory, setRoomHistory] = useState<RoomSessionItem[]>([]);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [range, setRange] = useState<"weekly" | "monthly">("weekly");

  const [actTitle, setActTitle] = useState("");
  const [actMinutes, setActMinutes] = useState(45);
  const [actSkill, setActSkill] = useState("");
  const [actGoal, setActGoal] = useState("");

  const [goalTitle, setGoalTitle] = useState("");
  const [goalTarget, setGoalTarget] = useState(300);
  const [goalSkill, setGoalSkill] = useState("");

  const [pathTitle, setPathTitle] = useState("");
  const [pathStepsText, setPathStepsText] = useState("");

  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [s, g, p, a, rh, sk] = await Promise.all([
        apiRequest<SummaryData>("/api/v1/analytics/summary"),
        apiRequest<GoalItem[]>("/api/v1/analytics/goals"),
        apiRequest<LearningPath[]>("/api/v1/analytics/paths"),
        apiRequest<ActivityItem[]>("/api/v1/analytics/activities"),
        apiRequest<RoomSessionItem[]>("/api/v1/analytics/session-history"),
        discoveryApi.listSkills(),
      ]);
      setSummary(s);
      setGoals(g);
      setPaths(p);
      setActivities(a);
      setRoomHistory(rh);
      setSkills(sk);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load learning analytics.");
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleLogStudy(e: FormEvent) {
    e.preventDefault();
    setNotice(null);
    setError(null);
    try {
      const res = await apiRequest<{ xp_awarded: number; newly_unlocked_achievements: string[] }>(
        "/api/v1/analytics/activities",
        {
          method: "POST",
          body: JSON.stringify({
            title: actTitle.trim(),
            duration_minutes: Number(actMinutes),
            skill_id: actSkill || null,
            goal_id: actGoal || null,
          }),
        },
      );
      setActTitle("");
      const unlocked = res.newly_unlocked_achievements.length
        ? ` Unlocked: ${res.newly_unlocked_achievements.join(", ")}.`
        : "";
      setNotice(`Study session logged (+${res.xp_awarded} XP).${unlocked}`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not log study session.");
    }
  }

  async function handleCreateGoal(e: FormEvent) {
    e.preventDefault();
    setError(null);
    await apiRequest("/api/v1/analytics/goals", {
      method: "POST",
      body: JSON.stringify({
        title: goalTitle.trim(),
        target_minutes: Number(goalTarget),
        target_skill_id: goalSkill || null,
      }),
    });
    setGoalTitle("");
    await loadAll();
  }

  async function handleCreatePath(e: FormEvent) {
    e.preventDefault();
    const lines = pathStepsText
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean);
    await apiRequest("/api/v1/analytics/paths", {
      method: "POST",
      body: JSON.stringify({
        title: pathTitle.trim(),
        items: lines.map((title) => ({ title, item_type: "concept", estimated_minutes: 30 })),
      }),
    });
    setPathTitle("");
    setPathStepsText("");
    await loadAll();
  }

  const series = range === "weekly" ? summary?.weekly_series ?? [] : summary?.monthly_series ?? [];
  const maxMinutes = Math.max(10, ...series.map((d) => d.minutes));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
          Learning Analytics
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          All metrics are computed strictly from your persisted study sessions, goals, paths, and room attendance.
        </p>
      </div>

      {notice && (
        <div className="flex items-start gap-2 rounded-xl border border-status-ok/30 bg-status-ok/10 p-3 text-sm text-ink">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-ok" />
          <span>{notice}</span>
        </div>
      )}
      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-status-error" />
          <span>{error}</span>
        </div>
      )}

      {/* KPIs */}
      {summary && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Logged Study Time", value: `${summary.totals.study_minutes_logged} min`, sub: `${summary.totals.sessions_count} sessions` },
            { label: "Last 7 Days", value: `${summary.totals.weekly_minutes} min`, sub: `${summary.totals.monthly_minutes} min in 30d` },
            { label: "Current Streak", value: `${summary.streaks.current_streak}d`, sub: `Longest: ${summary.streaks.longest_streak}d` },
            { label: "Goals Completed", value: `${summary.totals.completed_goals}`, sub: `${summary.totals.active_goals} active` },
          ].map((kpi) => (
            <Card key={kpi.label}>
              <CardContent className="pt-6">
                <p className="text-xs font-medium text-ink-subtle">{kpi.label}</p>
                <p className="mt-1 font-display text-2xl font-bold text-ink">{kpi.value}</p>
                <p className="mt-0.5 text-xs text-ink-muted">{kpi.sub}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Study Activity Chart */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <BarChart3 className="h-4.5 w-4.5 text-brand-violet" />
            <h2 className="font-display text-lg font-semibold">Study Time Chart</h2>
          </div>
          <div className="inline-flex rounded-xl border border-line bg-surface-muted p-1">
            {(["weekly", "monthly"] as const).map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => setRange(r)}
                className={`rounded-lg px-3 py-1 text-xs font-medium capitalize transition-colors ${
                  range === r ? "bg-brand-violet text-white" : "text-ink-muted hover:text-ink"
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        </CardHeader>
        <CardContent>
          <div className="flex h-44 items-end gap-1.5 overflow-x-auto pb-2" aria-label={`${range} study minutes chart`}>
            {series.map((pt) => {
              const pct = Math.max(pt.minutes > 0 ? 6 : 2, (pt.minutes / maxMinutes) * 100);
              return (
                <div key={pt.date} className="flex min-w-[14px] flex-1 flex-col items-center gap-1" title={`${pt.date}: ${pt.minutes} min`}>
                  <div className="flex h-36 w-full items-end">
                    <div
                      style={{ height: `${pct}%` }}
                      className={`w-full rounded-t-md transition-all ${
                        pt.minutes > 0
                          ? "bg-gradient-to-t from-brand-violet to-brand-blue"
                          : "bg-surface-muted"
                      }`}
                    />
                  </div>
                  {range === "weekly" && (
                    <span className="font-mono text-[10px] text-ink-subtle">{pt.date.slice(5)}</span>
                  )}
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Log Study Session */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Clock className="h-4.5 w-4.5 text-brand-blue" />
            <h2 className="font-display text-lg font-semibold">Log Study Session</h2>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleLogStudy} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <Input id="act-title" placeholder="What did you study?" value={actTitle} onChange={(e) => setActTitle(e.target.value)} required />
            <Input id="act-min" type="number" min={1} max={720} value={actMinutes} onChange={(e) => setActMinutes(Number(e.target.value))} required />
            <select value={actSkill} onChange={(e) => setActSkill(e.target.value)} className="h-10 rounded-xl border border-line bg-surface px-3 text-sm text-ink">
              <option value="">Skill (optional)</option>
              {skills.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
            <select value={actGoal} onChange={(e) => setActGoal(e.target.value)} className="h-10 rounded-xl border border-line bg-surface px-3 text-sm text-ink">
              <option value="">Goal (optional)</option>
              {goals.map((g) => (
                <option key={g.id} value={g.id}>{g.title}</option>
              ))}
            </select>
            <Button type="submit"><Plus className="h-4 w-4" /> Log Time</Button>
          </form>
        </CardContent>
      </Card>

      {/* Goals & Skill Breakdown */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Target className="h-4.5 w-4.5 text-brand-violet" />
              <h2 className="font-display text-lg font-semibold">Learning Goals</h2>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={handleCreateGoal} className="grid gap-2 sm:grid-cols-[1fr_90px_auto]">
              <Input id="g-title" placeholder="Goal title" value={goalTitle} onChange={(e) => setGoalTitle(e.target.value)} required />
              <Input id="g-target" type="number" min={15} value={goalTarget} onChange={(e) => setGoalTarget(Number(e.target.value))} />
              <Button type="submit" size="sm">Add</Button>
            </form>
            <select value={goalSkill} onChange={(e) => setGoalSkill(e.target.value)} className="h-9 w-full rounded-xl border border-line bg-surface px-3 text-xs text-ink">
              <option value="">Link to skill (optional)</option>
              {skills.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
            <div className="space-y-2.5">
              {goals.length === 0 ? (
                <p className="text-sm text-ink-subtle">No goals yet.</p>
              ) : (
                goals.map((g) => (
                  <div key={g.id} className="space-y-1.5 rounded-xl border border-line bg-surface-muted/50 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium text-ink">{g.title}</span>
                      <div className="flex items-center gap-1.5">
                        <Badge tone={g.status === "completed" ? "ok" : "brand"}>{g.progress_pct}%</Badge>
                        {g.status !== "completed" && (
                          <button
                            type="button"
                            onClick={() => void apiRequest(`/api/v1/analytics/goals/${g.id}`, { method: "PATCH", body: JSON.stringify({ status: "completed" }) }).then(loadAll)}
                            className="text-xs text-status-ok hover:underline"
                          >
                            Done
                          </button>
                        )}
                      </div>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-surface">
                      <div style={{ width: `${g.progress_pct}%` }} className="h-full bg-gradient-to-r from-brand-violet to-brand-blue" />
                    </div>
                    <p className="text-[11px] text-ink-subtle">
                      {g.logged_minutes} / {g.target_minutes} min {g.target_skill_name ? `· ${g.target_skill_name}` : ""}
                    </p>
                  </div>
                ))
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <h2 className="font-display text-lg font-semibold">Skill Development</h2>
          </CardHeader>
          <CardContent className="space-y-3">
            {!summary || summary.skill_breakdown.length === 0 ? (
              <p className="text-sm text-ink-subtle">Log study sessions linked to skills to see your breakdown.</p>
            ) : (
              summary.skill_breakdown.map((sk) => {
                const top = summary.skill_breakdown[0]?.minutes || 1;
                return (
                  <div key={sk.skill_id} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="font-medium text-ink">{sk.skill_name}</span>
                      <span className="font-mono text-ink-muted">{sk.minutes}m · {sk.sessions} sess</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-surface-muted">
                      <div style={{ width: `${(sk.minutes / top) * 100}%` }} className="h-full bg-brand-blue" />
                    </div>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>
      </div>

      {/* Learning Paths */}
      <Card>
        <CardHeader>
          <h2 className="font-display text-lg font-semibold">Learning Paths</h2>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleCreatePath} className="space-y-2">
            <Input id="path-title" placeholder="Path title (e.g., Operating Systems Fundamentals)" value={pathTitle} onChange={(e) => setPathTitle(e.target.value)} required />
            <textarea
              rows={2}
              placeholder="One milestone per line…"
              value={pathStepsText}
              onChange={(e) => setPathStepsText(e.target.value)}
              className="w-full rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink"
            />
            <Button type="submit" size="sm">Create Path</Button>
          </form>

          <div className="grid gap-3 md:grid-cols-2">
            {paths.map((p) => (
              <div key={p.id} className="space-y-2 rounded-xl border border-line bg-surface-muted/40 p-4">
                <div className="flex items-center justify-between">
                  <span className="font-display text-sm font-bold text-ink">{p.title}</span>
                  <Badge tone={p.status === "completed" ? "ok" : "brand"}>{p.progress_pct}%</Badge>
                </div>
                <div className="space-y-1">
                  {p.items.map((item) => (
                    <label key={item.id} className="flex items-center gap-2 text-xs text-ink-muted">
                      <input
                        type="checkbox"
                        checked={item.is_completed}
                        onChange={() => void apiRequest(`/api/v1/analytics/paths/${p.id}/items/${item.id}/toggle`, { method: "POST" }).then(loadAll)}
                      />
                      <span className={item.is_completed ? "line-through opacity-60" : ""}>{item.title}</span>
                    </label>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* History */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><h2 className="font-display text-lg font-semibold">Study History</h2></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {activities.length === 0 ? (
              <p className="text-ink-subtle">No study sessions recorded yet.</p>
            ) : (
              activities.map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded-lg bg-surface-muted/50 px-3 py-2">
                  <div>
                    <p className="font-medium text-ink">{a.title}</p>
                    <p className="text-ink-subtle">{a.duration_minutes}m {a.skill_name ? `· ${a.skill_name}` : ""} · {new Date(a.occurred_at).toLocaleDateString()}</p>
                  </div>
                  <button
                    type="button"
                    aria-label={`Delete ${a.title}`}
                    onClick={() => void apiRequest(`/api/v1/analytics/activities/${a.id}`, { method: "DELETE" }).then(loadAll)}
                    className="text-ink-subtle hover:text-status-error"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><h2 className="font-display text-lg font-semibold">Study Room Attendance</h2></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {roomHistory.length === 0 ? (
              <p className="text-ink-subtle">No study room sessions attended yet.</p>
            ) : (
              roomHistory.map((rh) => (
                <div key={`${rh.room_id}-${rh.joined_at}`} className="flex items-center justify-between rounded-lg bg-surface-muted/50 px-3 py-2">
                  <div>
                    <p className="font-medium text-ink">{rh.title}</p>
                    <p className="text-ink-subtle">{rh.role} · {new Date(rh.joined_at).toLocaleDateString()}</p>
                  </div>
                  <Badge tone="neutral">{rh.duration_minutes}m</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
