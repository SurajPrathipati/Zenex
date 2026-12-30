import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Lock, Plus, Search, Users, Video } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { roomsApi, type StudyRoom } from "@/lib/roomsApi";

export function RoomsPage() {
  const navigate = useNavigate();
  const [rooms, setRooms] = useState<StudyRoom[]>([]);
  const [q, setQ] = useState("");
  const [topicFilter, setTopicFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [topic, setTopic] = useState("");
  const [visibility, setVisibility] = useState<"public" | "private">("public");
  const [capacity, setCapacity] = useState(12);

  const loadRooms = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setRooms(await roomsApi.list({ q, topic: topicFilter }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load study rooms.");
    } finally {
      setLoading(false);
    }
  }, [q, topicFilter]);

  useEffect(() => {
    void loadRooms();
  }, [loadRooms]);

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      const created = await roomsApi.create({
        title: title.trim(),
        description: description.trim() || undefined,
        topic: topic.trim() || undefined,
        visibility,
        capacity,
      });
      setTitle("");
      setDescription("");
      setTopic("");
      setShowCreate(false);
      navigate(`/rooms/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create room.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Study Rooms
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Join live LiveKit audio/video study rooms with shared Pomodoro timers and chat.
          </p>
        </div>
        <Button onClick={() => setShowCreate((v) => !v)}>
          <Plus className="h-4 w-4" />
          Create Room
        </Button>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink">
          {error}
        </div>
      )}

      {showCreate && (
        <Card elevated>
          <CardHeader>
            <h2 className="font-display text-lg font-semibold">Launch a Virtual Study Room</h2>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-2">
              <Input
                id="room-title"
                label="Room title"
                placeholder="e.g., Late-Night Algorithms Sprint"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
              />
              <Input
                id="room-topic"
                label="Topic"
                placeholder="e.g., Data Structures, OS, UPSC"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
              />
              <div className="sm:col-span-2">
                <Input
                  id="room-desc"
                  label="Description (optional)"
                  placeholder="Agenda, goals, or study format"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="room-vis" className="block text-sm font-medium text-ink">
                  Visibility
                </label>
                <select
                  id="room-vis"
                  value={visibility}
                  onChange={(e) => setVisibility(e.target.value as "public" | "private")}
                  className="h-10 w-full rounded-xl border border-line bg-surface px-3 text-sm text-ink"
                >
                  <option value="public">Public (discoverable by peers)</option>
                  <option value="private">Private (invite only)</option>
                </select>
              </div>
              <Input
                id="room-cap"
                label="Capacity"
                type="number"
                min={2}
                max={50}
                value={capacity}
                onChange={(e) => setCapacity(Number(e.target.value))}
              />
              <div className="flex gap-2 sm:col-span-2">
                <Button type="submit">Create &amp; Enter Room</Button>
                <Button type="button" variant="secondary" onClick={() => setShowCreate(false)}>
                  Cancel
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardContent className="grid gap-3 pt-6 sm:grid-cols-2">
          <div className="relative">
            <Input
              id="rooms-q"
              label="Search rooms"
              placeholder="Title or topic…"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
          <Input
            id="rooms-topic"
            label="Filter by topic"
            placeholder="e.g., Algorithms"
            value={topicFilter}
            onChange={(e) => setTopicFilter(e.target.value)}
          />
        </CardContent>
      </Card>

      {loading ? (
        <div className="flex min-h-[30vh] items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-line border-t-brand-violet" />
        </div>
      ) : rooms.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <Search className="mx-auto mb-2 h-8 w-8 text-ink-subtle opacity-50" />
            <p className="font-display text-lg font-semibold text-ink">No study rooms yet</p>
            <p className="mt-1 text-sm text-ink-muted">Create the first room to start a live session.</p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {rooms.map((room, idx) => (
            <motion.div
              key={room.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.03 }}
            >
              <Card className="flex h-full flex-col">
                <CardHeader className="space-y-2 pb-2">
                  <div className="flex items-center justify-between gap-2">
                    <Badge tone={room.status === "active" ? "ok" : "neutral"}>{room.status}</Badge>
                    {room.visibility === "private" && (
                      <Badge tone="warn">
                        <Lock className="h-3 w-3" /> Private
                      </Badge>
                    )}
                  </div>
                  <h3 className="font-display text-base font-bold text-ink">{room.title}</h3>
                  {room.topic && <p className="text-xs font-medium text-brand-violet">{room.topic}</p>}
                </CardHeader>
                <CardContent className="flex flex-1 flex-col justify-between gap-4">
                  <p className="line-clamp-2 text-sm text-ink-muted">
                    {room.description ?? `Hosted by ${room.host_display_name}`}
                  </p>
                  <div className="flex items-center justify-between border-t border-line pt-3">
                    <span className="inline-flex items-center gap-1.5 text-xs text-ink-subtle">
                      <Users className="h-3.5 w-3.5" />
                      {room.active_count} / {room.capacity}
                    </span>
                    <Button size="sm" onClick={() => navigate(`/rooms/${room.id}`)}>
                      <Video className="h-3.5 w-3.5" />
                      Enter
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          ))}
        </div>
      )}
    </div>
  );
}
