import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircle, CheckCircle2, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { authApi } from "@/lib/api";

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const [token, setToken] = useState(params.get("token") ?? "");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    if (newPassword.length < 8 || !/[A-Za-z]/.test(newPassword) || !/\d/.test(newPassword)) {
      setError("Password must be 8+ characters and include both a letter and a number.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await authApi.confirmPasswordReset(token.trim(), newPassword);
      setMessage(res.message);
      setNewPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password reset failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-md py-6">
      <Card elevated>
        <CardHeader className="space-y-2 text-center">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-violet/15 to-brand-blue/15 text-brand-violet">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="font-display text-2xl font-bold text-ink">Set a new password</h1>
          <p className="text-sm text-ink-muted">
            Completing this reset signs out all existing sessions for your security.
          </p>
        </CardHeader>
        <CardContent className="space-y-4">
          {message && (
            <div className="flex items-start gap-2.5 rounded-xl border border-status-ok/30 bg-status-ok/10 p-3 text-sm text-ink">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-ok" />
              <span>{message}</span>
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

          <form onSubmit={handleSubmit} className="space-y-4">
            <Input
              id="reset-token"
              label="Reset token"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Paste single-use token"
              required
            />
            <Input
              id="reset-new-password"
              label="New password"
              type="password"
              autoComplete="new-password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="At least 8 characters"
              required
            />
            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "Updating…" : "Reset Password"}
            </Button>
          </form>

          <p className="text-center text-sm text-ink-muted">
            <Link to="/login" className="font-medium text-brand-violet hover:underline">
              Return to Sign In
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
