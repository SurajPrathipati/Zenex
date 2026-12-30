import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import * as Y from "yjs";
import { CheckSquare, Eraser, FileText, FolderOpen, PenTool, Plus, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { apiRequest } from "@/lib/api";

interface Workspace {
  id: string;
  name: string;
  description: string | null;
  my_role: string;
}

interface Note {
  id: string;
  title: string;
  content: string;
  yjs_state_b64: string | null;
}

interface Task {
  id: string;
  title: string;
  status: "todo" | "in_progress" | "done";
  priority: "low" | "medium" | "high";
}

interface ResourceItem {
  id: string;
  title: string;
  url: string;
  category: string;
}

interface Stroke {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  color: string;
}

function uint8ToBase64(bytes: Uint8Array): string {
  let binary = "";
  bytes.forEach((b) => {
    binary += String.fromCharCode(b);
  });
  return btoa(binary);
}

function base64ToUint8(b64: string): Uint8Array {
  const binary = atob(b64);
  const out = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) out[i] = binary.charCodeAt(i);
  return out;
}

export function WorkspacesPage() {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [active, setActive] = useState<Workspace | null>(null);
  const [tab, setTab] = useState<"notes" | "tasks" | "resources" | "whiteboard">("notes");
  const [wsName, setWsName] = useState("");

  const [notes, setNotes] = useState<Note[]>([]);
  const [activeNote, setActiveNote] = useState<Note | null>(null);
  const [noteTitle, setNoteTitle] = useState("");
  const [noteText, setNoteText] = useState("");

  const [tasks, setTasks] = useState<Task[]>([]);
  const [taskTitle, setTaskTitle] = useState("");
  const [taskPriority, setTaskPriority] = useState<"low" | "medium" | "high">("medium");

  const [resources, setResources] = useState<ResourceItem[]>([]);
  const [resTitle, setResTitle] = useState("");
  const [resUrl, setResUrl] = useState("");

  const [strokes, setStrokes] = useState<Stroke[]>([]);
  const [color, setColor] = useState("#7c3aed");
  const drawingRef = useRef<{ x: number; y: number } | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const ydocRef = useRef<Y.Doc>(new Y.Doc());

  const loadWorkspaces = useCallback(async () => {
    const list = await apiRequest<Workspace[]>("/api/v1/workspaces");
    setWorkspaces(list);
    if (!active && list.length > 0) setActive(list[0]);
  }, [active]);

  const loadWorkspaceData = useCallback(async (wid: string) => {
    const [n, t, r, wb] = await Promise.all([
      apiRequest<Note[]>(`/api/v1/workspaces/${wid}/notes`),
      apiRequest<Task[]>(`/api/v1/workspaces/${wid}/tasks`),
      apiRequest<ResourceItem[]>(`/api/v1/workspaces/${wid}/resources`),
      apiRequest<{ strokes: Stroke[] }>(`/api/v1/workspaces/${wid}/whiteboard`),
    ]);
    setNotes(n);
    setTasks(t);
    setResources(r);
    setStrokes(wb.strokes ?? []);
    if (n.length > 0) {
      setActiveNote(n[0]);
      setNoteText(n[0].content);
      const doc = new Y.Doc();
      if (n[0].yjs_state_b64) {
        try {
          Y.applyUpdate(doc, base64ToUint8(n[0].yjs_state_b64));
        } catch {
          // Ignore malformed legacy state
        }
      }
      ydocRef.current = doc;
    }
  }, []);

  useEffect(() => {
    void loadWorkspaces();
  }, [loadWorkspaces]);

  useEffect(() => {
    if (!active) return;
    void loadWorkspaceData(active.id);
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/api/v1/workspaces/${active.id}/ws`);
    wsRef.current = ws;
    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data) as Record<string, unknown>;
        if (data.event === "yjs.update" && typeof data.update_b64 === "string") {
          Y.applyUpdate(ydocRef.current, base64ToUint8(data.update_b64));
          const shared = ydocRef.current.getText("content").toString();
          setNoteText(shared || String(data.content ?? ""));
        } else if (data.event === "whiteboard.stroke" && data.stroke) {
          setStrokes((prev) => [...prev, data.stroke as Stroke]);
        } else if (data.event === "whiteboard.clear") {
          setStrokes([]);
        }
      } catch {
        // Ignore invalid frame
      }
    };
    return () => ws.close();
  }, [active, loadWorkspaceData]);

  // Redraw canvas whenever strokes change
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const s of strokes) {
      ctx.strokeStyle = s.color;
      ctx.lineWidth = 2.5;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(s.x0, s.y0);
      ctx.lineTo(s.x1, s.y1);
      ctx.stroke();
    }
  }, [strokes, tab]);

  async function handleCreateWorkspace(e: FormEvent) {
    e.preventDefault();
    if (!wsName.trim()) return;
    const created = await apiRequest<Workspace>("/api/v1/workspaces", {
      method: "POST",
      body: JSON.stringify({ name: wsName.trim() }),
    });
    setWsName("");
    await loadWorkspaces();
    setActive(created);
  }

  async function handleCreateNote(e: FormEvent) {
    e.preventDefault();
    if (!active || !noteTitle.trim()) return;
    const created = await apiRequest<Note>(`/api/v1/workspaces/${active.id}/notes`, {
      method: "POST",
      body: JSON.stringify({ title: noteTitle.trim(), content: "" }),
    });
    setNoteTitle("");
    setNotes((prev) => [created, ...prev]);
    setActiveNote(created);
    setNoteText("");
    ydocRef.current = new Y.Doc();
  }

  function handleNoteChange(next: string) {
    setNoteText(next);
    if (!activeNote) return;
    const doc = ydocRef.current;
    const ytext = doc.getText("content");
    doc.transact(() => {
      ytext.delete(0, ytext.length);
      ytext.insert(0, next);
    });
    const updateB64 = uint8ToBase64(Y.encodeStateAsUpdate(doc));
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          event: "yjs.update",
          note_id: activeNote.id,
          update_b64: updateB64,
          content: next,
        }),
      );
    }
  }

  async function handleAddTask(e: FormEvent) {
    e.preventDefault();
    if (!active || !taskTitle.trim()) return;
    const t = await apiRequest<Task>(`/api/v1/workspaces/${active.id}/tasks`, {
      method: "POST",
      body: JSON.stringify({ title: taskTitle.trim(), priority: taskPriority }),
    });
    setTaskTitle("");
    setTasks((prev) => [t, ...prev]);
  }

  async function handleCycleTask(task: Task) {
    if (!active) return;
    const nextStatus = task.status === "todo" ? "in_progress" : task.status === "in_progress" ? "done" : "todo";
    const updated = await apiRequest<Task>(`/api/v1/workspaces/${active.id}/tasks/${task.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: nextStatus }),
    });
    setTasks((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
  }

  async function handleAddResource(e: FormEvent) {
    e.preventDefault();
    if (!active || !resTitle.trim() || !resUrl.trim()) return;
    const r = await apiRequest<ResourceItem>(`/api/v1/workspaces/${active.id}/resources`, {
      method: "POST",
      body: JSON.stringify({ title: resTitle.trim(), url: resUrl.trim() }),
    });
    setResTitle("");
    setResUrl("");
    setResources((prev) => [r, ...prev]);
  }

  function handleCanvasMove(e: React.PointerEvent<HTMLCanvasElement>) {
    if (!drawingRef.current || !canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const x1 = e.clientX - rect.left;
    const y1 = e.clientY - rect.top;
    const stroke: Stroke = { x0: drawingRef.current.x, y0: drawingRef.current.y, x1, y1, color };
    drawingRef.current = { x: x1, y: y1 };
    setStrokes((prev) => [...prev, stroke]);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ event: "whiteboard.stroke", stroke }));
    }
  }

  function clearBoard() {
    setStrokes([]);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ event: "whiteboard.clear" }));
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Workspaces
          </h1>
          <p className="text-sm text-ink-muted">
            Shared Yjs notes, task boards, resource collections, and real-time whiteboards.
          </p>
        </div>
        <form onSubmit={handleCreateWorkspace} className="flex gap-2">
          <input
            value={wsName}
            onChange={(e) => setWsName(e.target.value)}
            placeholder="New workspace name…"
            className="h-9 rounded-xl border border-line bg-surface px-3 text-sm text-ink"
          />
          <Button type="submit" size="sm">
            <Plus className="h-4 w-4" /> Create
          </Button>
        </form>
      </div>

      <div className="flex flex-wrap gap-2">
        {workspaces.map((w) => (
          <button
            key={w.id}
            type="button"
            onClick={() => setActive(w)}
            className={`rounded-xl border px-3.5 py-2 text-sm font-medium transition-colors ${
              active?.id === w.id
                ? "border-brand-violet bg-brand-violet/10 text-ink"
                : "border-line bg-surface text-ink-muted hover:text-ink"
            }`}
          >
            {w.name} <span className="ml-1 text-xs opacity-60">({w.my_role})</span>
          </button>
        ))}
      </div>

      {active && (
        <>
          <div className="inline-flex flex-wrap rounded-xl border border-line bg-surface p-1">
            {[
              { id: "notes", label: "Shared Notes", icon: FileText },
              { id: "tasks", label: "Tasks", icon: CheckSquare },
              { id: "resources", label: "Resources", icon: FolderOpen },
              { id: "whiteboard", label: "Whiteboard", icon: PenTool },
            ].map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id as typeof tab)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                  tab === id ? "bg-brand-violet text-white" : "text-ink-muted hover:text-ink"
                }`}
              >
                <Icon className="h-3.5 w-3.5" /> {label}
              </button>
            ))}
          </div>

          {tab === "notes" && (
            <div className="grid gap-4 lg:grid-cols-[240px_1fr]">
              <Card className="space-y-3 p-3">
                <form onSubmit={handleCreateNote} className="flex gap-1.5">
                  <input
                    value={noteTitle}
                    onChange={(e) => setNoteTitle(e.target.value)}
                    placeholder="Note title"
                    className="h-8 min-w-0 flex-1 rounded-lg border border-line bg-surface px-2 text-xs text-ink"
                  />
                  <Button type="submit" size="sm">+</Button>
                </form>
                <div className="space-y-1">
                  {notes.map((n) => (
                    <button
                      key={n.id}
                      type="button"
                      onClick={() => {
                        setActiveNote(n);
                        setNoteText(n.content);
                      }}
                      className={`w-full truncate rounded-lg px-2.5 py-2 text-left text-xs font-medium ${
                        activeNote?.id === n.id ? "bg-brand-violet/10 text-ink" : "text-ink-muted hover:bg-surface-muted"
                      }`}
                    >
                      {n.title}
                    </button>
                  ))}
                </div>
              </Card>
              <Card className="p-4">
                {activeNote ? (
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <h2 className="font-display text-base font-bold text-ink">{activeNote.title}</h2>
                      <Badge tone="brand">Yjs Live Sync</Badge>
                    </div>
                    <textarea
                      rows={12}
                      value={noteText}
                      onChange={(e) => handleNoteChange(e.target.value)}
                      placeholder="Start collaborating in real time…"
                      className="w-full rounded-xl border border-line bg-surface-muted/40 p-3 font-mono text-sm text-ink focus:border-brand-violet focus:outline-none"
                    />
                  </div>
                ) : (
                  <p className="py-12 text-center text-sm text-ink-subtle">Create or select a shared note.</p>
                )}
              </Card>
            </div>
          )}

          {tab === "tasks" && (
            <Card>
              <CardHeader>
                <form onSubmit={handleAddTask} className="flex flex-wrap gap-2">
                  <Input id="task-title" placeholder="Add task…" value={taskTitle} onChange={(e) => setTaskTitle(e.target.value)} />
                  <select
                    value={taskPriority}
                    onChange={(e) => setTaskPriority(e.target.value as "low" | "medium" | "high")}
                    className="h-10 rounded-xl border border-line bg-surface px-3 text-sm text-ink"
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                  </select>
                  <Button type="submit">Add Task</Button>
                </form>
              </CardHeader>
              <CardContent className="space-y-2">
                {tasks.map((t) => (
                  <div key={t.id} className="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface-muted/50 px-3.5 py-2.5 text-sm">
                    <button type="button" onClick={() => void handleCycleTask(t)} className="flex items-center gap-2 text-left">
                      <Badge tone={t.status === "done" ? "ok" : t.status === "in_progress" ? "warn" : "neutral"}>{t.status}</Badge>
                      <span className="font-medium text-ink">{t.title}</span>
                      <Badge tone={t.priority === "high" ? "error" : "neutral"}>{t.priority}</Badge>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        void apiRequest(`/api/v1/workspaces/${active.id}/tasks/${t.id}`, { method: "DELETE" }).then(() =>
                          setTasks((prev) => prev.filter((x) => x.id !== t.id)),
                        )
                      }
                      className="text-ink-subtle hover:text-status-error"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {tab === "resources" && (
            <Card>
              <CardHeader>
                <form onSubmit={handleAddResource} className="grid gap-2 sm:grid-cols-[1fr_1fr_auto]">
                  <Input id="res-title" placeholder="Resource title" value={resTitle} onChange={(e) => setResTitle(e.target.value)} />
                  <Input id="res-url" placeholder="https://…" value={resUrl} onChange={(e) => setResUrl(e.target.value)} />
                  <Button type="submit">Add</Button>
                </form>
              </CardHeader>
              <CardContent className="space-y-2">
                {resources.map((r) => (
                  <a
                    key={r.id}
                    href={r.url}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center justify-between rounded-xl border border-line bg-surface-muted/50 px-3.5 py-2.5 text-sm hover:border-brand-violet/40"
                  >
                    <span className="font-medium text-ink">{r.title}</span>
                    <span className="truncate text-xs text-brand-blue">{r.url}</span>
                  </a>
                ))}
              </CardContent>
            </Card>
          )}

          {tab === "whiteboard" && (
            <Card className="space-y-3 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {["#7c3aed", "#2563eb", "#10b981", "#ef4444", "#0f172a"].map((c) => (
                    <button
                      key={c}
                      type="button"
                      aria-label={`Select color ${c}`}
                      onClick={() => setColor(c)}
                      style={{ backgroundColor: c }}
                      className={`h-6 w-6 rounded-full border-2 ${color === c ? "border-ink scale-110" : "border-transparent"}`}
                    />
                  ))}
                </div>
                <Button variant="secondary" size="sm" onClick={clearBoard}>
                  <Eraser className="h-3.5 w-3.5" /> Clear Board
                </Button>
              </div>
              <canvas
                ref={canvasRef}
                width={840}
                height={380}
                onPointerDown={(e) => {
                  const rect = e.currentTarget.getBoundingClientRect();
                  drawingRef.current = { x: e.clientX - rect.left, y: e.clientY - rect.top };
                }}
                onPointerMove={handleCanvasMove}
                onPointerUp={() => {
                  drawingRef.current = null;
                }}
                onPointerLeave={() => {
                  drawingRef.current = null;
                }}
                className="w-full cursor-crosshair touch-none rounded-xl border border-line bg-white"
              />
            </Card>
          )}
        </>
      )}
    </div>
  );
}
