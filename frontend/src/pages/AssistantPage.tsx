import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertCircle, Bot, Plus, Send, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { apiRequest } from "@/lib/api";

interface AIStatus {
  configured: boolean;
  provider: string;
  model: string | null;
  quota: { used_today: number; daily_limit: number; remaining: number };
}

interface AIConv {
  id: string;
  title: string;
}

interface AIMsg {
  id: string;
  role: string;
  content: string;
}

interface AIJob {
  id: string;
  job_type: string;
  status: "pending" | "running" | "completed" | "failed";
  result_json: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
}

const JOB_LABELS: Array<{ type: string; label: string }> = [
  { type: "learning_plan", label: "Personalized Plan" },
  { type: "concept_explanation", label: "Explain Concept" },
  { type: "quiz_generation", label: "Generate Quiz" },
  { type: "session_summary", label: "Summarize Sessions" },
  { type: "resource_recommendations", label: "Recommend Resources" },
  { type: "knowledge_gaps", label: "Find Knowledge Gaps" },
];

export function AssistantPage() {
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [convs, setConvs] = useState<AIConv[]>([]);
  const [activeConv, setActiveConv] = useState<string | null>(null);
  const [messages, setMessages] = useState<AIMsg[]>([]);
  const [jobs, setJobs] = useState<AIJob[]>([]);

  const [draft, setDraft] = useState("");
  const [jobTopic, setJobTopic] = useState("");
  const [jobType, setJobType] = useState("learning_plan");
  const [error, setError] = useState<string | null>(null);

  const loadMeta = useCallback(async () => {
    const [st, cv, jb] = await Promise.all([
      apiRequest<AIStatus>("/api/v1/ai/status"),
      apiRequest<AIConv[]>("/api/v1/ai/conversations"),
      apiRequest<AIJob[]>("/api/v1/ai/jobs"),
    ]);
    setStatus(st);
    setConvs(cv);
    setJobs(jb);
    if (!activeConv && cv.length > 0) setActiveConv(cv[0].id);
  }, [activeConv]);

  useEffect(() => {
    void loadMeta();
  }, [loadMeta]);

  useEffect(() => {
    if (!activeConv) return;
    void apiRequest<AIMsg[]>(`/api/v1/ai/conversations/${activeConv}/messages`).then(setMessages);
  }, [activeConv]);

  async function handleNewChat() {
    const created = await apiRequest<AIConv>("/api/v1/ai/conversations", {
      method: "POST",
      body: JSON.stringify({ title: "Study Chat" }),
    });
    setConvs((p) => [created, ...p]);
    setActiveConv(created.id);
    setMessages([]);
  }

  async function handleSendChat(e: FormEvent) {
    e.preventDefault();
    if (!activeConv || !draft.trim()) return;
    setError(null);
    const text = draft.trim();
    setDraft("");
    try {
      const res = await apiRequest<{ user_message: AIMsg; assistant_message: AIMsg }>(`/api/v1/ai/conversations/${activeConv}/messages`, {
        method: "POST",
        body: JSON.stringify({ content: text }),
      });
      setMessages((p) => [...p, res.user_message, res.assistant_message]);
      void loadMeta();
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI chat request failed.");
    }
  }

  async function handleLaunchJob(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/api/v1/ai/jobs", {
        method: "POST",
        body: JSON.stringify({ job_type: jobType, topic: jobTopic.trim() }),
      });
      setJobTopic("");
      void loadMeta();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not queue AI task.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            AI Learning Assistant
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Backend-secured educational AI with quotas, rate limits, and async background jobs.
          </p>
        </div>

        {status && (
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={status.configured ? "ok" : "warn"}>
              {status.configured ? `${status.model}` : "Provider unconfigured"}
            </Badge>
            <Badge tone="neutral">
              Quota: {status.quota.used_today}/{status.quota.daily_limit}
            </Badge>
          </div>
        )}
      </div>

      {status && !status.configured && (
        <div className="flex items-start gap-2.5 rounded-xl border border-status-warn/30 bg-status-warn/10 p-3.5 text-sm text-ink">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-status-warn" />
          <span>
            AI provider credentials are not configured on the backend yet. Set <code className="font-mono text-xs">AI_API_KEY</code> in <code className="font-mono text-xs">backend/.env</code> to enable live completions.
          </span>
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink">
          {error}
        </div>
      )}

      {/* Structured async AI tools */}
      <Card>
        <CardHeader className="flex flex-row items-center gap-2">
          <Sparkles className="h-4.5 w-4.5 text-brand-violet" />
          <h2 className="font-display text-lg font-semibold">Async Study Tools</h2>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleLaunchJob} className="grid gap-3 sm:grid-cols-[200px_1fr_auto]">
            <select
              value={jobType}
              onChange={(e) => setJobType(e.target.value)}
              className="h-10 rounded-xl border border-line bg-surface px-3 text-sm text-ink"
            >
              {JOB_LABELS.map((j) => (
                <option key={j.type} value={j.type}>{j.label}</option>
              ))}
            </select>
            <Input id="ai-topic" placeholder="Topic (e.g., Graph Algorithms, Deadlocks)" value={jobTopic} onChange={(e) => setJobTopic(e.target.value)} />
            <Button type="submit">Run Task</Button>
          </form>

          <div className="space-y-2">
            {jobs.map((job) => (
              <div key={job.id} className="rounded-xl border border-line bg-surface-muted/50 p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-ink">{job.job_type.replace(/_/g, " ")}</span>
                  <Badge tone={job.status === "completed" ? "ok" : job.status === "failed" ? "error" : "warn"}>
                    {job.status}
                  </Badge>
                </div>
                {job.error_message && <p className="mt-1 text-status-error">{job.error_message}</p>}
                {job.result_json && (
                  <pre className="mt-2 max-h-40 overflow-auto rounded-lg bg-surface p-2 font-mono text-[11px] text-ink">
                    {JSON.stringify(job.result_json, null, 2)}
                  </pre>
                )}
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Conversational chat */}
      <div className="grid min-h-[380px] gap-4 lg:grid-cols-[240px_1fr]">
        <Card className="space-y-2 p-3">
          <Button size="sm" className="w-full" onClick={() => void handleNewChat()}>
            <Plus className="h-4 w-4" /> New Chat
          </Button>
          {convs.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => setActiveConv(c.id)}
              className={`w-full truncate rounded-lg px-2.5 py-2 text-left text-xs ${
                activeConv === c.id ? "bg-brand-violet/10 font-semibold text-ink" : "text-ink-muted hover:bg-surface-muted"
              }`}
            >
              {c.title}
            </button>
          ))}
        </Card>

        <Card className="flex flex-col overflow-hidden">
          <div className="flex-1 space-y-3 overflow-y-auto p-4 text-sm">
            {messages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center py-10 text-ink-subtle">
                <Bot className="mb-2 h-8 w-8 opacity-50" />
                <p>Start a chat for concept help or study guidance.</p>
              </div>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-[85%] rounded-2xl px-3.5 py-2 ${
                      m.role === "user"
                        ? "bg-gradient-to-r from-brand-violet to-brand-blue text-white"
                        : "border border-line bg-surface-muted text-ink"
                    }`}
                  >
                    {m.content}
                  </div>
                </div>
              ))
            )}
          </div>
          <form onSubmit={handleSendChat} className="flex gap-2 border-t border-line p-3">
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder={activeConv ? "Ask a question…" : "Create a chat first"}
              disabled={!activeConv}
              className="h-10 flex-1 rounded-xl border border-line bg-surface px-3 text-sm text-ink"
            />
            <Button type="submit" size="sm" disabled={!activeConv}>
              <Send className="h-4 w-4" />
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
}
