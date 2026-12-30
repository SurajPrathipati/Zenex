import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircle, CheckCircle2, MailCheck } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { authApi } from "@/lib/api";
import { useAuth } from "@/features/auth/AuthContext";

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const { setUser } = useAuth();
  const initialToken = params.get("token") ?? "";

  const [token, setToken] = useState(initialToken);
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submitToken(rawToken: string) {
    setError(null);
    setStatus(null);
    setSubmitting(true);
    try {
      const verifiedUser = await authApi.verifyEmail(rawToken.trim());
      setUser(verifiedUser);
      setStatus("Your email has been verified and your account is now active.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed.");
    } finally {
      setSubmitting(false);
    }
  }

  useEffect(() => {
    if (initialToken) {
      void submitToken(initialToken);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialToken]);

  async function handleResend(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setStatus(null);
    try {
      const res = await authApi.resendVerification(email.trim());
      setStatus(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not resend verification email.");
    }
  }

  return (
    <div className="mx-auto max-w-md space-y-6 py-6">
      <Card elevated>
        <CardHeader className="space-y-2 text-center">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-violet/15 to-brand-blue/15 text-brand-violet">
            <MailCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="font-display text-2xl font-bold text-ink">Verify your email</h1>
          <p className="text-sm text-ink-muted">
            Paste the verification token from your email link to activate your account.
          </p>
        </CardHeader>
        <CardContent className="space-y-4">
          {status && (
            <div className="flex items-start gap-2.5 rounded-xl border border-status-ok/30 bg-status-ok/10 p-3 text-sm text-ink">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-ok" />
              <span>{status}</span>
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

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submitToken(token);
            }}
            className="space-y-3"
          >
            <Input
              id="verify-token"
              label="Verification token"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Paste token"
              required
            />
            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "Verifying…" : "Verify Email"}
            </Button>
          </form>

          <div className="border-t border-line pt-4">
            <form onSubmit={handleResend} className="space-y-3">
              <Input
                id="resend-email"
                label="Need a new link?"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@university.edu"
                required
              />
              <Button type="submit" variant="secondary" className="w-full">
                Resend Verification Email
              </Button>
            </form>
          </div>

          <p className="text-center text-sm text-ink-muted">
            <Link to="/login" className="font-medium text-brand-violet hover:underline">
              Back to Sign In
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
