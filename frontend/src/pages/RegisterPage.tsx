import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, CheckCircle2, UserPlus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { authApi } from "@/lib/api";

const branches = [
  "Computer Science (CSE)",
  "Electronics & Communication (ECE)",
  "Mechanical Engineering (MECH)",
  "Civil Engineering (CIVIL)",
  "Electrical Engineering (EEE)",
  "Government Services (UPSC / NTA)",
];

export function RegisterPage() {
  const [displayName, setDisplayName] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [branch, setBranch] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [createdEmail, setCreatedEmail] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);

    if (displayName.trim().length < 2) {
      setError("Display name must be at least 2 characters.");
      return;
    }
    if (!/^[a-zA-Z0-9_.-]{3,32}$/.test(username.trim())) {
      setError("Username must be 3–32 chars using letters, numbers, '.', '_', or '-'.");
      return;
    }
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      setError("Password must be 8+ characters and include both a letter and a number.");
      return;
    }

    setSubmitting(true);
    try {
      const user = await authApi.register({
        display_name: displayName.trim(),
        username: username.trim().toLowerCase(),
        email: email.trim().toLowerCase(),
        branch: branch || undefined,
        password,
      });
      setCreatedEmail(user.email);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  }

  if (createdEmail) {
    return (
      <div className="mx-auto max-w-md py-6">
        <Card elevated>
          <CardHeader className="space-y-3 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-status-ok/15 text-status-ok">
              <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
            </div>
            <h1 className="font-display text-2xl font-bold text-ink">Account created</h1>
            <p className="text-sm text-ink-muted">
              We sent a verification link to <strong className="text-ink">{createdEmail}</strong>.
              Please verify your email to activate your account.
            </p>
          </CardHeader>
          <CardContent className="space-y-3">
            <Link to="/verify-email" className="block">
              <Button className="w-full">Enter Verification Token</Button>
            </Link>
            <Link to="/login" className="block">
              <Button variant="secondary" className="w-full">
                Proceed to Sign In
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-md py-6">
      <Card elevated>
        <CardHeader className="space-y-2 text-center">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-violet/15 to-brand-blue/15 text-brand-violet">
            <UserPlus className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="font-display text-2xl font-bold text-ink">Create your account</h1>
          <p className="text-sm text-ink-muted">
            Join the Zenex 2.0 peer-to-peer learning ecosystem.
          </p>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            {error && (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-status-error" />
                <span>{error}</span>
              </div>
            )}

            <Input
              id="reg-display-name"
              label="Display name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Aarav Sharma"
              required
            />

            <Input
              id="reg-username"
              label="Username"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="aarav.sharma"
              hint="3–32 characters: letters, numbers, '.', '_', or '-'."
              required
            />

            <Input
              id="reg-email"
              label="Email address"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="aarav@university.edu"
              required
            />

            <div className="space-y-1.5">
              <label htmlFor="reg-branch" className="block text-sm font-medium text-ink">
                Learning branch (optional)
              </label>
              <select
                id="reg-branch"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                className="h-10 w-full rounded-xl border border-line bg-surface px-3.5 text-sm text-ink focus:border-brand-violet focus:outline-none focus:ring-2 focus:ring-brand-violet/25"
              >
                <option value="">Select branch…</option>
                {branches.map((b) => (
                  <option key={b} value={b}>
                    {b}
                  </option>
                ))}
              </select>
            </div>

            <Input
              id="reg-password"
              label="Password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters"
              hint="Include at least one letter and one number. Hashed with Argon2id."
              required
            />

            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "Creating account…" : "Create Account"}
            </Button>
          </form>

          <p className="mt-5 text-center text-sm text-ink-muted">
            Already have an account?{" "}
            <Link to="/login" className="font-medium text-brand-violet hover:underline">
              Sign in
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
