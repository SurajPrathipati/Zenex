import { apiRequest } from "@/lib/api";

export interface RoomParticipant {
  user_id: string;
  username: string;
  display_name: string;
  avatar_url: string | null;
  role: "host" | "co_host" | "participant";
  status: "joined" | "left" | "kicked" | "muted";
  joined_at: string;
  left_at: string | null;
  total_seconds: number;
}

export interface StudyRoom {
  id: string;
  slug: string;
  livekit_room_name: string;
  title: string;
  description: string | null;
  topic: string | null;
  visibility: "public" | "private";
  status: "active" | "ended";
  host_id: string;
  host_display_name: string;
  capacity: number;
  active_count: number;
  pomodoro_phase: "idle" | "focus" | "break";
  pomodoro_duration_seconds: number;
  pomodoro_ends_at: string | null;
  started_at: string;
  ended_at: string | null;
  is_joined: boolean;
  my_role: string | null;
  participants: RoomParticipant[];
}

export interface LiveKitTokenResponse {
  token: string;
  url: string;
  room_name: string;
  identity: string;
  role: string;
}

export interface RoomMessage {
  id: string;
  room_id: string;
  sender_id: string;
  sender_username: string;
  sender_display_name: string;
  content: string;
  created_at: string;
}

export interface RoomHistory {
  sessions: Array<{
    id: string;
    started_at: string;
    ended_at: string | null;
    peak_participants: number;
    webhook_event_count: number;
  }>;
  attendance: RoomParticipant[];
}

export const roomsApi = {
  list(params?: { q?: string; topic?: string; status?: "active" | "ended" }) {
    const query = new URLSearchParams();
    if (params?.q) query.set("q", params.q);
    if (params?.topic) query.set("topic", params.topic);
    if (params?.status) query.set("status", params.status);
    return apiRequest<StudyRoom[]>(`/api/v1/rooms?${query.toString()}`);
  },
  create(payload: {
    title: string;
    description?: string;
    topic?: string;
    visibility: "public" | "private";
    capacity: number;
  }) {
    return apiRequest<StudyRoom>("/api/v1/rooms", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  get(roomId: string) {
    return apiRequest<StudyRoom>(`/api/v1/rooms/${roomId}`);
  },
  join(roomId: string) {
    return apiRequest<StudyRoom>(`/api/v1/rooms/${roomId}/join`, { method: "POST" });
  },
  leave(roomId: string) {
    return apiRequest<StudyRoom>(`/api/v1/rooms/${roomId}/leave`, { method: "POST" });
  },
  endRoom(roomId: string) {
    return apiRequest<StudyRoom>(`/api/v1/rooms/${roomId}`, { method: "DELETE" });
  },
  reopenRoom(roomId: string) {
    return apiRequest<StudyRoom>(`/api/v1/rooms/${roomId}/reopen`, { method: "POST" });
  },
  getToken(roomId: string) {
    return apiRequest<LiveKitTokenResponse>(`/api/v1/rooms/${roomId}/token`, { method: "POST" });
  },
  controlPomodoro(roomId: string, action: "start_focus" | "start_break" | "reset", duration_minutes?: number) {
    return apiRequest<StudyRoom>(`/api/v1/rooms/${roomId}/pomodoro`, {
      method: "POST",
      body: JSON.stringify({ action, duration_minutes }),
    });
  },
  participantAction(roomId: string, userId: string, action: "promote" | "demote" | "kick" | "mute") {
    return apiRequest<StudyRoom>(`/api/v1/rooms/${roomId}/participants/${userId}/action`, {
      method: "POST",
      body: JSON.stringify({ action }),
    });
  },
  listMessages(roomId: string) {
    return apiRequest<RoomMessage[]>(`/api/v1/rooms/${roomId}/messages`);
  },
  postMessage(roomId: string, content: string) {
    return apiRequest<RoomMessage>(`/api/v1/rooms/${roomId}/messages`, {
      method: "POST",
      body: JSON.stringify({ content }),
    });
  },
  getHistory(roomId: string) {
    return apiRequest<RoomHistory>(`/api/v1/rooms/${roomId}/history`);
  },
};
