import { useCallback, useEffect, useState } from "react";
import { Award, Flame, Shield, Trophy, Zap } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { apiRequest } from "@/lib/api";

interface Overview {
  level: {
    total_xp: number;
    level: number;
    xp_into_level: number;
    xp_needed_for_next: number;
  };
  streaks: { current_streak: number; longest_streak: number; active_days_total: number };
  achievements: Array<{
    id: string;
    code: string;
    title: string;
    description: string;
    xp_reward: number;
    unlocked: boolean;
  }>;
  skill_badges: Array<{ id: string; skill_name: string; tier: string; minutes_earned: number }>;
  recent_xp: Array<{ id: string; amount: number; reason: string; created_at: string }>;
}

interface LeaderboardEntry {
  rank: number;
  username: string;
  display_name: string;
  branch: string | null;
  weekly_xp: number;
  is_me: boolean;
}

interface ChallengeItem {
  id: string;
  title: string;
  description: string;
  metric: string;
  target_value: number;
  xp_reward: number;
  joined: boolean;
  progress_value: number;
  completed_at: string | null;
}

export function GamificationPage() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [board, setBoard] = useState<LeaderboardEntry[]>([]);
  const [challenges, setChallenges] = useState<ChallengeItem[]>([]);

  const loadAll = useCallback(async () => {
    const [ov, lb, ch] = await Promise.all([
      apiRequest<Overview>("/api/v1/gamification/overview"),
      apiRequest<{ entries: LeaderboardEntry[] }>("/api/v1/gamification/leaderboard"),
      apiRequest<ChallengeItem[]>("/api/v1/gamification/challenges"),
    ]);
    setOverview(ov);
    setBoard(lb.entries);
    setChallenges(ch);
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const xpPct = overview
    ? Math.min(100, Math.round((overview.level.xp_into_level / overview.level.xp_needed_for_next) * 100))
    : 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
          XP, Streaks &amp; Achievements
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          Earned strictly from verified learning actions. Leaderboards honor your profile activity privacy setting.
        </p>
      </div>

      {overview && (
        <div className="grid gap-4 md:grid-cols-3">
          <Card elevated className="md:col-span-2">
            <CardContent className="space-y-3 pt-6">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <Zap className="h-6 w-6 text-brand-violet" />
                  <div>
                    <p className="font-display text-2xl font-bold text-ink">Level {overview.level.level}</p>
                    <p className="text-xs text-ink-subtle">{overview.level.total_xp} Total XP</p>
                  </div>
                </div>
                <Badge tone="brand">{xpPct}% to next level</Badge>
              </div>
              <div className="h-3 w-full overflow-hidden rounded-full bg-surface-muted">
                <div style={{ width: `${xpPct}%` }} className="h-full bg-gradient-to-r from-brand-violet to-brand-blue transition-all" />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="flex items-center gap-4 pt-6">
              <Flame className="h-10 w-10 text-status-warn" />
              <div>
                <p className="font-display text-2xl font-bold text-ink">{overview.streaks.current_streak} Days</p>
                <p className="text-xs text-ink-subtle">Longest streak: {overview.streaks.longest_streak} days</p>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Challenges */}
      <Card>
        <CardHeader><h2 className="font-display text-lg font-semibold">Learning Challenges</h2></CardHeader>
        <CardContent className="grid gap-3 md:grid-cols-3">
          {challenges.map((ch) => {
            const pct = Math.min(100, Math.round((ch.progress_value / Math.max(1, ch.target_value)) * 100));
            return (
              <div key={ch.id} className="flex flex-col justify-between gap-3 rounded-xl border border-line bg-surface-muted/50 p-4">
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-display text-sm font-bold text-ink">{ch.title}</span>
                    <Badge tone="brand">+{ch.xp_reward} XP</Badge>
                  </div>
                  <p className="text-xs text-ink-muted">{ch.description}</p>
                </div>
                {ch.joined ? (
                  <div className="space-y-1.5">
                    <div className="h-2 overflow-hidden rounded-full bg-surface">
                      <div style={{ width: `${pct}%` }} className="h-full bg-status-ok" />
                    </div>
                    <p className="text-xs text-ink-subtle">
                      {ch.completed_at ? "Completed!" : `${ch.progress_value} / ${ch.target_value} ${ch.metric}`}
                    </p>
                  </div>
                ) : (
                  <Button
                    size="sm"
                    onClick={() => void apiRequest(`/api/v1/gamification/challenges/${ch.id}/join`, { method: "POST" }).then(loadAll)}
                  >
                    Join Challenge
                  </Button>
                )}
              </div>
            );
          })}
        </CardContent>
      </Card>

      {/* Achievements & Leaderboard */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center gap-2">
            <Award className="h-4.5 w-4.5 text-brand-violet" />
            <h2 className="font-display text-lg font-semibold">Achievements</h2>
          </CardHeader>
          <CardContent className="grid gap-2 sm:grid-cols-2">
            {overview?.achievements.map((a) => (
              <div
                key={a.id}
                className={`rounded-xl border p-3 text-xs ${
                  a.unlocked ? "border-brand-violet/30 bg-brand-violet/10" : "border-line bg-surface-muted/40 opacity-70"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-ink">{a.title}</span>
                  <Badge tone={a.unlocked ? "ok" : "neutral"}>+{a.xp_reward}</Badge>
                </div>
                <p className="mt-1 text-ink-muted">{a.description}</p>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center gap-2">
            <Trophy className="h-4.5 w-4.5 text-status-warn" />
            <h2 className="font-display text-lg font-semibold">Weekly Leaderboard</h2>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {board.length === 0 ? (
              <p className="text-ink-subtle">No XP recorded in the last 7 days yet.</p>
            ) : (
              board.map((row) => (
                <div
                  key={row.username}
                  className={`flex items-center justify-between rounded-xl border px-3 py-2 ${
                    row.is_me ? "border-brand-violet/30 bg-brand-violet/10" : "border-line bg-surface-muted/40"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <span className="w-5 font-mono text-xs font-bold text-ink-subtle">#{row.rank}</span>
                    <div>
                      <p className="font-medium text-ink">{row.display_name}</p>
                      <p className="font-mono text-[11px] text-ink-subtle">@{row.username}</p>
                    </div>
                  </div>
                  <Badge tone="brand">{row.weekly_xp} XP</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Skill Badges */}
      <Card>
        <CardHeader className="flex flex-row items-center gap-2">
          <Shield className="h-4.5 w-4.5 text-brand-blue" />
          <h2 className="font-display text-lg font-semibold">Skill Badges</h2>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {!overview || overview.skill_badges.length === 0 ? (
            <p className="text-sm text-ink-subtle">Log 60+ minutes on any skill to earn its Bronze badge.</p>
          ) : (
            overview.skill_badges.map((b) => (
              <Badge key={b.id} tone={b.tier === "gold" ? "warn" : b.tier === "silver" ? "brand" : "neutral"}>
                {b.skill_name} · {b.tier} ({b.minutes_earned}m)
              </Badge>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
