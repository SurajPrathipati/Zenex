import { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Database, RefreshCw, Server, Zap } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import {
  fetchHealth,
  fetchPlatformMeta,
  type HealthResponse,
  type PlatformMetaResponse,
} from "@/lib/api";

export function SystemStatusPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [meta, setMeta] = useState<PlatformMetaResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadDiagnostics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [healthData, metaData] = await Promise.all([
        fetchHealth(),
        fetchPlatformMeta(),
      ]);
      setHealth(healthData);
      setMeta(metaData);
    } catch (err) {
      setHealth(null);
      setMeta(null);
      setError(
        err instanceof Error
          ? err.message
          : "Unable to reach the FastAPI backend.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDiagnostics();
  }, [loadDiagnostics]);

  const db = health?.checks.database;
  const redis = health?.checks.redis;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            System Status
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Live connectivity diagnostics for FastAPI, PostgreSQL, and Redis.
          </p>
        </div>

        <Button onClick={() => void loadDiagnostics()} disabled={loading} variant="secondary">
          <RefreshCw className={loading ? "h-4 w-4 animate-spin" : "h-4 w-4"} aria-hidden="true" />
          Re-check
        </Button>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-2xl border border-status-error/30 bg-status-error/10 p-4 text-sm text-ink"
        >
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-status-error" aria-hidden="true" />
          <div>
            <p className="font-semibold">Backend Connection Failed</p>
            <p className="mt-1 text-ink-muted">
              {error}. Ensure the FastAPI server is running on{" "}
              <code className="font-mono text-xs">http://localhost:8000</code> or via Docker Compose.
            </p>
          </div>
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-3">
        {/* API */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div className="flex items-center gap-2.5">
              <Server className="h-4.5 w-4.5 text-brand-blue" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold">FastAPI Backend</h2>
            </div>
            {health ? (
              <Badge tone={health.status === "ok" ? "ok" : "warn"}>{health.status}</Badge>
            ) : loading ? (
              <Badge tone="neutral">checking</Badge>
            ) : (
              <Badge tone="error">offline</Badge>
            )}
          </CardHeader>
          <CardContent className="space-y-1 text-sm text-ink-muted">
            <p>
              Version: <span className="font-mono text-ink">{meta?.version ?? "—"}</span>
            </p>
            <p>
              Environment: <span className="font-mono text-ink">{health?.environment ?? "—"}</span>
            </p>
            <p>
              Architecture: <span className="font-mono text-ink">{meta?.architecture ?? "—"}</span>
            </p>
          </CardContent>
        </Card>

        {/* PostgreSQL */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div className="flex items-center gap-2.5">
              <Database className="h-4.5 w-4.5 text-brand-violet" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold">PostgreSQL</h2>
            </div>
            {db ? (
              <Badge tone={db.status === "ok" ? "ok" : "error"}>{db.status}</Badge>
            ) : loading ? (
              <Badge tone="neutral">checking</Badge>
            ) : (
              <Badge tone="neutral">unknown</Badge>
            )}
          </CardHeader>
          <CardContent className="space-y-1 text-sm text-ink-muted">
            <p>
              Latency:{" "}
              <span className="font-mono text-ink">
                {db?.latency_ms != null ? `${db.latency_ms} ms` : "—"}
              </span>
            </p>
            <p>
              Probe: <span className="font-mono text-ink">SELECT 1</span>
            </p>
            {db?.error && <p className="text-xs text-status-error">Error: {db.error}</p>}
          </CardContent>
        </Card>

        {/* Redis */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div className="flex items-center gap-2.5">
              <Zap className="h-4.5 w-4.5 text-status-warn" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold">Redis Cache</h2>
            </div>
            {redis ? (
              <Badge tone={redis.status === "ok" ? "ok" : "error"}>{redis.status}</Badge>
            ) : loading ? (
              <Badge tone="neutral">checking</Badge>
            ) : (
              <Badge tone="neutral">unknown</Badge>
            )}
          </CardHeader>
          <CardContent className="space-y-1 text-sm text-ink-muted">
            <p>
              Latency:{" "}
              <span className="font-mono text-ink">
                {redis?.latency_ms != null ? `${redis.latency_ms} ms` : "—"}
              </span>
            </p>
            <p>
              Probe: <span className="font-mono text-ink">PING</span>
            </p>
            {redis?.error && <p className="text-xs text-status-error">Error: {redis.error}</p>}
          </CardContent>
        </Card>
      </div>

      {health && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <h2 className="font-display text-base font-semibold text-ink">
              Raw Probe Response
            </h2>
            <span className="inline-flex items-center gap-1.5 text-xs text-ink-subtle">
              <CheckCircle2 className="h-3.5 w-3.5 text-status-ok" aria-hidden="true" />
              {new Date(health.timestamp).toLocaleString()}
            </span>
          </CardHeader>
          <CardContent>
            <pre className="overflow-x-auto rounded-xl border border-line bg-surface-muted p-4 font-mono text-xs text-ink">
              {JSON.stringify({ meta, health }, null, 2)}
            </pre>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
