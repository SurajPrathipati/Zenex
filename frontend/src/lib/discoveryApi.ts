import { apiRequest } from "@/lib/api";

export interface Skill {
  id: string;
  slug: string;
  name: string;
  category: string;
}

export interface UserSkill {
  id: string;
  skill_id: string;
  slug: string;
  name: string;
  category: string;
  kind: "learn" | "teach" | "interest";
  proficiency: "beginner" | "intermediate" | "advanced";
}

export interface LearningGoal {
  id: string;
  title: string;
  description: string | null;
  target_skill_id: string | null;
  target_skill_name: string | null;
  status: "active" | "completed" | "paused";
  created_at: string;
  updated_at: string;
}

export interface PeerPreferences {
  mode: "learn" | "teach" | "both";
  session_format: "chat" | "voice" | "video" | "any";
  availability_days: string[];
  availability_slots: string[];
  timezone: string;
  open_to_connections: boolean;
}

export interface CompatibilityBreakdown {
  total_score: number;
  teach_learn_score: number;
  shared_skills_score: number;
  goals_score: number;
  availability_score: number;
  branch_score: number;
  reasons: string[];
  matched_teach_for_you: string[];
  matched_learn_from_you: string[];
  shared_skills: string[];
  overlapping_days: string[];
  overlapping_slots: string[];
}

export interface PeerCard {
  user_id: string;
  username: string;
  display_name: string;
  role: string;
  bio: string | null;
  branch: string | null;
  institution: string | null;
  avatar_url: string | null;
  mode: string;
  session_format: string;
  availability_days: string[];
  availability_slots: string[];
  open_to_connections: boolean;
  skills: UserSkill[];
  goals: LearningGoal[];
  connection_status: "none" | "connected" | "outgoing_pending" | "incoming_pending";
  compatibility: CompatibilityBreakdown | null;
}

export interface PaginatedPeers {
  items: PeerCard[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PeerMiniSummary {
  user_id: string;
  username: string;
  display_name: string;
  branch: string | null;
  avatar_url: string | null;
}

export interface ConnectionRequestItem {
  id: string;
  sender: PeerMiniSummary;
  receiver: PeerMiniSummary;
  status: string;
  message: string | null;
  created_at: string;
  responded_at: string | null;
}

export interface ConnectionItem {
  id: string;
  peer: PeerMiniSummary;
  connected_at: string;
}

export interface BlockItem {
  id: string;
  blocked_user: PeerMiniSummary;
  reason: string | null;
  created_at: string;
}

export const discoveryApi = {
  listSkills(q?: string) {
    const qs = q ? `?q=${encodeURIComponent(q)}` : "";
    return apiRequest<Skill[]>(`/api/v1/skills${qs}`);
  },
  getMySkills() {
    return apiRequest<UserSkill[]>("/api/v1/discovery/me/skills");
  },
  replaceMySkills(
    skills: Array<{
      skill_id: string;
      kind: "learn" | "teach" | "interest";
      proficiency: "beginner" | "intermediate" | "advanced";
    }>,
  ) {
    return apiRequest<UserSkill[]>("/api/v1/discovery/me/skills", {
      method: "PUT",
      body: JSON.stringify({ skills }),
    });
  },
  listMyGoals() {
    return apiRequest<LearningGoal[]>("/api/v1/discovery/me/goals");
  },
  createGoal(payload: {
    title: string;
    description?: string;
    target_skill_id?: string | null;
    status?: "active" | "completed" | "paused";
  }) {
    return apiRequest<LearningGoal>("/api/v1/discovery/me/goals", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateGoal(
    goalId: string,
    payload: Partial<{
      title: string;
      description: string | null;
      status: "active" | "completed" | "paused";
    }>,
  ) {
    return apiRequest<LearningGoal>(`/api/v1/discovery/me/goals/${goalId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  deleteGoal(goalId: string) {
    return apiRequest<void>(`/api/v1/discovery/me/goals/${goalId}`, {
      method: "DELETE",
    });
  },
  getPreferences() {
    return apiRequest<PeerPreferences>("/api/v1/discovery/me/preferences");
  },
  updatePreferences(payload: PeerPreferences) {
    return apiRequest<PeerPreferences>("/api/v1/discovery/me/preferences", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },
  searchPeers(params: {
    q?: string;
    skill?: string;
    kind?: string;
    goal?: string;
    branch?: string;
    mode?: string;
    availability_day?: string;
    page?: number;
    page_size?: number;
  }) {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") query.set(k, String(v));
    });
    return apiRequest<PaginatedPeers>(`/api/v1/discovery/peers?${query.toString()}`);
  },
  getRecommendations(page = 1, pageSize = 12) {
    return apiRequest<PaginatedPeers>(
      `/api/v1/discovery/recommendations?page=${page}&page_size=${pageSize}`,
    );
  },
  recordInteraction(target_user_id: string, action: "view" | "dismiss", score_snapshot?: number) {
    return apiRequest<{ status: string }>("/api/v1/discovery/interactions", {
      method: "POST",
      body: JSON.stringify({ target_user_id, action, score_snapshot }),
    });
  },
  sendConnectionRequest(receiver_id: string, message?: string) {
    return apiRequest<ConnectionRequestItem>("/api/v1/connections/requests", {
      method: "POST",
      body: JSON.stringify({ receiver_id, message }),
    });
  },
  listConnectionRequests() {
    return apiRequest<{ incoming: ConnectionRequestItem[]; outgoing: ConnectionRequestItem[] }>(
      "/api/v1/connections/requests",
    );
  },
  respondConnectionRequest(requestId: string, decision: "accept" | "reject") {
    return apiRequest<ConnectionRequestItem>(`/api/v1/connections/requests/${requestId}/respond`, {
      method: "POST",
      body: JSON.stringify({ decision }),
    });
  },
  cancelConnectionRequest(requestId: string) {
    return apiRequest<void>(`/api/v1/connections/requests/${requestId}`, { method: "DELETE" });
  },
  listConnections() {
    return apiRequest<ConnectionItem[]>("/api/v1/connections");
  },
  removeConnection(peerUserId: string) {
    return apiRequest<void>(`/api/v1/connections/${peerUserId}`, { method: "DELETE" });
  },
  listBlocks() {
    return apiRequest<BlockItem[]>("/api/v1/safety/blocks");
  },
  blockUser(blocked_user_id: string, reason?: string) {
    return apiRequest<BlockItem>("/api/v1/safety/blocks", {
      method: "POST",
      body: JSON.stringify({ blocked_user_id, reason }),
    });
  },
  unblockUser(blockedUserId: string) {
    return apiRequest<void>(`/api/v1/safety/blocks/${blockedUserId}`, { method: "DELETE" });
  },
  reportUser(reported_user_id: string, reason: string, details?: string) {
    return apiRequest<{ id: string; status: string }>("/api/v1/safety/reports", {
      method: "POST",
      body: JSON.stringify({ reported_user_id, reason, details }),
    });
  },
};
