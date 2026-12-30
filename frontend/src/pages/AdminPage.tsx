import { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, FileText, ShieldAlert, Users } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/features/auth/AuthContext";
import { apiRequest } from "@/lib/api";

interface AdminStats {
  users: { total: number; active: number; pending_verification: number; suspended: number; deactivated: number; verified: number };
  collaboration: { connections: number; conversations: number; messages: number; study_rooms: number; communities: number; community_posts: number; workspaces: number };
  learning: { study_activities: number; total_study_minutes: number; ai_jobs_total: number; ai_jobs_failed: number };
  moderation: { open_user_reports: number; open_community_reports: number };
}

interface AdminUserRow {
  id: string;
  email: string;
  username: string;
  display_name: string;
  role: string;
  status: string;
  is_email_verified: boolean;
}

interface UserReportRow {
  id: string;
  reporter_username: string;
  reported_username: string;
  reason: string;
  status: string;
}

interface CommReportRow {
  id: string;
  community_name: string;
  target_type: string;
  reason: string;
  status: string;
}

interface AuditLogRow {
  id: string;
  event: string;
  ip_address: string | null;
  created_at: string;
}

export function AdminPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<"overview" | "users" | "moderation" | "audit">("overview");
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [userQuery, setUserQuery] = useState("");
  const [userReports, setUserReports] = useState<UserReportRow[]>([]);
  const [commReports, setCommReports] = useState<CommReportRow[]>([]);
  const [logs, setLogs] = useState<AuditLogRow[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setError(null);
    try {
      const [st, us, ur, cr, al] = await Promise.all([
        apiRequest<AdminStats>("/api/v1/admin/stats"),
        apiRequest<{ items: AdminUserRow[] }>(`/api/v1/admin/users?q=${encodeURIComponent(userQuery)}`),
        apiRequest<UserReportRow[]>("/api/v1/admin/reports/users"),
        apiRequest<CommReportRow[]>("/api/v1/admin/reports/communities"),
        apiRequest<{ items: AuditLogRow[] }>("/api/v1/admin/audit-logs"),
      ]);
      setStats(st);
      setUsers(us.items);
      setUserReports(ur);
      setCommReports(cr);
      setLogs(al.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Admin access required.");
    }
  }, [userQuery]);

  useEffect(() => {
    if (user?.role === "admin") {
      void loadAll();
    }
  }, [user, loadAll]);

  if (user?.role !== "admin") {
    return (
      <Card className="mx-auto max-w-lg">
        <CardContent className="flex items-start gap-3 pt-6 text-sm text-ink">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-status-error" />
          <div>
            <p className="font-semibold">Administrator Access Required</p>
            <p className="mt-1 text-ink-muted">This console is restricted to accounts with the <code className="font-mono">admin</code> role.</p>
          </div>
        </CardContent>
      </Card>
    );
  }

  async function updateUserStatus(userId: string, status: "active" | "suspended") {
    setNotice(null);
    try {
      await apiRequest(`/api/v1/admin/users/${userId}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      setNotice(`Updated user status to ${status}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed.");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
          Administration Console
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          Live platform metrics, user management, moderation queues, and security audit logs.
        </p>
      </div>

      {notice && (
        <div className="flex items-center gap-2 rounded-xl border border-status-ok/30 bg-status-ok/10 p-3 text-sm text-ink">
          <CheckCircle2 className="h-4 w-4 text-status-ok" /> {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="flex items-center gap-2 rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink">
          <AlertCircle className="h-4 w-4 text-status-error" /> {error}
        </div>
      )}

      <div className="inline-flex flex-wrap rounded-xl border border-line bg-surface p-1">
        {(["overview", "users", "moderation", "audit"] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`rounded-lg px-3.5 py-1.5 text-xs font-medium capitalize transition-colors ${
              tab === t ? "bg-brand-violet text-white" : "text-ink-muted hover:text-ink"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "overview" && stats && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card><CardContent className="pt-6"><p className="text-xs text-ink-subtle">Total Users</p><p className="mt-1 font-display text-2xl font-bold">{stats.users.total}</p><p className="text-xs text-ink-muted">{stats.users.verified} verified · {stats.users.suspended} suspended</p></CardContent></Card>
          <Card><CardContent className="pt-6"><p className="text-xs text-ink-subtle">Messages Sent</p><p className="mt-1 font-display text-2xl font-bold">{stats.collaboration.messages}</p><p className="text-xs text-ink-muted">{stats.collaboration.connections} connections</p></CardContent></Card>
          <Card><CardContent className="pt-6"><p className="text-xs text-ink-subtle">Study Minutes Logged</p><p className="mt-1 font-display text-2xl font-bold">{stats.learning.total_study_minutes}</p><p className="text-xs text-ink-muted">{stats.learning.study_activities} sessions · {stats.collaboration.study_rooms} rooms</p></CardContent></Card>
          <Card><CardContent className="pt-6"><p className="text-xs text-ink-subtle">Open Reports</p><p className="mt-1 font-display text-2xl font-bold">{stats.moderation.open_user_reports + stats.moderation.open_community_reports}</p><p className="text-xs text-ink-muted">{stats.moderation.open_user_reports} users · {stats.moderation.open_community_reports} community</p></CardContent></Card>
        </div>
      )}

      {tab === "users" && (
        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2"><Users className="h-4.5 w-4.5 text-brand-violet" /><h2 className="font-display text-lg font-semibold">Users</h2></div>
            <div className="w-64"><Input id="admin-user-q" placeholder="Search email or username…" value={userQuery} onChange={(e) => setUserQuery(e.target.value)} /></div>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {users.map((u) => (
              <div key={u.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-muted/40 p-3">
                <div>
                  <p className="font-semibold text-ink">{u.display_name} <span className="font-mono text-ink-subtle">(@{u.username})</span></p>
                  <p className="text-ink-muted">{u.email}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone="brand">{u.role}</Badge>
                  <Badge tone={u.status === "active" ? "ok" : u.status === "suspended" ? "error" : "warn"}>{u.status}</Badge>
                  {u.id !== user.id && u.status !== "suspended" && (
                    <Button size="sm" variant="danger" onClick={() => void updateUserStatus(u.id, "suspended")}>Suspend</Button>
                  )}
                  {u.status === "suspended" && (
                    <Button size="sm" variant="secondary" onClick={() => void updateUserStatus(u.id, "active")}>Reinstate</Button>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {tab === "moderation" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader><h2 className="font-display text-lg font-semibold">User Reports</h2></CardHeader>
            <CardContent className="space-y-2 text-xs">
              {userReports.length === 0 ? <p className="text-ink-subtle">No user reports.</p> : userReports.map((r) => (
                <div key={r.id} className="flex items-center justify-between gap-2 rounded-xl border border-line bg-surface-muted/40 p-3">
                  <div><p className="font-semibold text-ink">@{r.reported_username}</p><p className="text-ink-muted">{r.reason} (by @{r.reporter_username})</p></div>
                  <div className="flex items-center gap-2">
                    <Badge tone={r.status === "resolved" ? "ok" : "warn"}>{r.status}</Badge>
                    {r.status === "open" && (
                      <Button size="sm" variant="secondary" onClick={() => void apiRequest(`/api/v1/admin/reports/users/${r.id}`, { method: "PATCH", body: JSON.stringify({ status: "resolved" }) }).then(loadAll)}>Resolve</Button>
                    )}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><h2 className="font-display text-lg font-semibold">Community Reports</h2></CardHeader>
            <CardContent className="space-y-2 text-xs">
              {commReports.length === 0 ? <p className="text-ink-subtle">No community reports.</p> : commReports.map((r) => (
                <div key={r.id} className="flex items-center justify-between gap-2 rounded-xl border border-line bg-surface-muted/40 p-3">
                  <div><p className="font-semibold text-ink">{r.community_name} · {r.target_type}</p><p className="text-ink-muted">{r.reason}</p></div>
                  <div className="flex items-center gap-2">
                    <Badge tone={r.status === "resolved" ? "ok" : "warn"}>{r.status}</Badge>
                    {r.status === "open" && (
                      <Button size="sm" variant="secondary" onClick={() => void apiRequest(`/api/v1/admin/reports/communities/${r.id}`, { method: "PATCH", body: JSON.stringify({ status: "resolved" }) }).then(loadAll)}>Resolve</Button>
                    )}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "audit" && (
        <Card>
          <CardHeader className="flex flex-row items-center gap-2">
            <FileText className="h-4.5 w-4.5 text-brand-blue" />
            <h2 className="font-display text-lg font-semibold">Security &amp; Audit Logs</h2>
          </CardHeader>
          <CardContent className="space-y-1.5 font-mono text-xs">
            {logs.map((l) => (
              <div key={l.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-surface-muted/40 px-3 py-2">
                <span className="font-semibold text-ink">{l.event}</span>
                <span className="text-ink-subtle">{l.ip_address ?? "—"} · {new Date(l.created_at).toLocaleString()}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
