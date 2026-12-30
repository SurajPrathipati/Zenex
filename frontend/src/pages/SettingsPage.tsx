import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  Laptop,
  LogOut,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/features/auth/AuthContext";
import { apiRequest, authApi, type SessionItem } from "@/lib/api";

export function SettingsPage() {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();

  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [deactivatePassword, setDeactivatePassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadSessions = useCallback(async () => {
    try {
      const list = await authApi.listSessions();
      setSessions(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load active sessions.");
    }
  }, []);

  useEffect(() => {
    void loadSessions();
  }, [loadSessions]);

  if (!user) return null;

  async function handlePasswordChange(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    try {
      const res = await authApi.changePassword(currentPassword, newPassword);
      setMessage(res.message);
      setCurrentPassword("");
      setNewPassword("");
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change password.");
    }
  }

  async function handleRevoke(sessionId: string, isCurrent: boolean) {
    setError(null);
    setMessage(null);
    try {
      await authApi.revokeSession(sessionId);
      if (isCurrent) {
        setUser(null);
        navigate("/login");
        return;
      }
      setMessage("Session revoked.");
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to revoke session.");
    }
  }

  async function handleLogoutAll() {
    setError(null);
    try {
      await authApi.logoutAll();
      setUser(null);
      navigate("/login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to sign out all devices.");
    }
  }

  async function handleResendVerification() {
    if (!user) return;
    setError(null);
    setMessage(null);
    try {
      const res = await authApi.resendVerification(user.email);
      setMessage(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to resend email.");
    }
  }

  async function handleDeactivate(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await authApi.deactivateAccount(deactivatePassword);
      setUser(null);
      navigate("/login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Account deactivation failed.");
    }
  }

  async function handleExportData() {
    setError(null);
    setMessage(null);
    try {
      const data = await apiRequest<Record<string, unknown>>("/api/v1/users/me/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `zenex-data-${user?.username ?? "account"}.json`;
      a.click();
      URL.revokeObjectURL(url);
      setMessage("Personal data export downloaded.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Data export failed.");
    }
  }

  async function handlePermanentDelete() {
    setError(null);
    if (!deactivatePassword) {
      setError("Enter your password above to confirm permanent deletion.");
      return;
    }
    try {
      await apiRequest("/api/v1/users/me", {
        method: "DELETE",
        body: JSON.stringify({ password: deactivatePassword }),
      });
      setUser(null);
      navigate("/login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Permanent deletion failed.");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
          Account Settings
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          Manage security, password, email verification, and active device sessions.
        </p>
      </div>

      {message && (
        <div className="flex items-start gap-2.5 rounded-xl border border-status-ok/30 bg-status-ok/10 p-3.5 text-sm text-ink">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-ok" />
          <span>{message}</span>
        </div>
      )}
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-status-error/30 bg-status-error/10 p-3.5 text-sm text-ink"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-status-error" />
          <span>{error}</span>
        </div>
      )}

      {/* Account Status */}
      <Card>
        <CardHeader>
          <h2 className="font-display text-lg font-semibold">Email &amp; Account Status</h2>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1 text-sm">
            <p className="text-ink">
              Email: <span className="font-mono">{user.email}</span>
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={user.is_email_verified ? "ok" : "warn"}>
                {user.is_email_verified ? "Email Verified" : "Pending Verification"}
              </Badge>
              <Badge tone={user.status === "active" ? "ok" : "warn"}>{user.status}</Badge>
            </div>
          </div>

          {!user.is_email_verified && (
            <div className="flex gap-2">
              <Button variant="secondary" size="sm" onClick={() => void handleResendVerification()}>
                Resend Verification
              </Button>
              <Link to="/verify-email">
                <Button size="sm">Enter Token</Button>
              </Link>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Change Password */}
      <Card>
        <CardHeader>
          <h2 className="font-display text-lg font-semibold">Change Password</h2>
          <p className="text-sm text-ink-muted">
            Changing your password automatically signs out all other active sessions.
          </p>
        </CardHeader>
        <CardContent>
          <form onSubmit={handlePasswordChange} className="max-w-md space-y-4">
            <Input
              id="settings-current-pw"
              label="Current password"
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
            />
            <Input
              id="settings-new-pw"
              label="New password"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              hint="8+ characters with at least one letter and one number."
              required
            />
            <Button type="submit">Update Password</Button>
          </form>
        </CardContent>
      </Card>

      {/* Sessions */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-semibold">Active Sessions</h2>
            <p className="text-sm text-ink-muted">
              Rotating refresh token sessions bound to your account.
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={() => void handleLogoutAll()}>
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            Sign Out All Devices
          </Button>
        </CardHeader>
        <CardContent className="space-y-3">
          {sessions.length === 0 ? (
            <p className="text-sm text-ink-subtle">No active sessions found.</p>
          ) : (
            sessions.map((s) => (
              <div
                key={s.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-muted/50 p-3.5"
              >
                <div className="flex items-start gap-3">
                  <Laptop className="mt-0.5 h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                  <div className="space-y-0.5 text-xs">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-ink">
                        {s.user_agent || "Unknown device"}
                      </span>
                      {s.is_current && <Badge tone="brand">Current</Badge>}
                    </div>
                    <p className="text-ink-subtle">
                      IP: {s.ip_address ?? "—"} · Last used:{" "}
                      {new Date(s.last_used_at).toLocaleString()}
                    </p>
                  </div>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => void handleRevoke(s.id, s.is_current)}
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Revoke
                </Button>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Danger Zone */}
      <Card className="border-status-error/30">
        <CardHeader>
          <div className="flex items-center gap-2 text-status-error">
            <ShieldAlert className="h-5 w-5" aria-hidden="true" />
            <h2 className="font-display text-lg font-semibold">Danger Zone</h2>
          </div>
          <p className="text-sm text-ink-muted">
            Deactivating your account revokes all sessions and blocks sign-in.
          </p>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleDeactivate} className="max-w-md space-y-3">
            <Input
              id="deactivate-pw"
              label="Confirm with your password"
              type="password"
              value={deactivatePassword}
              onChange={(e) => setDeactivatePassword(e.target.value)}
              required
            />
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="secondary" onClick={() => void handleExportData()}>
                <Download className="h-4 w-4" aria-hidden="true" />
                Export My Data
              </Button>
              <Button type="submit" variant="secondary">
                Deactivate Account
              </Button>
              <Button type="button" variant="danger" onClick={() => void handlePermanentDelete()}>
                Permanently Delete
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
