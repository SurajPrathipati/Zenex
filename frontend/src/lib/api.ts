export interface DependencyStatus {
  status: "ok" | "error";
  latency_ms: number | null;
  error: string | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  checks: {
    database: DependencyStatus;
    redis: DependencyStatus;
  };
}

export interface PlatformMetaResponse {
  name: string;
  tagline: string;
  version: string;
  environment: string;
  api_prefix: string;
  architecture: string;
  active_phase: string;
}

export interface Profile {
  id: string;
  user_id: string;
  display_name: string;
  bio: string | null;
  branch: string | null;
  institution: string | null;
  learning_goals: string | null;
  avatar_url: string | null;
  privacy_profile_visibility: "public" | "members" | "private";
  privacy_show_email: boolean;
  privacy_show_activity: boolean;
  updated_at: string;
}

export interface UserSummary {
  id: string;
  email: string;
  username: string;
  role: "learner" | "mentor" | "admin";
  status: "pending_verification" | "active" | "suspended" | "deactivated";
  is_email_verified: boolean;
  email_verified_at: string | null;
  last_login_at: string | null;
  created_at: string;
  profile: Profile;
}

export interface PublicProfile {
  username: string;
  display_name: string;
  role: string;
  bio: string | null;
  branch: string | null;
  institution: string | null;
  learning_goals: string | null;
  avatar_url: string | null;
  email: string | null;
  joined_at: string;
}

export interface SessionItem {
  id: string;
  user_agent: string | null;
  ip_address: string | null;
  created_at: string;
  last_used_at: string;
  expires_at: string;
  is_current: boolean;
}

export interface MessageResponse {
  message: string;
}

export interface ApiErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: unknown;
    request_id?: string;
  };
}

export class ApiClientError extends Error {
  status: number;
  code: string;
  requestId?: string;
  details?: unknown;

  constructor(
    message: string,
    status: number,
    code = "request_failed",
    requestId?: string,
    details?: unknown,
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const headers: HeadersInit = {
    Accept: "application/json",
    ...(isFormData ? {} : init?.body ? { "Content-Type": "application/json" } : {}),
    ...init?.headers,
  };

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers,
  });

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    let code = `http_${response.status}`;
    let requestId: string | undefined;
    let details: unknown;

    try {
      const data = (await response.json()) as ApiErrorEnvelope;
      if (data.error?.message) message = data.error.message;
      if (data.error?.code) code = data.error.code;
      requestId = data.error?.request_id;
      details = data.error?.details;
    } catch {
      // Ignore JSON parsing failure for non-JSON error bodies
    }

    throw new ApiClientError(message, response.status, code, requestId, details);
  }

  return (await response.json()) as T;
}

export function fetchHealth(signal?: AbortSignal) {
  return apiRequest<HealthResponse>("/api/v1/health", { signal });
}

export function fetchPlatformMeta(signal?: AbortSignal) {
  return apiRequest<PlatformMetaResponse>("/api/v1/meta", { signal });
}

export const authApi = {
  register(payload: {
    email: string;
    username: string;
    password: string;
    display_name: string;
    branch?: string;
  }) {
    return apiRequest<UserSummary>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  login(payload: { identifier: string; password: string }) {
    return apiRequest<UserSummary>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  refresh() {
    return apiRequest<UserSummary>("/api/v1/auth/refresh", { method: "POST" });
  },
  logout() {
    return apiRequest<MessageResponse>("/api/v1/auth/logout", { method: "POST" });
  },
  logoutAll() {
    return apiRequest<MessageResponse>("/api/v1/auth/logout-all", { method: "POST" });
  },
  me() {
    return apiRequest<UserSummary>("/api/v1/auth/me");
  },
  verifyEmail(token: string) {
    return apiRequest<UserSummary>("/api/v1/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    });
  },
  resendVerification(email: string) {
    return apiRequest<MessageResponse>("/api/v1/auth/verify-email/request", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },
  requestPasswordReset(email: string) {
    return apiRequest<MessageResponse>("/api/v1/auth/password-reset/request", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },
  confirmPasswordReset(token: string, new_password: string) {
    return apiRequest<MessageResponse>("/api/v1/auth/password-reset/confirm", {
      method: "POST",
      body: JSON.stringify({ token, new_password }),
    });
  },
  changePassword(current_password: string, new_password: string) {
    return apiRequest<MessageResponse>("/api/v1/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password, new_password }),
    });
  },
  listSessions() {
    return apiRequest<SessionItem[]>("/api/v1/auth/sessions");
  },
  revokeSession(sessionId: string) {
    return apiRequest<MessageResponse>(`/api/v1/auth/sessions/${sessionId}`, {
      method: "DELETE",
    });
  },
  updateProfile(payload: Partial<Omit<Profile, "id" | "user_id" | "avatar_url" | "updated_at">>) {
    return apiRequest<Profile>("/api/v1/users/me/profile", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  uploadAvatar(file: File) {
    const formData = new FormData();
    formData.append("file", file);
    return apiRequest<Profile>("/api/v1/users/me/avatar", {
      method: "POST",
      body: formData,
    });
  },
  removeAvatar() {
    return apiRequest<Profile>("/api/v1/users/me/avatar", {
      method: "DELETE",
    });
  },
  deactivateAccount(password: string) {
    return apiRequest<MessageResponse>("/api/v1/users/me/deactivate", {
      method: "POST",
      body: JSON.stringify({ password }),
    });
  },
  getPublicProfile(username: string) {
    return apiRequest<PublicProfile>(`/api/v1/users/${encodeURIComponent(username)}`);
  },
};
