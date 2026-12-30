import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { motion } from "framer-motion";
import {
  Check,
  CheckCheck,
  Edit3,
  MessageSquare,
  Paperclip,
  Plus,
  Send,
  Trash2,
  Users,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/features/auth/AuthContext";
import { discoveryApi, type ConnectionItem } from "@/lib/discoveryApi";
import {
  buildWebSocketUrl,
  messagingApi,
  type ChatAttachment,
  type ChatMessage,
  type Conversation,
} from "@/lib/messagingApi";

function conversationLabel(conv: Conversation, myId: string): string {
  if (conv.kind === "group") return conv.title ?? "Group Chat";
  const other = conv.members.find((m) => m.user_id !== myId);
  return other?.display_name ?? "Direct Message";
}

function conversationOnline(conv: Conversation, myId: string): boolean {
  if (conv.kind === "group") return conv.members.some((m) => m.user_id !== myId && m.is_online);
  return conv.members.some((m) => m.user_id !== myId && m.is_online);
}

export function MessagesPage() {
  const { user } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [connections, setConnections] = useState<ConnectionItem[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [hasMore, setHasMore] = useState(false);

  const [draft, setDraft] = useState("");
  const [pendingAttachments, setPendingAttachments] = useState<ChatAttachment[]>([]);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingText, setEditingText] = useState("");
  const [typingUsers, setTypingUsers] = useState<Record<string, boolean>>({});
  const [wsState, setWsState] = useState<"live" | "reconnecting" | "offline">("offline");
  const [error, setError] = useState<string | null>(null);

  const [showNew, setShowNew] = useState(false);
  const [groupTitle, setGroupTitle] = useState("");
  const [selectedMembers, setSelectedMembers] = useState<string[]>([]);

  const wsRef = useRef<WebSocket | null>(null);
  const activeIdRef = useRef<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const typingTimerRef = useRef<number | null>(null);

  activeIdRef.current = activeId;

  const loadConversations = useCallback(async () => {
    try {
      const [convs, conns] = await Promise.all([
        messagingApi.listConversations(),
        discoveryApi.listConnections(),
      ]);
      setConversations(convs);
      setConnections(conns);
      if (!activeIdRef.current && convs.length > 0) {
        setActiveId(convs[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load conversations.");
    }
  }, []);

  const loadMessages = useCallback(async (cid: string, before?: string) => {
    try {
      const res = await messagingApi.listMessages(cid, { limit: 30, before });
      setHasMore(res.has_more);
      if (before) {
        setMessages((prev) => [...res.items, ...prev]);
      } else {
        setMessages(res.items);
        if (res.items.length > 0) {
          void messagingApi.markRead(cid, res.items[res.items.length - 1].id);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load messages.");
    }
  }, []);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    if (activeId) {
      void loadMessages(activeId);
    }
  }, [activeId, loadMessages]);

  // WebSocket with automatic exponential-backoff reconnect & recovery
  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    let retryDelay = 1000;
    let reconnectTimer: number | null = null;

    function connect() {
      if (cancelled) return;
      const ws = new WebSocket(buildWebSocketUrl());
      wsRef.current = ws;

      ws.onopen = () => {
        retryDelay = 1000;
        setWsState("live");
        void loadConversations();
        if (activeIdRef.current) {
          void loadMessages(activeIdRef.current);
        }
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data) as Record<string, unknown>;
          if (data.event === "message.created") {
            const msg = data.message as ChatMessage;
            if (msg.conversation_id === activeIdRef.current) {
              setMessages((prev) =>
                prev.some((m) => m.id === msg.id) ? prev : [...prev, msg],
              );
              if (msg.sender_id !== user?.id) {
                void messagingApi.markRead(msg.conversation_id, msg.id);
              }
            }
            void loadConversations();
          } else if (data.event === "message.edited" || data.event === "message.deleted") {
            const msg = data.message as ChatMessage;
            if (msg.conversation_id === activeIdRef.current) {
              setMessages((prev) => prev.map((m) => (m.id === msg.id ? msg : m)));
            }
          } else if (data.event === "typing.start" && data.conversation_id === activeIdRef.current) {
            const uid = String(data.user_id);
            setTypingUsers((prev) => ({ ...prev, [uid]: true }));
          } else if (data.event === "typing.stop" && data.conversation_id === activeIdRef.current) {
            const uid = String(data.user_id);
            setTypingUsers((prev) => ({ ...prev, [uid]: false }));
          } else if (data.event === "presence.update") {
            const uid = String(data.user_id);
            const online = Boolean(data.online);
            setConversations((prev) =>
              prev.map((c) => ({
                ...c,
                members: c.members.map((m) =>
                  m.user_id === uid ? { ...m, is_online: online } : m,
                ),
              })),
            );
          } else if (data.event === "read.receipt" && data.conversation_id === activeIdRef.current) {
            const uid = String(data.user_id);
            const mid = String(data.message_id);
            setConversations((prev) =>
              prev.map((c) =>
                c.id === data.conversation_id
                  ? {
                      ...c,
                      members: c.members.map((m) =>
                        m.user_id === uid ? { ...m, last_read_message_id: mid } : m,
                      ),
                    }
                  : c,
              ),
            );
          }
        } catch {
          // Ignore malformed frame
        }
      };

      ws.onclose = () => {
        if (cancelled) return;
        setWsState("reconnecting");
        reconnectTimer = window.setTimeout(connect, retryDelay);
        retryDelay = Math.min(retryDelay * 2, 15000);
      };
    }

    connect();
    return () => {
      cancelled = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      wsRef.current?.close();
    };
  }, [user, loadConversations, loadMessages]);

  if (!user) return null;

  const activeConv = conversations.find((c) => c.id === activeId) ?? null;
  const anyTyping = Object.entries(typingUsers).some(([uid, t]) => t && uid !== user.id);

  function notifyTyping() {
    if (!activeId || wsRef.current?.readyState !== WebSocket.OPEN) return;
    wsRef.current.send(JSON.stringify({ event: "typing.start", conversation_id: activeId }));
    if (typingTimerRef.current) window.clearTimeout(typingTimerRef.current);
    typingTimerRef.current = window.setTimeout(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ event: "typing.stop", conversation_id: activeId }));
      }
    }, 1500);
  }

  async function handleSend(event: FormEvent) {
    event.preventDefault();
    if (!activeId || (!draft.trim() && pendingAttachments.length === 0)) return;
    setError(null);
    const clientId = `c-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const content = draft.trim();
    const attIds = pendingAttachments.map((a) => a.id);

    setDraft("");
    setPendingAttachments([]);

    try {
      const sent = await messagingApi.sendMessage(activeId, {
        content,
        client_message_id: clientId,
        attachment_ids: attIds,
      });
      setMessages((prev) => (prev.some((m) => m.id === sent.id) ? prev : [...prev, sent]));
      void loadConversations();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Message failed to send.");
    }
  }

  async function handleUploadFile(file: File | undefined) {
    if (!file || !activeId) return;
    setError(null);
    try {
      const att = await messagingApi.uploadAttachment(activeId, file);
      setPendingAttachments((prev) => [...prev, att]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Attachment upload failed.");
    } finally {
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function handleSaveEdit(messageId: string) {
    if (!activeId || !editingText.trim()) return;
    try {
      const updated = await messagingApi.editMessage(activeId, messageId, editingText.trim());
      setMessages((prev) => prev.map((m) => (m.id === updated.id ? updated : m)));
      setEditingId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not edit message.");
    }
  }

  async function handleDelete(messageId: string) {
    if (!activeId) return;
    try {
      const deleted = await messagingApi.deleteMessage(activeId, messageId);
      setMessages((prev) => prev.map((m) => (m.id === deleted.id ? deleted : m)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete message.");
    }
  }

  async function startDirectWith(peerId: string) {
    try {
      const conv = await messagingApi.startDirect(peerId);
      await loadConversations();
      setActiveId(conv.id);
      setShowNew(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start conversation.");
    }
  }

  async function createGroupChat() {
    if (!groupTitle.trim() || selectedMembers.length === 0) return;
    try {
      const conv = await messagingApi.createGroup(groupTitle.trim(), selectedMembers);
      setGroupTitle("");
      setSelectedMembers([]);
      await loadConversations();
      setActiveId(conv.id);
      setShowNew(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create group.");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Messages
          </h1>
          <p className="text-sm text-ink-muted">Real-time peer direct &amp; group conversations.</p>
        </div>

        <div className="flex items-center gap-2">
          <Badge tone={wsState === "live" ? "ok" : wsState === "reconnecting" ? "warn" : "error"}>
            {wsState === "live" ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
            {wsState === "live" ? "Live" : wsState === "reconnecting" ? "Reconnecting…" : "Offline"}
          </Badge>
          <Button size="sm" onClick={() => setShowNew((v) => !v)}>
            <Plus className="h-4 w-4" />
            New Chat
          </Button>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink">
          {error}
        </div>
      )}

      {showNew && (
        <Card className="p-4">
          <div className="flex items-center justify-between pb-3">
            <h2 className="font-display text-base font-semibold">Start a Conversation</h2>
            <button type="button" onClick={() => setShowNew(false)} className="text-ink-subtle hover:text-ink">
              <X className="h-4 w-4" />
            </button>
          </div>
          {connections.length === 0 ? (
            <p className="text-sm text-ink-muted">Connect with peers on Discover first to start messaging.</p>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <p className="text-xs font-semibold text-ink-subtle">Direct Message</p>
                {connections.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => void startDirectWith(c.peer.user_id)}
                    className="flex w-full items-center justify-between rounded-xl border border-line bg-surface-muted/50 px-3 py-2 text-left text-sm hover:border-brand-violet/40"
                  >
                    <span className="font-medium text-ink">{c.peer.display_name}</span>
                    <span className="font-mono text-xs text-ink-subtle">@{c.peer.username}</span>
                  </button>
                ))}
              </div>
              <div className="space-y-2">
                <p className="text-xs font-semibold text-ink-subtle">Create Group</p>
                <Input
                  id="group-title"
                  placeholder="Group name (e.g., DSA Study Squad)"
                  value={groupTitle}
                  onChange={(e) => setGroupTitle(e.target.value)}
                />
                <div className="space-y-1">
                  {connections.map((c) => (
                    <label key={c.id} className="flex items-center gap-2 text-sm text-ink">
                      <input
                        type="checkbox"
                        checked={selectedMembers.includes(c.peer.user_id)}
                        onChange={() =>
                          setSelectedMembers((prev) =>
                            prev.includes(c.peer.user_id)
                              ? prev.filter((id) => id !== c.peer.user_id)
                              : [...prev, c.peer.user_id],
                          )
                        }
                      />
                      {c.peer.display_name}
                    </label>
                  ))}
                </div>
                <Button size="sm" onClick={() => void createGroupChat()}>
                  <Users className="h-3.5 w-3.5" />
                  Create Group
                </Button>
              </div>
            </div>
          )}
        </Card>
      )}

      <div className="grid min-h-[540px] gap-4 lg:grid-cols-[290px_1fr]">
        {/* Sidebar list */}
        <Card className="flex flex-col overflow-hidden p-2">
          {conversations.length === 0 ? (
            <div className="flex flex-1 flex-col items-center justify-center p-6 text-center text-sm text-ink-subtle">
              <MessageSquare className="mb-2 h-8 w-8 opacity-40" />
              No conversations yet.
            </div>
          ) : (
            <div className="space-y-1 overflow-y-auto">
              {conversations.map((conv) => {
                const online = conversationOnline(conv, user.id);
                const selected = conv.id === activeId;
                return (
                  <button
                    key={conv.id}
                    type="button"
                    onClick={() => setActiveId(conv.id)}
                    className={`w-full rounded-xl p-3 text-left transition-colors ${
                      selected
                        ? "border border-brand-violet/25 bg-brand-violet/10"
                        : "hover:bg-surface-muted"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <span
                          className={`h-2 w-2 shrink-0 rounded-full ${
                            online ? "bg-status-ok" : "bg-line"
                          }`}
                        />
                        <span className="truncate text-sm font-semibold text-ink">
                          {conversationLabel(conv, user.id)}
                        </span>
                      </div>
                      {conv.unread_count > 0 && (
                        <Badge tone="brand">{conv.unread_count}</Badge>
                      )}
                    </div>
                    <p className="mt-1 truncate text-xs text-ink-subtle">
                      {conv.last_message_preview ?? "No messages yet"}
                    </p>
                  </button>
                );
              })}
            </div>
          )}
        </Card>

        {/* Active thread */}
        <Card className="flex flex-col overflow-hidden">
          {!activeConv ? (
            <div className="flex flex-1 flex-col items-center justify-center p-10 text-center text-ink-subtle">
              <MessageSquare className="mb-3 h-10 w-10 opacity-40" />
              <p className="font-display text-base font-semibold text-ink">Select a conversation</p>
              <p className="mt-1 text-sm">Or start a new direct or group chat with your peers.</p>
            </div>
          ) : (
            <>
              <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
                <div>
                  <h2 className="font-display text-base font-bold text-ink">
                    {conversationLabel(activeConv, user.id)}
                  </h2>
                  <p className="text-xs text-ink-subtle">
                    {activeConv.members.length} participant(s)
                    {anyTyping ? " · Typing…" : ""}
                  </p>
                </div>
                {hasMore && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() =>
                      messages[0] && void loadMessages(activeConv.id, messages[0].created_at)
                    }
                  >
                    Load older
                  </Button>
                )}
              </div>

              <div className="flex-1 space-y-3 overflow-y-auto p-5">
                {messages.length === 0 ? (
                  <p className="py-10 text-center text-sm text-ink-subtle">
                    Say hello to start the conversation!
                  </p>
                ) : (
                  messages.map((msg) => {
                    const mine = msg.sender_id === user.id;
                    const readByOther =
                      mine &&
                      activeConv.members.some(
                        (m) => m.user_id !== user.id && m.last_read_message_id === msg.id,
                      );
                    return (
                      <motion.div
                        key={msg.id}
                        initial={{ opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0 }}
                        className={`flex flex-col ${mine ? "items-end" : "items-start"}`}
                      >
                        <div
                          className={`group max-w-[80%] rounded-2xl px-4 py-2.5 text-sm ${
                            mine
                              ? "bg-gradient-to-r from-brand-violet to-brand-blue text-white"
                              : "border border-line bg-surface-muted text-ink"
                          }`}
                        >
                          {!mine && activeConv.kind === "group" && (
                            <p className="mb-1 text-[11px] font-semibold opacity-75">
                              {msg.sender_display_name}
                            </p>
                          )}

                          {msg.is_deleted ? (
                            <p className="italic opacity-70">Message deleted</p>
                          ) : editingId === msg.id ? (
                            <div className="flex gap-2">
                              <input
                                value={editingText}
                                onChange={(e) => setEditingText(e.target.value)}
                                className="rounded-lg bg-surface px-2 py-1 text-xs text-ink"
                              />
                              <button
                                type="button"
                                onClick={() => void handleSaveEdit(msg.id)}
                                className="text-xs underline"
                              >
                                Save
                              </button>
                            </div>
                          ) : (
                            <p className="whitespace-pre-wrap break-words">{msg.content}</p>
                          )}

                          {msg.attachments.length > 0 && (
                            <div className="mt-2 space-y-1">
                              {msg.attachments.map((att) => (
                                <a
                                  key={att.id}
                                  href={att.url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="block truncate rounded-lg bg-black/15 px-2.5 py-1 text-xs underline"
                                >
                                  {att.filename}
                                </a>
                              ))}
                            </div>
                          )}
                        </div>

                        <div className="mt-1 flex items-center gap-2 text-[10px] text-ink-subtle">
                          <span>
                            {new Date(msg.created_at).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                            })}
                            {msg.edited_at ? " · edited" : ""}
                          </span>
                          {mine &&
                            (readByOther ? (
                              <CheckCheck className="h-3 w-3 text-brand-blue" />
                            ) : (
                              <Check className="h-3 w-3" />
                            ))}
                          {mine && !msg.is_deleted && (
                            <>
                              <button
                                type="button"
                                aria-label="Edit message"
                                onClick={() => {
                                  setEditingId(msg.id);
                                  setEditingText(msg.content);
                                }}
                                className="hover:text-ink"
                              >
                                <Edit3 className="h-3 w-3" />
                              </button>
                              <button
                                type="button"
                                aria-label="Delete message"
                                onClick={() => void handleDelete(msg.id)}
                                className="hover:text-status-error"
                              >
                                <Trash2 className="h-3 w-3" />
                              </button>
                            </>
                          )}
                        </div>
                      </motion.div>
                    );
                  })
                )}
              </div>

              <form onSubmit={handleSend} className="space-y-2 border-t border-line p-3">
                {pendingAttachments.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {pendingAttachments.map((a) => (
                      <Badge key={a.id} tone="brand">
                        {a.filename}
                      </Badge>
                    ))}
                  </div>
                )}
                <div className="flex items-center gap-2">
                  <input
                    ref={fileRef}
                    type="file"
                    accept="image/png,image/jpeg,image/webp,application/pdf,text/plain"
                    className="hidden"
                    onChange={(e) => void handleUploadFile(e.target.files?.[0])}
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => fileRef.current?.click()}
                    aria-label="Attach file"
                  >
                    <Paperclip className="h-4 w-4" />
                  </Button>
                  <input
                    value={draft}
                    onChange={(e) => {
                      setDraft(e.target.value);
                      notifyTyping();
                    }}
                    placeholder="Write a message…"
                    className="h-10 flex-1 rounded-xl border border-line bg-surface px-3.5 text-sm text-ink placeholder:text-ink-subtle focus:border-brand-violet focus:outline-none"
                  />
                  <Button type="submit" size="sm">
                    <Send className="h-4 w-4" />
                    Send
                  </Button>
                </div>
              </form>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
