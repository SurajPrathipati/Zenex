import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity,
  ArrowRight,
  Database,
  Layers,
  Palette,
  Server,
  ShieldCheck,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { fetchPlatformMeta, type PlatformMetaResponse } from "@/lib/api";

const pillars = [
  {
    icon: Layers,
    title: "Modular Monolith",
    description:
      "Clean monorepo separation across frontend, backend core, and future domain modules.",
  },
  {
    icon: Server,
    title: "FastAPI + SQLAlchemy 2.x",
    description:
      "Typed async API layer with unified error envelopes, correlation IDs, and Alembic migrations.",
  },
  {
    icon: Database,
    title: "PostgreSQL + Redis",
    description:
      "Durable relational persistence paired with Redis caching and readiness health probes.",
  },
  {
    icon: ShieldCheck,
    title: "Security-First Baseline",
    description:
      "Environment-driven config, explicit CORS policy, backend validation, and zero mock auth.",
  },
];

const nextPhases = [
  { phase: "02", name: "Authentication & User Profiles" },
  { phase: "03", name: "Learning Taxonomy & Curated Resources" },
  { phase: "04", name: "CYOT Quiz Engine & Question Bank" },
  { phase: "05", name: "Real Progress Analytics Dashboard" },
  { phase: "06", name: "Peer Learning & Real-Time Chat" },
  { phase: "07", name: "Live Study Sessions (LiveKit)" },
];

export function OverviewPage() {
  const [meta, setMeta] = useState<PlatformMetaResponse | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchPlatformMeta(controller.signal)
      .then((data) => {
        setMeta(data);
        setMetaError(null);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setMetaError(err instanceof Error ? err.message : "Backend unreachable");
      });
    return () => controller.abort();
  }, []);

  return (
    <div className="space-y-8">
      {/* Hero */}
      <section className="relative overflow-hidden rounded-2xl border border-line bg-surface p-8 shadow-soft sm:p-10">
        <div
          aria-hidden="true"
          className="zenex-grid-bg pointer-events-none absolute inset-0 opacity-40"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-brand-violet/20 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-brand-blue/15 blur-3xl"
        />

        <div className="relative max-w-2xl space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="brand">Phase 01 Foundation</Badge>
            {meta ? (
              <Badge tone="ok">API v{meta.version} connected</Badge>
            ) : metaError ? (
              <Badge tone="warn">API offline ({metaError})</Badge>
            ) : (
              <Badge tone="neutral">Checking API…</Badge>
            )}
          </div>

          <h1 className="font-display text-3xl font-extrabold tracking-tight text-ink sm:text-4xl lg:text-5xl">
            Learn Together.{" "}
            <span className="bg-gradient-to-r from-brand-violet to-brand-blue bg-clip-text text-transparent">
              Grow Together.
            </span>
          </h1>

          <p className="text-base leading-relaxed text-ink-muted sm:text-lg">
            Welcome to the Zenex 2.0 engineering foundation. The React design system,
            FastAPI modular monolith, database migration pipeline, and health probes are
            ready for upcoming vertical feature phases.
          </p>

          <div className="flex flex-wrap gap-3 pt-1">
            <Link to="/system">
              <Button size="md">
                <Activity className="h-4 w-4" aria-hidden="true" />
                Inspect Live System
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
            <Link to="/design-system">
              <Button variant="secondary" size="md">
                <Palette className="h-4 w-4" aria-hidden="true" />
                Explore Design System
              </Button>
            </Link>
          </div>
        </div>
      </section>

      {/* Architecture Pillars */}
      <section className="space-y-4">
        <div>
          <h2 className="font-display text-xl font-bold tracking-tight text-ink">
            Foundation Architecture
          </h2>
          <p className="text-sm text-ink-muted">
            Core technical capabilities established in Phase 01.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          {pillars.map(({ icon: Icon, title, description }, index) => (
            <motion.div
              key={title}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.05, duration: 0.25 }}
            >
              <Card className="h-full transition-shadow hover:shadow-soft">
                <CardHeader className="flex flex-row items-start gap-3.5 pb-2">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand-violet/15 to-brand-blue/15 text-brand-violet">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <div>
                    <h3 className="font-display text-base font-semibold text-ink">
                      {title}
                    </h3>
                    <p className="mt-1 text-sm leading-relaxed text-ink-muted">
                      {description}
                    </p>
                  </div>
                </CardHeader>
              </Card>
            </motion.div>
          ))}
        </div>
      </section>

      {/* Upcoming Modules Notice */}
      <Card>
        <CardHeader>
          <h2 className="font-display text-lg font-bold text-ink">
            Upcoming Product Modules
          </h2>
          <p className="text-sm text-ink-muted">
            Business modules are intentionally deferred until their dedicated phase.
          </p>
        </CardHeader>
        <CardContent>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {nextPhases.map((item) => (
              <div
                key={item.phase}
                className="flex items-center gap-3 rounded-xl border border-line bg-surface-muted/60 px-3.5 py-2.5"
              >
                <span className="font-mono text-xs font-semibold text-brand-violet">
                  P{item.phase}
                </span>
                <span className="text-sm font-medium text-ink-muted">{item.name}</span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
