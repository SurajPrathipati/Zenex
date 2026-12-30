import { apiRequest } from "@/lib/api";

export interface ChatMember {
  user_id: string;
  username: string;
  display_name: string;
  avatar_url: string | null;
  role: string;
  is_online: boolean;
  last_read_message_id: string | null;
  last_read_at: string | null;
}

export interface ChatAttachment {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  url: string;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  sender_id: string;
  sender_username: string;
  sender_display_name: string;
  client_message_id: string | null;
  content: string;
  is_deleted: boolean;
  edited_at: string | null;
  deleted_at: string | null;
  created_at: string;
  attachments: ChatAttachment[];
}

export interface Conversation {
  id: string;
  kind: "direct" | "group";
  title: string | null;
  last_message_at: string | null;
  last_message_preview: string | null;
  unread_count: number;
  members: ChatMember[];
  created_at: string;
}

export interface NotificationItem {
  id: string;
  kind: string;
  title: string;
  body: string;
  payload_json: Record<string, unknown> | null;
  read_at: string | null;
  created_at: string;
}

export const messagingApi = {
  listConversations() {
    return apiRequest<Conversation[]>("/api/v1/messaging/conversations");
  },
  startDirect(peer_user_id: string) {
    return apiRequest<Conversation>("/api/v1/messaging/conversations/direct", {
      method: "POST",
      body: JSON.stringify({ peer_user_id }),
    });
  },
  createGroup(title: string, member_user_ids: string[]) {
    return apiRequest<Conversation>("/api/v1/messaging/conversations/group", {
      method: "POST",
      body: JSON.stringify({ title, member_user_ids }),
    });
  },
  listMessages(conversationId: string, params?: { limit?: number; before?: string; after?: string }) {
    const q = new URLSearchParams();
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.before) q.set("before", params.before);
    if (params?.after) q.set("after", params.after);
    return apiRequest<{ items: ChatMessage[]; has_more: boolean }>(
      `/api/v1/messaging/conversations/${conversationId}/messages?${q.toString()}`,
    );
  },
  sendMessage(
    conversationId: string,
    payload: { content: string; client_message_id?: string; attachment_ids?: string[] },
  ) {
    return apiRequest<ChatMessage>(`/api/v1/messaging/conversations/${conversationId}/messages`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  editMessage(conversationId: string, messageId: string, content: string) {
    return apiRequest<ChatMessage>(
      `/api/v1/messaging/conversations/${conversationId}/messages/${messageId}`,
      { method: "PATCH", body: JSON.stringify({ content }) },
    );
  },
  deleteMessage(conversationId: string, messageId: string) {
    return apiRequest<ChatMessage>(
      `/api/v1/messaging/conversations/${conversationId}/messages/${messageId}`,
      { method: "DELETE" },
    );
  },
  markRead(conversationId: string, message_id: string) {
    return apiRequest<{ status: string }>(`/api/v1/messaging/conversations/${conversationId}/read`, {
      method: "POST",
      body: JSON.stringify({ message_id }),
    });
  },
  uploadAttachment(conversationId: string, file: File) {
    const formData = new FormData();
    formData.append("file", file);
    return apiRequest<ChatAttachment>(
      `/api/v1/messaging/conversations/${conversationId}/attachments`,
      { method: "POST", body: formData },
    );
  },
  listNotifications() {
    return apiRequest<NotificationItem[]>("/api/v1/messaging/notifications");
  },
  markNotificationsRead() {
    return apiRequest<{ status: string }>("/api/v1/messaging/notifications/read-all", {
      method: "POST",
    });
  },
};

export function buildWebSocketUrl(): string {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/api/v1/messaging/ws`;
}
