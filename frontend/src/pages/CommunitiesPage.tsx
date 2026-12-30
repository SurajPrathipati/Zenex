import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ArrowDown, ArrowUp, CheckCircle2, Flag, Globe, Lock, MessageCircle, Plus } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { apiRequest } from "@/lib/api";

interface Community {
  id: string;
  name: string;
  description: string | null;
  topic: string | null;
  visibility: "public" | "private";
  member_count: number;
  is_member: boolean;
  my_role: string | null;
}

interface Post {
  id: string;
  author_name: string;
  title: string;
  body: string;
  post_type: "discussion" | "question" | "resource";
  resource_url: string | null;
  accepted_comment_id: string | null;
  vote_score: number;
}

interface Comment {
  id: string;
  author_name: string;
  body: string;
  is_accepted: boolean;
  parent_comment_id: string | null;
}

export function CommunitiesPage() {
  const [communities, setCommunities] = useState<Community[]>([]);
  const [active, setActive] = useState<Community | null>(null);
  const [posts, setPosts] = useState<Post[]>([]);
  const [commentsByPost, setCommentsByPost] = useState<Record<string, Comment[]>>({});
  const [showCreate, setShowCreate] = useState(false);

  const [name, setName] = useState("");
  const [topic, setTopic] = useState("");
  const [visibility, setVisibility] = useState<"public" | "private">("public");
  const [postTitle, setPostTitle] = useState("");
  const [postBody, setPostBody] = useState("");
  const [postType, setPostType] = useState<"discussion" | "question" | "resource">("discussion");
  const [resourceUrl, setResourceUrl] = useState("");
  const [commentDraft, setCommentDraft] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadCommunities = useCallback(async () => {
    try {
      const list = await apiRequest<Community[]>("/api/v1/communities");
      setCommunities(list);
      if (!active && list.length > 0) setActive(list[0]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load communities.");
    }
  }, [active]);

  const loadPosts = useCallback(async (cid: string) => {
    try {
      setPosts(await apiRequest<Post[]>(`/api/v1/communities/${cid}/posts`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load posts.");
    }
  }, []);

  useEffect(() => {
    void loadCommunities();
  }, [loadCommunities]);

  useEffect(() => {
    if (active) void loadPosts(active.id);
  }, [active, loadPosts]);

  async function handleCreateCommunity(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const created = await apiRequest<Community>("/api/v1/communities", {
      method: "POST",
      body: JSON.stringify({ name, topic: topic || undefined, visibility }),
    });
    setName("");
    setTopic("");
    setShowCreate(false);
    await loadCommunities();
    setActive(created);
  }

  async function handleJoin(c: Community) {
    await apiRequest(`/api/v1/communities/${c.id}/join`, { method: "POST" });
    await loadCommunities();
    setActive({ ...c, is_member: true, my_role: "member" });
  }

  async function handleCreatePost(e: FormEvent) {
    e.preventDefault();
    if (!active) return;
    await apiRequest(`/api/v1/communities/${active.id}/posts`, {
      method: "POST",
      body: JSON.stringify({
        title: postTitle,
        body: postBody,
        post_type: postType,
        resource_url: resourceUrl || undefined,
      }),
    });
    setPostTitle("");
    setPostBody("");
    setResourceUrl("");
    await loadPosts(active.id);
  }

  async function handleVote(postId: string, value: 1 | -1) {
    await apiRequest(`/api/v1/communities/posts/${postId}/vote`, {
      method: "POST",
      body: JSON.stringify({ value }),
    });
    if (active) await loadPosts(active.id);
  }

  async function loadComments(postId: string) {
    const list = await apiRequest<Comment[]>(`/api/v1/communities/posts/${postId}/comments`);
    setCommentsByPost((prev) => ({ ...prev, [postId]: list }));
  }

  async function handleComment(postId: string) {
    const body = (commentDraft[postId] ?? "").trim();
    if (!body) return;
    await apiRequest(`/api/v1/communities/posts/${postId}/comments`, {
      method: "POST",
      body: JSON.stringify({ body }),
    });
    setCommentDraft((prev) => ({ ...prev, [postId]: "" }));
    await loadComments(postId);
  }

  async function handleAccept(postId: string, commentId: string) {
    await apiRequest(`/api/v1/communities/posts/${postId}/accept/${commentId}`, { method: "POST" });
    await loadComments(postId);
    if (active) await loadPosts(active.id);
  }

  async function handleReport(postId: string) {
    if (!active) return;
    await apiRequest(`/api/v1/communities/${active.id}/reports`, {
      method: "POST",
      body: JSON.stringify({ target_type: "post", target_id: postId, reason: "Flagged for moderation review" }),
    });
    setNotice("Report submitted to moderators.");
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Communities
          </h1>
          <p className="text-sm text-ink-muted">
            Topic communities for discussions, Q&amp;A with accepted answers, and shared resources.
          </p>
        </div>
        <Button onClick={() => setShowCreate((v) => !v)}>
          <Plus className="h-4 w-4" /> New Community
        </Button>
      </div>

      {notice && (
        <div className="rounded-xl border border-status-ok/30 bg-status-ok/10 p-3 text-sm text-ink">{notice}</div>
      )}
      {error && (
        <div role="alert" className="rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink">{error}</div>
      )}

      {showCreate && (
        <Card>
          <CardContent className="pt-6">
            <form onSubmit={handleCreateCommunity} className="grid gap-3 sm:grid-cols-3">
              <Input id="comm-name" placeholder="Community name" value={name} onChange={(e) => setName(e.target.value)} required />
              <Input id="comm-topic" placeholder="Topic (e.g., DSA)" value={topic} onChange={(e) => setTopic(e.target.value)} />
              <select
                value={visibility}
                onChange={(e) => setVisibility(e.target.value as "public" | "private")}
                className="h-10 rounded-xl border border-line bg-surface px-3 text-sm text-ink"
              >
                <option value="public">Public</option>
                <option value="private">Private</option>
              </select>
              <Button type="submit" className="sm:col-span-3 sm:w-fit">Create Community</Button>
            </form>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-4 lg:grid-cols-[270px_1fr]">
        <Card className="h-fit space-y-1 p-2">
          {communities.length === 0 ? (
            <p className="p-4 text-center text-xs text-ink-subtle">No communities yet.</p>
          ) : (
            communities.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setActive(c)}
                className={`w-full rounded-xl p-3 text-left transition-colors ${
                  active?.id === c.id ? "border border-brand-violet/25 bg-brand-violet/10" : "hover:bg-surface-muted"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-semibold text-ink">{c.name}</span>
                  {c.visibility === "private" ? <Lock className="h-3.5 w-3.5 text-ink-subtle" /> : <Globe className="h-3.5 w-3.5 text-ink-subtle" />}
                </div>
                <p className="mt-0.5 text-xs text-ink-subtle">
                  {c.topic ? `${c.topic} · ` : ""}{c.member_count} member(s)
                </p>
              </button>
            ))
          )}
        </Card>

        <div className="space-y-4">
          {active && (
            <>
              <Card>
                <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="font-display text-xl font-bold text-ink">{active.name}</h2>
                    <p className="text-xs text-ink-muted">{active.description ?? active.topic ?? "Peer learning community"}</p>
                  </div>
                  {!active.is_member && active.visibility === "public" && (
                    <Button size="sm" onClick={() => void handleJoin(active)}>Join Community</Button>
                  )}
                </CardHeader>
                {active.is_member && (
                  <CardContent>
                    <form onSubmit={handleCreatePost} className="space-y-3 border-t border-line pt-4">
                      <div className="grid gap-3 sm:grid-cols-[1fr_140px]">
                        <Input id="post-title" placeholder="Post title" value={postTitle} onChange={(e) => setPostTitle(e.target.value)} required />
                        <select
                          value={postType}
                          onChange={(e) => setPostType(e.target.value as "discussion" | "question" | "resource")}
                          className="h-10 rounded-xl border border-line bg-surface px-3 text-sm text-ink"
                        >
                          <option value="discussion">Discussion</option>
                          <option value="question">Question</option>
                          <option value="resource">Resource</option>
                        </select>
                      </div>
                      <textarea
                        rows={2}
                        placeholder="Share your thoughts, question, or study resource…"
                        value={postBody}
                        onChange={(e) => setPostBody(e.target.value)}
                        required
                        className="w-full rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink"
                      />
                      {postType === "resource" && (
                        <Input id="post-url" placeholder="https://..." value={resourceUrl} onChange={(e) => setResourceUrl(e.target.value)} />
                      )}
                      <Button type="submit" size="sm">Publish Post</Button>
                    </form>
                  </CardContent>
                )}
              </Card>

              {posts.map((post) => {
                const comments = commentsByPost[post.id];
                return (
                  <Card key={post.id}>
                    <CardContent className="space-y-3 pt-6">
                      <div className="flex items-start gap-3">
                        <div className="flex flex-col items-center gap-0.5">
                          <button type="button" onClick={() => void handleVote(post.id, 1)} className="text-ink-subtle hover:text-brand-violet">
                            <ArrowUp className="h-4 w-4" />
                          </button>
                          <span className="font-mono text-xs font-bold text-ink">{post.vote_score}</span>
                          <button type="button" onClick={() => void handleVote(post.id, -1)} className="text-ink-subtle hover:text-status-error">
                            <ArrowDown className="h-4 w-4" />
                          </button>
                        </div>
                        <div className="flex-1 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="font-display text-base font-bold text-ink">{post.title}</h3>
                            <Badge tone={post.post_type === "question" ? "brand" : "neutral"}>{post.post_type}</Badge>
                            {post.accepted_comment_id && <Badge tone="ok"><CheckCircle2 className="h-3 w-3" /> Solved</Badge>}
                          </div>
                          <p className="text-xs text-ink-subtle">by {post.author_name}</p>
                          <p className="text-sm text-ink-muted">{post.body}</p>
                          {post.resource_url && (
                            <a href={post.resource_url} target="_blank" rel="noreferrer" className="text-xs font-medium text-brand-blue underline">
                              {post.resource_url}
                            </a>
                          )}
                          <div className="flex gap-3 pt-2 text-xs">
                            <button type="button" onClick={() => void loadComments(post.id)} className="inline-flex items-center gap-1 text-ink-muted hover:text-ink">
                              <MessageCircle className="h-3.5 w-3.5" /> Comments
                            </button>
                            <button type="button" onClick={() => void handleReport(post.id)} className="inline-flex items-center gap-1 text-ink-subtle hover:text-status-warn">
                              <Flag className="h-3.5 w-3.5" /> Report
                            </button>
                          </div>
                        </div>
                      </div>

                      {comments && (
                        <div className="space-y-2 border-t border-line pt-3 pl-7">
                          {comments.map((cm) => (
                            <div key={cm.id} className="flex items-start justify-between gap-2 rounded-lg bg-surface-muted/60 p-2.5 text-xs">
                              <div>
                                <span className="font-semibold text-ink">{cm.author_name}: </span>
                                <span className="text-ink-muted">{cm.body}</span>
                                {cm.is_accepted && <Badge tone="ok" className="ml-2">Accepted</Badge>}
                              </div>
                              {!cm.is_accepted && post.post_type === "question" && (
                                <button type="button" onClick={() => void handleAccept(post.id, cm.id)} className="shrink-0 text-status-ok hover:underline">
                                  Accept
                                </button>
                              )}
                            </div>
                          ))}
                          <div className="flex gap-2">
                            <input
                              value={commentDraft[post.id] ?? ""}
                              onChange={(e) => setCommentDraft((p) => ({ ...p, [post.id]: e.target.value }))}
                              placeholder="Write a reply…"
                              className="h-8 flex-1 rounded-lg border border-line bg-surface px-2.5 text-xs text-ink"
                            />
                            <Button size="sm" onClick={() => void handleComment(post.id)}>Reply</Button>
                          </div>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                );
              })}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
