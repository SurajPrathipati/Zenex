import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { AlertCircle, Mail, User as UserIcon } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent } from "@/components/ui/Card";
import { authApi, type PublicProfile } from "@/lib/api";

export function PublicProfilePage() {
  const { username = "" } = useParams();
  const [profile, setProfile] = useState<PublicProfile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    setError(null);
    authApi
      .getPublicProfile(username)
      .then(setProfile)
      .catch((err: unknown) => {
        setProfile(null);
        setError(err instanceof Error ? err.message : "Profile unavailable.");
      })
      .finally(() => setLoading(false));
  }, [username]);

  if (loading) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-line border-t-brand-violet" />
      </div>
    );
  }

  if (error || !profile) {
    return (
      <Card className="mx-auto max-w-lg">
        <CardContent className="flex items-start gap-3 pt-6 text-sm text-ink">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-status-warn" />
          <div>
            <p className="font-semibold">Profile not accessible</p>
            <p className="mt-1 text-ink-muted">{error ?? "User not found."}</p>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="mx-auto max-w-2xl" elevated>
      <CardContent className="space-y-5 pt-6">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-2xl border border-line bg-surface-muted">
            {profile.avatar_url ? (
              <img
                src={profile.avatar_url}
                alt={profile.display_name}
                className="h-full w-full object-cover"
              />
            ) : (
              <UserIcon className="h-8 w-8 text-ink-subtle" />
            )}
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-display text-2xl font-bold text-ink">
                {profile.display_name}
              </h1>
              <Badge tone="brand">{profile.role}</Badge>
            </div>
            <p className="font-mono text-xs text-ink-subtle">@{profile.username}</p>
            {profile.email && (
              <p className="mt-1 inline-flex items-center gap-1.5 text-xs text-ink-muted">
                <Mail className="h-3.5 w-3.5" />
                {profile.email}
              </p>
            )}
          </div>
        </div>

        {profile.bio && <p className="text-sm leading-relaxed text-ink-muted">{profile.bio}</p>}

        <div className="grid gap-3 border-t border-line pt-4 text-sm sm:grid-cols-2">
          <div>
            <p className="text-xs font-medium text-ink-subtle">Branch</p>
            <p className="text-ink">{profile.branch ?? "Not specified"}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-ink-subtle">Institution</p>
            <p className="text-ink">{profile.institution ?? "Not specified"}</p>
          </div>
          {profile.learning_goals && (
            <div className="sm:col-span-2">
              <p className="text-xs font-medium text-ink-subtle">Learning Goals</p>
              <p className="text-ink">{profile.learning_goals}</p>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
