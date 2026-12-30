import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useTheme } from "@/app/theme";

const swatches = [
  { name: "Canvas", cls: "bg-canvas border border-line" },
  { name: "Surface", cls: "bg-surface border border-line" },
  { name: "Surface Muted", cls: "bg-surface-muted border border-line" },
  { name: "Deep Navy", cls: "bg-navy-900" },
  { name: "Brand Violet", cls: "bg-brand-violet" },
  { name: "Brand Blue", cls: "bg-brand-blue" },
  { name: "Status OK", cls: "bg-status-ok" },
  { name: "Status Warn", cls: "bg-status-warn" },
  { name: "Status Error", cls: "bg-status-error" },
];

export function DesignSystemPage() {
  const { theme, setTheme } = useTheme();

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Design System
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Hybrid light/dark semantic tokens, typography scale, and reusable UI primitives.
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-line bg-surface p-1">
          <button
            type="button"
            onClick={() => setTheme("light")}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
              theme === "light"
                ? "bg-brand-violet text-white"
                : "text-ink-muted hover:text-ink"
            }`}
          >
            Light
          </button>
          <button
            type="button"
            onClick={() => setTheme("dark")}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
              theme === "dark"
                ? "bg-brand-violet text-white"
                : "text-ink-muted hover:text-ink"
            }`}
          >
            Dark
          </button>
        </div>
      </div>

      {/* Color Tokens */}
      <Card>
        <CardHeader>
          <h2 className="font-display text-lg font-semibold">Color Tokens</h2>
          <p className="text-sm text-ink-muted">
            Backed by CSS RGB variables for seamless light/dark switching with Tailwind opacity utilities.
          </p>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {swatches.map((swatch) => (
              <div key={swatch.name} className="space-y-2">
                <div className={`h-14 w-full rounded-xl ${swatch.cls}`} />
                <p className="text-xs font-medium text-ink-muted">{swatch.name}</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Typography */}
      <Card>
        <CardHeader>
          <h2 className="font-display text-lg font-semibold">Typography</h2>
        </CardHeader>
        <CardContent className="space-y-3">
          <p className="font-display text-3xl font-extrabold tracking-tight text-ink">
            Display Heading — Plus Jakarta Sans
          </p>
          <p className="font-sans text-base text-ink-muted">
            Body copy uses Inter for crisp legibility across long study sessions and dense UI tables.
          </p>
          <p className="font-mono text-sm text-brand-violet">
            GET /api/v1/health/ready → 200 OK
          </p>
        </CardContent>
      </Card>

      {/* Components */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <h2 className="font-display text-lg font-semibold">Buttons &amp; Badges</h2>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="flex flex-wrap gap-2.5">
              <Button variant="primary">Primary</Button>
              <Button variant="secondary">Secondary</Button>
              <Button variant="ghost">Ghost</Button>
              <Button variant="danger">Danger</Button>
            </div>
            <div className="flex flex-wrap gap-2">
              <Badge tone="neutral">Neutral</Badge>
              <Badge tone="brand">Brand</Badge>
              <Badge tone="ok">Connected</Badge>
              <Badge tone="warn">Degraded</Badge>
              <Badge tone="error">Offline</Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <h2 className="font-display text-lg font-semibold">Form Controls</h2>
          </CardHeader>
          <CardContent className="space-y-4">
            <Input
              id="ds-email"
              label="Email address"
              type="email"
              placeholder="learner@zenex.dev"
              hint="Reusable accessible input primitive."
            />
            <Input
              id="ds-disabled"
              label="Disabled field"
              value="Read-only preview"
              disabled
            />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
