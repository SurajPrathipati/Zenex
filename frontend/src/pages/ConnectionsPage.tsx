import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Ban, Check, CheckCircle2, Trash2, Users, X } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import {
  discoveryApi,
  type BlockItem,
  type ConnectionItem,
  type ConnectionRequestItem,
} from "@/lib/discoveryApi";

export function ConnectionsPage() {
  const [incoming, setIncoming] = useState<ConnectionRequestItem[]>([]);
  const [outgoing, setOutgoing] = useState<ConnectionRequestItem[]>([]);
  const [connections, setConnections] = useState<ConnectionItem[]>([]);
  const [blocks, setBlocks] = useState<BlockItem[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setError(null);
    try {
      const [reqs, conns, blockList] = await Promise.all([
        discoveryApi.listConnectionRequests(),
        discoveryApi.listConnections(),
        discoveryApi.listBlocks(),
      ]);
      setIncoming(reqs.incoming);
      setOutgoing(reqs.outgoing);
      setConnections(conns);
      setBlocks(blockList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load connections.");
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleRespond(id: string, decision: "accept" | "reject") {
    setMessage(null);
    setError(null);
    try {
      await discoveryApi.respondConnectionRequest(id, decision);
      setMessage(decision === "accept" ? "Connection accepted." : "Request rejected.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to respond to request.");
    }
  }

  async function handleCancel(id: string) {
    setMessage(null);
    try {
      await discoveryApi.cancelConnectionRequest(id);
      setMessage("Request cancelled.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to cancel request.");
    }
  }

  async function handleRemove(peerId: string) {
    setMessage(null);
    try {
      await discoveryApi.removeConnection(peerId);
      setMessage("Connection removed.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to remove connection.");
    }
  }

  async function handleUnblock(userId: string) {
    setMessage(null);
    try {
      await discoveryApi.unblockUser(userId);
      setMessage("User unblocked.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to unblock user.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Connections
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Manage incoming requests, outgoing requests, peers, and blocked accounts.
          </p>
        </div>
        <Link to="/discover">
          <Button variant="secondary" size="sm">
            Discover More Peers
          </Button>
        </Link>
      </div>

      {message && (
        <div className="flex items-start gap-2.5 rounded-xl border border-status-ok/30 bg-status-ok/10 p-3 text-sm text-ink">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-ok" />
          <span>{message}</span>
        </div>
      )}
      {error && (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-status-error" />
          <span>{error}</span>
        </div>
      )}

      {/* Incoming */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <h2 className="font-display text-lg font-semibold">Incoming Requests</h2>
          <Badge tone={incoming.length ? "brand" : "neutral"}>{incoming.length}</Badge>
        </CardHeader>
        <CardContent className="space-y-3">
          {incoming.length === 0 ? (
            <p className="text-sm text-ink-subtle">No pending incoming requests.</p>
          ) : (
            incoming.map((r) => (
              <div
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-muted/50 p-3.5"
              >
                <div>
                  <Link
                    to={`/u/${r.sender.username}`}
                    className="font-medium text-ink hover:text-brand-violet"
                  >
                    {r.sender.display_name}
                  </Link>
                  <p className="font-mono text-xs text-ink-subtle">@{r.sender.username}</p>
                  {r.message && <p className="mt-1 text-xs text-ink-muted">{r.message}</p>}
                </div>
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => void handleRespond(r.id, "accept")}>
                    <Check className="h-3.5 w-3.5" />
                    Accept
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => void handleRespond(r.id, "reject")}
                  >
                    <X className="h-3.5 w-3.5" />
                    Reject
                  </Button>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Outgoing */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <h2 className="font-display text-lg font-semibold">Outgoing Requests</h2>
          <Badge tone="neutral">{outgoing.length}</Badge>
        </CardHeader>
        <CardContent className="space-y-3">
          {outgoing.length === 0 ? (
            <p className="text-sm text-ink-subtle">No pending outgoing requests.</p>
          ) : (
            outgoing.map((r) => (
              <div
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-muted/50 p-3.5"
              >
                <div>
                  <Link
                    to={`/u/${r.receiver.username}`}
                    className="font-medium text-ink hover:text-brand-violet"
                  >
                    {r.receiver.display_name}
                  </Link>
                  <p className="font-mono text-xs text-ink-subtle">@{r.receiver.username}</p>
                </div>
                <Button variant="ghost" size="sm" onClick={() => void handleCancel(r.id)}>
                  Cancel
                </Button>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Active Connections */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="h-4.5 w-4.5 text-brand-violet" />
            <h2 className="font-display text-lg font-semibold">My Connections</h2>
          </div>
          <Badge tone="ok">{connections.length}</Badge>
        </CardHeader>
        <CardContent className="space-y-3">
          {connections.length === 0 ? (
            <p className="text-sm text-ink-subtle">You haven&apos;t connected with any peers yet.</p>
          ) : (
            connections.map((c) => (
              <div
                key={c.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-muted/50 p-3.5"
              >
                <div>
                  <Link
                    to={`/u/${c.peer.username}`}
                    className="font-medium text-ink hover:text-brand-violet"
                  >
                    {c.peer.display_name}
                  </Link>
                  <p className="font-mono text-xs text-ink-subtle">
                    @{c.peer.username}
                    {c.peer.branch ? ` · ${c.peer.branch}` : ""}
                  </p>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => void handleRemove(c.peer.user_id)}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Remove
                </Button>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Blocked */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div className="flex items-center gap-2">
            <Ban className="h-4.5 w-4.5 text-status-error" />
            <h2 className="font-display text-lg font-semibold">Blocked Users</h2>
          </div>
          <Badge tone="neutral">{blocks.length}</Badge>
        </CardHeader>
        <CardContent className="space-y-3">
          {blocks.length === 0 ? (
            <p className="text-sm text-ink-subtle">No blocked users.</p>
          ) : (
            blocks.map((b) => (
              <div
                key={b.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-muted/50 p-3.5"
              >
                <div>
                  <p className="font-medium text-ink">{b.blocked_user.display_name}</p>
                  <p className="font-mono text-xs text-ink-subtle">@{b.blocked_user.username}</p>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void handleUnblock(b.blocked_user.user_id)}
                >
                  Unblock
                </Button>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
