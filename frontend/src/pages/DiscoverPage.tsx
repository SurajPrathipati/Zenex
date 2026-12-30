import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  AlertCircle,
  Ban,
  CheckCircle2,
  Flag,
  Search,
  Sparkles,
  User as UserIcon,
  UserPlus,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { discoveryApi, type PeerCard, type Skill } from "@/lib/discoveryApi";

const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

export function DiscoverPage() {
  const [tab, setTab] = useState<"recommended" | "search">("recommended");
  const [skillsCatalog, setSkillsCatalog] = useState<Skill[]>([]);

  const [q, setQ] = useState("");
  const [skillFilter, setSkillFilter] = useState("");
  const [kindFilter, setKindFilter] = useState("");
  const [goalFilter, setGoalFilter] = useState("");
  const [branchFilter, setBranchFilter] = useState("");
  const [modeFilter, setModeFilter] = useState("");
  const [dayFilter, setDayFilter] = useState("");

  const [peers, setPeers] = useState<PeerCard[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  useEffect(() => {
    discoveryApi
      .listSkills()
      .then(setSkillsCatalog)
      .catch(() => setSkillsCatalog([]));
  }, []);

  const loadPeers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data =
        tab === "recommended"
          ? await discoveryApi.getRecommendations(page, 12)
          : await discoveryApi.searchPeers({
              q,
              skill: skillFilter,
              kind: kindFilter,
              goal: goalFilter,
              branch: branchFilter,
              mode: modeFilter,
              availability_day: dayFilter,
              page,
              page_size: 12,
            });
      setPeers(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load peers.");
    } finally {
      setLoading(false);
    }
  }, [tab, page, q, skillFilter, kindFilter, goalFilter, branchFilter, modeFilter, dayFilter]);

  useEffect(() => {
    void loadPeers();
  }, [loadPeers]);

  async function handleConnect(peer: PeerCard) {
    setFeedback(null);
    setError(null);
    try {
      await discoveryApi.sendConnectionRequest(
        peer.user_id,
        `Hi ${peer.display_name}, let's learn together on Zenex!`,
      );
      setFeedback(`Connection request sent to ${peer.display_name}.`);
      await loadPeers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send request.");
    }
  }

  async function handleDismiss(peer: PeerCard) {
    setFeedback(null);
    setError(null);
    try {
      await discoveryApi.recordInteraction(
        peer.user_id,
        "dismiss",
        peer.compatibility?.total_score,
      );
      setFeedback(`Dismissed ${peer.display_name} from recommendations.`);
      await loadPeers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not dismiss recommendation.");
    }
  }

  async function handleBlock(peer: PeerCard) {
    setFeedback(null);
    setError(null);
    try {
      await discoveryApi.blockUser(peer.user_id, "Blocked from discovery");
      setFeedback(`Blocked ${peer.display_name}.`);
      await loadPeers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not block user.");
    }
  }

  async function handleReport(peer: PeerCard) {
    setFeedback(null);
    setError(null);
    try {
      await discoveryApi.reportUser(peer.user_id, "inappropriate_behavior", "Reported from discovery");
      setFeedback(`Submitted a report for ${peer.display_name}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit report.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Discover Peers
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Match with learners and mentors using explainable compatibility scoring.
          </p>
        </div>

        <Link to="/preferences">
          <Button variant="secondary" size="sm">
            Tune My Skills &amp; Availability
          </Button>
        </Link>
      </div>

      {/* Tabs */}
      <div className="inline-flex rounded-xl border border-line bg-surface p-1">
        <button
          type="button"
          onClick={() => {
            setTab("recommended");
            setPage(1);
          }}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-colors ${
            tab === "recommended"
              ? "bg-gradient-to-r from-brand-violet to-brand-blue text-white"
              : "text-ink-muted hover:text-ink"
          }`}
        >
          <Sparkles className="h-3.5 w-3.5" />
          Recommended
        </button>
        <button
          type="button"
          onClick={() => {
            setTab("search");
            setPage(1);
          }}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-colors ${
            tab === "search"
              ? "bg-gradient-to-r from-brand-violet to-brand-blue text-white"
              : "text-ink-muted hover:text-ink"
          }`}
        >
          <Search className="h-3.5 w-3.5" />
          Search &amp; Filter
        </button>
      </div>

      {/* Filters */}
      {tab === "search" && (
        <Card>
          <CardContent className="grid gap-3 pt-6 sm:grid-cols-2 lg:grid-cols-4">
            <Input
              id="discover-q"
              label="Search"
              placeholder="Name, username, bio…"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setPage(1);
              }}
            />
            <div className="space-y-1.5">
              <label htmlFor="discover-skill" className="block text-sm font-medium text-ink">
                Skill
              </label>
              <select
                id="discover-skill"
                value={skillFilter}
                onChange={(e) => {
                  setSkillFilter(e.target.value);
                  setPage(1);
                }}
                className="h-10 w-full rounded-xl border border-line bg-surface px-3 text-sm text-ink focus:border-brand-violet focus:outline-none"
              >
                <option value="">All skills</option>
                {skillsCatalog.map((s) => (
                  <option key={s.id} value={s.slug}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1.5">
              <label htmlFor="discover-kind" className="block text-sm font-medium text-ink">
                Skill Role
              </label>
              <select
                id="discover-kind"
                value={kindFilter}
                onChange={(e) => {
                  setKindFilter(e.target.value);
                  setPage(1);
                }}
                className="h-10 w-full rounded-xl border border-line bg-surface px-3 text-sm text-ink focus:border-brand-violet focus:outline-none"
              >
                <option value="">Any role</option>
                <option value="teach">Can teach</option>
                <option value="learn">Wants to learn</option>
                <option value="interest">Interest</option>
              </select>
            </div>
            <Input
              id="discover-goal"
              label="Learning goal"
              placeholder="e.g., DSA, UPSC"
              value={goalFilter}
              onChange={(e) => {
                setGoalFilter(e.target.value);
                setPage(1);
              }}
            />
            <Input
              id="discover-branch"
              label="Branch"
              placeholder="e.g., CSE, ECE"
              value={branchFilter}
              onChange={(e) => {
                setBranchFilter(e.target.value);
                setPage(1);
              }}
            />
            <div className="space-y-1.5">
              <label htmlFor="discover-mode" className="block text-sm font-medium text-ink">
                Preference
              </label>
              <select
                id="discover-mode"
                value={modeFilter}
                onChange={(e) => {
                  setModeFilter(e.target.value);
                  setPage(1);
                }}
                className="h-10 w-full rounded-xl border border-line bg-surface px-3 text-sm text-ink focus:border-brand-violet focus:outline-none"
              >
                <option value="">Any</option>
                <option value="teach">Teaching</option>
                <option value="learn">Learning</option>
                <option value="both">Both</option>
              </select>
            </div>
            <div className="space-y-1.5">
              <label htmlFor="discover-day" className="block text-sm font-medium text-ink">
                Available day
              </label>
              <select
                id="discover-day"
                value={dayFilter}
                onChange={(e) => {
                  setDayFilter(e.target.value);
                  setPage(1);
                }}
                className="h-10 w-full rounded-xl border border-line bg-surface px-3 text-sm text-ink focus:border-brand-violet focus:outline-none"
              >
                <option value="">Any day</option>
                {DAYS.map((d) => (
                  <option key={d} value={d}>
                    {d.toUpperCase()}
                  </option>
                ))}
              </select>
            </div>
          </CardContent>
        </Card>
      )}

      {feedback && (
        <div className="flex items-start gap-2.5 rounded-xl border border-status-ok/30 bg-status-ok/10 p-3 text-sm text-ink">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-ok" />
          <span>{feedback}</span>
        </div>
      )}
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-status-error" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="flex min-h-[30vh] items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-line border-t-brand-violet" />
        </div>
      ) : peers.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <p className="font-display text-lg font-semibold text-ink">No peers found</p>
            <p className="mt-1 text-sm text-ink-muted">
              Try adjusting your filters or adding skills and goals in{" "}
              <Link to="/preferences" className="text-brand-violet hover:underline">
                Preferences
              </Link>
              .
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {peers.map((peer, idx) => {
            const compat = peer.compatibility;
            const isExpanded = expandedId === peer.user_id;
            return (
              <motion.div
                key={peer.user_id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.03, duration: 0.2 }}
              >
                <Card className="flex h-full flex-col">
                  <CardHeader className="flex flex-row items-start justify-between gap-3 pb-2">
                    <div className="flex items-center gap-3">
                      <div className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-line bg-surface-muted">
                        {peer.avatar_url ? (
                          <img
                            src={peer.avatar_url}
                            alt={peer.display_name}
                            className="h-full w-full object-cover"
                          />
                        ) : (
                          <UserIcon className="h-5 w-5 text-ink-subtle" />
                        )}
                      </div>
                      <div>
                        <Link
                          to={`/u/${peer.username}`}
                          className="font-display text-base font-bold text-ink hover:text-brand-violet"
                        >
                          {peer.display_name}
                        </Link>
                        <p className="font-mono text-xs text-ink-subtle">
                          @{peer.username}
                          {peer.branch ? ` · ${peer.branch}` : ""}
                        </p>
                      </div>
                    </div>

                    {compat && (
                      <button
                        type="button"
                        onClick={() => setExpandedId(isExpanded ? null : peer.user_id)}
                        className="rounded-xl border border-brand-violet/25 bg-brand-violet/10 px-2.5 py-1 text-right transition-colors hover:bg-brand-violet/15"
                        title="Toggle compatibility breakdown"
                      >
                        <span className="block font-display text-sm font-bold text-brand-violet">
                          {Math.round(compat.total_score)}%
                        </span>
                        <span className="block text-[10px] font-medium text-ink-subtle">
                          match
                        </span>
                      </button>
                    )}
                  </CardHeader>

                  <CardContent className="flex flex-1 flex-col justify-between gap-4">
                    <div className="space-y-3">
                      {peer.bio && (
                        <p className="line-clamp-2 text-sm text-ink-muted">{peer.bio}</p>
                      )}

                      {compat && compat.reasons.length > 0 && (
                        <ul className="space-y-1 rounded-xl border border-line bg-surface-muted/50 p-3 text-xs text-ink-muted">
                          {compat.reasons.slice(0, isExpanded ? 6 : 2).map((reason) => (
                            <li key={reason} className="flex items-start gap-1.5">
                              <Sparkles className="mt-0.5 h-3 w-3 shrink-0 text-brand-violet" />
                              <span>{reason}</span>
                            </li>
                          ))}
                          {isExpanded && (
                            <li className="mt-2 grid grid-cols-2 gap-1 border-t border-line pt-2 font-mono text-[11px]">
                              <span>Teach/Learn: {compat.teach_learn_score}</span>
                              <span>Shared Skills: {compat.shared_skills_score}</span>
                              <span>Goals: {compat.goals_score}</span>
                              <span>Availability: {compat.availability_score}</span>
                              <span>Branch: {compat.branch_score}</span>
                            </li>
                          )}
                        </ul>
                      )}

                      <div className="flex flex-wrap gap-1.5">
                        {peer.skills.slice(0, 6).map((s) => (
                          <Badge
                            key={s.id}
                            tone={
                              s.kind === "teach"
                                ? "ok"
                                : s.kind === "learn"
                                  ? "brand"
                                  : "neutral"
                            }
                          >
                            {s.kind}: {s.name}
                          </Badge>
                        ))}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3">
                      <div className="flex flex-wrap gap-2">
                        {peer.connection_status === "none" && (
                          <Button size="sm" onClick={() => void handleConnect(peer)}>
                            <UserPlus className="h-3.5 w-3.5" />
                            Connect
                          </Button>
                        )}
                        {peer.connection_status === "outgoing_pending" && (
                          <Badge tone="warn">Request Sent</Badge>
                        )}
                        {peer.connection_status === "incoming_pending" && (
                          <Link to="/connections">
                            <Badge tone="brand">Respond to Request</Badge>
                          </Link>
                        )}
                        {peer.connection_status === "connected" && (
                          <Badge tone="ok">Connected</Badge>
                        )}
                        {tab === "recommended" && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => void handleDismiss(peer)}
                            title="Dismiss recommendation"
                          >
                            <X className="h-3.5 w-3.5" />
                            Dismiss
                          </Button>
                        )}
                      </div>

                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => void handleBlock(peer)}
                          title="Block user"
                          aria-label={`Block ${peer.display_name}`}
                          className="rounded-lg p-1.5 text-ink-subtle hover:bg-surface-muted hover:text-status-error"
                        >
                          <Ban className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleReport(peer)}
                          title="Report user"
                          aria-label={`Report ${peer.display_name}`}
                          className="rounded-lg p-1.5 text-ink-subtle hover:bg-surface-muted hover:text-status-warn"
                        >
                          <Flag className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              </motion.div>
            );
          })}
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between pt-2 text-xs text-ink-muted">
          <span>
            Page {page} of {totalPages} ({total} peers)
          </span>
          <div className="flex gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
            >
              Previous
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
