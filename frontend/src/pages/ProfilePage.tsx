import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Camera,
  CheckCircle2,
  ExternalLink,
  Trash2,
  User as UserIcon,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/features/auth/AuthContext";
import { authApi } from "@/lib/api";

export function ProfilePage() {
  const { user, setUser } = useAuth();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [displayName, setDisplayName] = useState("");
  const [bio, setBio] = useState("");
  const [branch, setBranch] = useState("");
  const [institution, setInstitution] = useState("");
  const [learningGoals, setLearningGoals] = useState("");
  const [visibility, setVisibility] = useState<"public" | "members" | "private">("members");
  const [showEmail, setShowEmail] = useState(false);
  const [showActivity, setShowActivity] = useState(true);

  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    if (!user) return;
    setDisplayName(user.profile.display_name);
    setBio(user.profile.bio ?? "");
    setBranch(user.profile.branch ?? "");
    setInstitution(user.profile.institution ?? "");
    setLearningGoals(user.profile.learning_goals ?? "");
    setVisibility(user.profile.privacy_profile_visibility);
    setShowEmail(user.profile.privacy_show_email);
    setShowActivity(user.profile.privacy_show_activity);
  }, [user]);

  if (!user) return null;

  async function handleSave(event: FormEvent) {
    event.preventDefault();
    if (!user) return;
    setError(null);
    setMessage(null);
    setSaving(true);
    try {
      const updated = await authApi.updateProfile({
        display_name: displayName.trim(),
        bio: bio.trim() || null,
        branch: branch.trim() || null,
        institution: institution.trim() || null,
        learning_goals: learningGoals.trim() || null,
        privacy_profile_visibility: visibility,
        privacy_show_email: showEmail,
        privacy_show_activity: showActivity,
      });
      setUser({ ...user, profile: updated });
      setMessage("Profile and privacy settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile.");
    } finally {
      setSaving(false);
    }
  }

  async function handleAvatarChange(file: File | undefined) {
    if (!file || !user) return;
    setError(null);
    setMessage(null);
    setUploading(true);
    try {
      const updated = await authApi.uploadAvatar(file);
      setUser({ ...user, profile: updated });
      setMessage("Avatar updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Avatar upload failed.");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleAvatarRemove() {
    if (!user) return;
    setError(null);
    setMessage(null);
    setUploading(true);
    try {
      const updated = await authApi.removeAvatar();
      setUser({ ...user, profile: updated });
      setMessage("Avatar removed.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to remove avatar.");
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Your Profile
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Manage your learning identity, avatar, and privacy controls.
          </p>
        </div>

        <Link to={`/u/${user.username}`}>
          <Button variant="secondary" size="sm">
            View Public Profile
            <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
        </Link>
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

      {/* Avatar Card */}
      <Card>
        <CardContent className="flex flex-wrap items-center gap-5 pt-6">
          <div className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-2xl border border-line bg-surface-muted">
            {user.profile.avatar_url ? (
              <img
                src={user.profile.avatar_url}
                alt={user.profile.display_name}
                className="h-full w-full object-cover"
              />
            ) : (
              <UserIcon className="h-8 w-8 text-ink-subtle" aria-hidden="true" />
            )}
          </div>

          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <p className="font-display text-lg font-bold text-ink">
                {user.profile.display_name}
              </p>
              <Badge tone={user.is_email_verified ? "ok" : "warn"}>
                {user.is_email_verified ? "Verified" : "Unverified"}
              </Badge>
              <Badge tone="brand">{user.role}</Badge>
            </div>
            <p className="font-mono text-xs text-ink-subtle">@{user.username}</p>

            <div className="flex flex-wrap gap-2 pt-2">
              <input
                ref={fileInputRef}
                type="file"
                accept="image/png,image/jpeg,image/webp"
                className="hidden"
                onChange={(e) => void handleAvatarChange(e.target.files?.[0])}
              />
              <Button
                variant="secondary"
                size="sm"
                disabled={uploading}
                onClick={() => fileInputRef.current?.click()}
              >
                <Camera className="h-3.5 w-3.5" aria-hidden="true" />
                {uploading ? "Uploading…" : "Upload Avatar"}
              </Button>
              {user.profile.avatar_url && (
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={uploading}
                  onClick={() => void handleAvatarRemove()}
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Remove
                </Button>
              )}
            </div>
            <p className="text-xs text-ink-subtle">PNG, JPEG, or WebP. Max 2 MB.</p>
          </div>
        </CardContent>
      </Card>

      {/* Edit Form */}
      <form onSubmit={handleSave} className="space-y-6">
        <Card>
          <CardHeader>
            <h2 className="font-display text-lg font-semibold">Profile Details</h2>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <Input
                id="profile-display-name"
                label="Display name"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                required
              />
              <Input
                id="profile-branch"
                label="Branch / track"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                placeholder="e.g., Computer Science (CSE)"
              />
            </div>

            <Input
              id="profile-institution"
              label="Institution"
              value={institution}
              onChange={(e) => setInstitution(e.target.value)}
              placeholder="University or organization"
            />

            <div className="space-y-1.5">
              <label htmlFor="profile-bio" className="block text-sm font-medium text-ink">
                Bio
              </label>
              <textarea
                id="profile-bio"
                rows={3}
                maxLength={500}
                value={bio}
                onChange={(e) => setBio(e.target.value)}
                placeholder="Share what you are learning or teaching…"
                className="w-full rounded-xl border border-line bg-surface px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-subtle focus:border-brand-violet focus:outline-none focus:ring-2 focus:ring-brand-violet/25"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="profile-goals" className="block text-sm font-medium text-ink">
                Learning goals
              </label>
              <textarea
                id="profile-goals"
                rows={2}
                maxLength={500}
                value={learningGoals}
                onChange={(e) => setLearningGoals(e.target.value)}
                placeholder="e.g., Master Data Structures & Operating Systems"
                className="w-full rounded-xl border border-line bg-surface px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-subtle focus:border-brand-violet focus:outline-none focus:ring-2 focus:ring-brand-violet/25"
              />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <h2 className="font-display text-lg font-semibold">Privacy Controls</h2>
            <p className="text-sm text-ink-muted">
              Enforced on the backend whenever someone views your profile.
            </p>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="profile-visibility" className="block text-sm font-medium text-ink">
                Profile visibility
              </label>
              <select
                id="profile-visibility"
                value={visibility}
                onChange={(e) =>
                  setVisibility(e.target.value as "public" | "members" | "private")
                }
                className="h-10 w-full max-w-xs rounded-xl border border-line bg-surface px-3.5 text-sm text-ink focus:border-brand-violet focus:outline-none focus:ring-2 focus:ring-brand-violet/25"
              >
                <option value="public">Public (anyone can view)</option>
                <option value="members">Members only (signed-in learners)</option>
                <option value="private">Private (only you and admins)</option>
              </select>
            </div>

            <label className="flex items-center gap-3 text-sm text-ink">
              <input
                type="checkbox"
                checked={showEmail}
                onChange={(e) => setShowEmail(e.target.checked)}
                className="h-4 w-4 rounded border-line text-brand-violet focus:ring-brand-violet"
              />
              <span>Show my email address on my profile</span>
            </label>

            <label className="flex items-center gap-3 text-sm text-ink">
              <input
                type="checkbox"
                checked={showActivity}
                onChange={(e) => setShowActivity(e.target.checked)}
                className="h-4 w-4 rounded border-line text-brand-violet focus:ring-brand-violet"
              />
              <span>Show my learning activity to peers</span>
            </label>

            <div className="pt-2">
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : "Save Changes"}
              </Button>
            </div>
          </CardContent>
        </Card>
      </form>
    </div>
  );
}
