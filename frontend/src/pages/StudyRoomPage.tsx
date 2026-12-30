import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  Room,
  RoomEvent,
  Track,
  type RemoteParticipant,
  type RemoteTrack,
  type RemoteTrackPublication,
} from "livekit-client";
import {
  AlertCircle,
  Clock,
  LogOut,
  Mic,
  MicOff,
  Monitor,
  PhoneOff,
  Send,
  Users,
  Video,
  VideoOff,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { useAuth } from "@/features/auth/AuthContext";
import { roomsApi, type RoomMessage, type StudyRoom } from "@/lib/roomsApi";

function formatClock(totalSeconds: number): string {
  const s = Math.max(0, totalSeconds);
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}

export function StudyRoomPage() {
  const { roomId = "" } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();

  const [room, setRoom] = useState<StudyRoom | null>(null);
  const [messages, setMessages] = useState<RoomMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [lkState, setLkState] = useState<"disconnected" | "connecting" | "connected" | "reconnecting">("disconnected");
  const [camOn, setCamOn] = useState(false);
  const [micOn, setMicOn] = useState(false);
  const [screenOn, setScreenOn] = useState(false);
  const [clockLeft, setClockLeft] = useState<number | null>(null);

  const lkRoomRef = useRef<Room | null>(null);
  const mediaGridRef = useRef<HTMLDivElement>(null);

  const refreshRoom = useCallback(async () => {
    try {
      const joined = await roomsApi.join(roomId);
      setRoom(joined);
      setMessages(await roomsApi.listMessages(roomId));
    } catch (err) {
      try {
        const data = await roomsApi.get(roomId);
        setRoom(data);
        setMessages(await roomsApi.listMessages(roomId));
      } catch {
        setError(err instanceof Error ? err.message : "Could not load study room.");
      }
    }
  }, [roomId]);

  useEffect(() => {
    void refreshRoom();
    const timer = window.setInterval(() => {
      void roomsApi.listMessages(roomId).then(setMessages).catch(() => {});
      void roomsApi.get(roomId).then(setRoom).catch(() => {});
    }, 5000);
    return () => window.clearInterval(timer);
  }, [roomId, refreshRoom]);

  // Synchronized Pomodoro countdown tick
  useEffect(() => {
    if (!room?.pomodoro_ends_at || room.pomodoro_phase === "idle") {
      setClockLeft(null);
      return;
    }
    const update = () => {
      const diff = Math.round((new Date(room.pomodoro_ends_at!).getTime() - Date.now()) / 1000);
      setClockLeft(Math.max(0, diff));
    };
    update();
    const id = window.setInterval(update, 1000);
    return () => window.clearInterval(id);
  }, [room?.pomodoro_ends_at, room?.pomodoro_phase]);

  function attachTrack(track: RemoteTrack, participant: RemoteParticipant) {
    const grid = mediaGridRef.current;
    if (!grid) return;
    if (track.kind === Track.Kind.Video) {
      const wrapper = document.createElement("div");
      wrapper.dataset.lkTrack = track.sid ?? participant.identity;
      wrapper.className = "relative overflow-hidden rounded-2xl border border-line bg-navy-900 aspect-video";
      const el = track.attach();
      el.className = "h-full w-full object-cover";
      const label = document.createElement("span");
      label.textContent = participant.name || participant.identity;
      label.className = "absolute bottom-2 left-2 rounded-lg bg-navy-950/75 px-2 py-0.5 text-xs text-white";
      wrapper.appendChild(el);
      wrapper.appendChild(label);
      grid.appendChild(wrapper);
    } else if (track.kind === Track.Kind.Audio) {
      const el = track.attach();
      el.dataset.lkTrack = track.sid ?? participant.identity;
      grid.appendChild(el);
    }
  }

  async function connectLiveKit() {
    setError(null);
    setLkState("connecting");
    try {
      const creds = await roomsApi.getToken(roomId);
      const lkRoom = new Room({ adaptiveStream: true, dynacast: true });
      lkRoomRef.current = lkRoom;

      lkRoom.on(RoomEvent.Reconnecting, () => setLkState("reconnecting"));
      lkRoom.on(RoomEvent.Reconnected, () => setLkState("connected"));
      lkRoom.on(RoomEvent.Disconnected, () => setLkState("disconnected"));
      lkRoom.on(RoomEvent.TrackSubscribed, (track: RemoteTrack, _pub: RemoteTrackPublication, participant: RemoteParticipant) => {
        attachTrack(track, participant);
      });
      lkRoom.on(RoomEvent.TrackUnsubscribed, (track) => {
        track.detach().forEach((el) => el.parentElement?.remove());
      });

      await lkRoom.connect(creds.url, creds.token);
      setLkState("connected");
    } catch (err) {
      setLkState("disconnected");
      setError(
        err instanceof Error
          ? `LiveKit connection failed: ${err.message}. Ensure the LiveKit server is running.`
          : "Could not connect to LiveKit.",
      );
    }
  }

  async function disconnectLiveKit() {
    await lkRoomRef.current?.disconnect();
    lkRoomRef.current = null;
    setLkState("disconnected");
    setCamOn(false);
    setMicOn(false);
    setScreenOn(false);
    if (mediaGridRef.current) mediaGridRef.current.innerHTML = "";
  }

  useEffect(() => {
    return () => {
      void lkRoomRef.current?.disconnect();
    };
  }, []);

  async function toggleCamera() {
    if (!lkRoomRef.current) return;
    const next = !camOn;
    await lkRoomRef.current.localParticipant.setCameraEnabled(next);
    setCamOn(next);
  }

  async function toggleMic() {
    if (!lkRoomRef.current) return;
    const next = !micOn;
    await lkRoomRef.current.localParticipant.setMicrophoneEnabled(next);
    setMicOn(next);
  }

  async function toggleScreen() {
    if (!lkRoomRef.current) return;
    const next = !screenOn;
    await lkRoomRef.current.localParticipant.setScreenShareEnabled(next);
    setScreenOn(next);
  }

  async function handleLeave() {
    await disconnectLiveKit();
    await roomsApi.leave(roomId);
    navigate("/rooms");
  }

  async function handleEndRoom() {
    await disconnectLiveKit();
    const ended = await roomsApi.endRoom(roomId);
    setRoom(ended);
  }

  async function handleSendChat(event: FormEvent) {
    event.preventDefault();
    if (!draft.trim()) return;
    const sent = await roomsApi.postMessage(roomId, draft.trim());
    setMessages((prev) => [...prev, sent]);
    setDraft("");
  }

  if (!room) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        {error ? (
          <Card className="p-6 text-sm text-ink">{error}</Card>
        ) : (
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-line border-t-brand-violet" />
        )}
      </div>
    );
  }

  const isHost = user?.id === room.host_id || room.my_role === "co_host";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="font-display text-2xl font-bold text-ink">{room.title}</h1>
            <Badge tone={room.status === "active" ? "ok" : "neutral"}>{room.status}</Badge>
            <Badge
              tone={
                lkState === "connected"
                  ? "ok"
                  : lkState === "connecting" || lkState === "reconnecting"
                    ? "warn"
                    : "neutral"
              }
            >
              LiveKit: {lkState}
            </Badge>
          </div>
          <p className="text-xs text-ink-muted">
            {room.topic ? `${room.topic} · ` : ""}
            {room.active_count}/{room.capacity} participants
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {room.status === "ended" && user?.id === room.host_id ? (
            <Button size="sm" onClick={() => void roomsApi.reopenRoom(room.id).then(setRoom)}>
              Reopen Room
            </Button>
          ) : (
            user?.id === room.host_id && (
              <Button variant="danger" size="sm" onClick={() => void handleEndRoom()}>
                <PhoneOff className="h-3.5 w-3.5" /> End Room
              </Button>
            )
          )}
          <Button variant="secondary" size="sm" onClick={() => void handleLeave()}>
            <LogOut className="h-3.5 w-3.5" /> Leave
          </Button>
        </div>
      </div>

      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-xl border border-status-error/30 bg-status-error/10 p-3 text-sm text-ink">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-status-error" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        {/* Stage + Controls */}
        <div className="space-y-4">
          <Card className="p-4">
            <div ref={mediaGridRef} className="grid min-h-[260px] gap-3 sm:grid-cols-2">
              {lkState !== "connected" && (
                <div className="col-span-full flex flex-col items-center justify-center rounded-2xl border border-dashed border-line bg-surface-muted/50 py-14 text-center">
                  <Video className="mb-3 h-10 w-10 text-ink-subtle opacity-60" />
                  <p className="font-display text-base font-semibold text-ink">
                    {lkState === "connecting" ? "Connecting to LiveKit media server…" : "Ready to join audio & video"}
                  </p>
                  <p className="mt-1 max-w-sm text-xs text-ink-muted">
                    Tokens are minted securely by FastAPI with your room permissions.
                  </p>
                  {room.status === "active" && (
                    <Button className="mt-4" onClick={() => void connectLiveKit()} disabled={lkState === "connecting"}>
                      Join Live Audio/Video
                    </Button>
                  )}
                </div>
              )}
            </div>

            {lkState === "connected" && (
              <div className="mt-4 flex flex-wrap items-center justify-center gap-2 border-t border-line pt-4">
                <Button variant={micOn ? "primary" : "secondary"} size="sm" onClick={() => void toggleMic()}>
                  {micOn ? <Mic className="h-4 w-4" /> : <MicOff className="h-4 w-4" />}
                  {micOn ? "Mic On" : "Mic Off"}
                </Button>
                <Button variant={camOn ? "primary" : "secondary"} size="sm" onClick={() => void toggleCamera()}>
                  {camOn ? <Video className="h-4 w-4" /> : <VideoOff className="h-4 w-4" />}
                  {camOn ? "Camera On" : "Camera Off"}
                </Button>
                <Button variant={screenOn ? "primary" : "secondary"} size="sm" onClick={() => void toggleScreen()}>
                  <Monitor className="h-4 w-4" />
                  {screenOn ? "Stop Share" : "Share Screen"}
                </Button>
                <Button variant="danger" size="sm" onClick={() => void disconnectLiveKit()}>
                  Disconnect Media
                </Button>
              </div>
            )}
          </Card>

          {/* Pomodoro */}
          <Card>
            <CardContent className="flex flex-wrap items-center justify-between gap-4 pt-6">
              <div className="flex items-center gap-3">
                <Clock className="h-6 w-6 text-brand-violet" />
                <div>
                  <p className="text-xs font-medium uppercase text-ink-subtle">
                    Pomodoro · {room.pomodoro_phase}
                  </p>
                  <p className="font-mono text-2xl font-bold text-ink">
                    {clockLeft !== null ? formatClock(clockLeft) : "25:00"}
                  </p>
                </div>
              </div>
              {isHost && (
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" onClick={() => void roomsApi.controlPomodoro(room.id, "start_focus", 25).then(setRoom)}>
                    Focus 25m
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => void roomsApi.controlPomodoro(room.id, "start_break", 5).then(setRoom)}>
                    Break 5m
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => void roomsApi.controlPomodoro(room.id, "reset").then(setRoom)}>
                    Reset
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Sidebar: Participants + Chat */}
        <div className="space-y-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <div className="flex items-center gap-2">
                <Users className="h-4 w-4 text-brand-blue" />
                <h2 className="font-display text-sm font-semibold">Participants</h2>
              </div>
              <Badge tone="neutral">{room.participants.length}</Badge>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {room.participants.map((p) => (
                <div key={p.user_id} className="flex items-center justify-between gap-2 rounded-lg bg-surface-muted/60 px-2.5 py-2">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-ink">{p.display_name}</p>
                    <p className="text-ink-subtle">
                      {p.role} · {p.status} · {Math.round(p.total_seconds / 60)}m
                    </p>
                  </div>
                  {isHost && p.user_id !== room.host_id && p.status !== "kicked" && (
                    <button
                      type="button"
                      onClick={() => void roomsApi.participantAction(room.id, p.user_id, "kick").then(setRoom)}
                      className="text-status-error hover:underline"
                    >
                      Kick
                    </button>
                  )}
                </div>
              ))}
            </CardContent>
          </Card>

          <Card className="flex h-[320px] flex-col">
            <CardHeader className="border-b border-line pb-2">
              <h2 className="font-display text-sm font-semibold">Room Chat</h2>
            </CardHeader>
            <div className="flex-1 space-y-2 overflow-y-auto p-3 text-xs">
              {messages.map((m) => (
                <div key={m.id}>
                  <span className="font-semibold text-ink">{m.sender_display_name}: </span>
                  <span className="text-ink-muted">{m.content}</span>
                </div>
              ))}
            </div>
            <form onSubmit={handleSendChat} className="flex gap-2 border-t border-line p-2.5">
              <input
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                placeholder="Message room…"
                className="h-9 flex-1 rounded-lg border border-line bg-surface px-2.5 text-xs text-ink"
              />
              <Button type="submit" size="sm">
                <Send className="h-3.5 w-3.5" />
              </Button>
            </form>
          </Card>
        </div>
      </div>
    </div>
  );
}
