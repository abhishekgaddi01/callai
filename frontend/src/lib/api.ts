const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ||
  (typeof window !== "undefined" ? "/api/v1" : "http://127.0.0.1:8000/api/v1");

export class ApiError extends Error {
  status: number;
  data: any;
  constructor(status: number, message: string, data?: any) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("callmate_token");
}

export function setStoredToken(token: string): void {
  if (typeof window !== "undefined") {
    localStorage.setItem("callmate_token", token);
  }
}

export function removeStoredToken(): void {
  if (typeof window !== "undefined") {
    localStorage.removeItem("callmate_token");
    localStorage.removeItem("callmate_user");
  }
}

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const url = endpoint.startsWith("http") ? endpoint : `${API_BASE}${endpoint}`;
  
  try {
    const res = await fetch(url, { ...options, headers });
    
    if (res.status === 204) {
      return {} as T;
    }
    
    const data = await res.json().catch(() => ({}));
    
    if (!res.ok) {
      const message = data.detail || `Request failed with status ${res.status}`;
      throw new ApiError(res.status, message, data);
    }
    
    return data as T;
  } catch (err: any) {
    if (err instanceof ApiError) throw err;
    throw new ApiError(500, err.message || "Network error. Please ensure the backend is running.");
  }
}

// API methods
export const api = {
  // Auth
  register: (data: any) => request<any>("/auth/register", { method: "POST", body: JSON.stringify(data) }),
  login: (data: any) => request<any>("/auth/login", { method: "POST", body: JSON.stringify(data) }),
  refresh: (refreshToken: string) => request<any>("/auth/refresh", { method: "POST", body: JSON.stringify({ refresh_token: refreshToken }) }),
  passwordReset: (data: any) => request<any>("/auth/password-reset", { method: "POST", body: JSON.stringify(data) }),

  // Profile
  getProfile: () => request<any>("/profile/me"),
  updateProfile: (data: any) => request<any>("/profile/me", { method: "PUT", body: JSON.stringify(data) }),

  // Contacts
  listContacts: (search?: string) => request<any[]>(`/contacts${search ? `?search=${encodeURIComponent(search)}` : ""}`),
  createContact: (data: any) => request<any>("/contacts", { method: "POST", body: JSON.stringify(data) }),
  getContact: (id: number) => request<any>(`/contacts/${id}`),
  updateContact: (id: number, data: any) => request<any>(`/contacts/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteContact: (id: number) => request<any>(`/contacts/${id}`, { method: "DELETE" }),

  // Messages & AI
  listMessages: () => request<any[]>("/messages"),
  createMessage: (data: any) => request<any>("/messages", { method: "POST", body: JSON.stringify(data) }),
  updateMessage: (id: number, data: any) => request<any>(`/messages/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteMessage: (id: number) => request<any>(`/messages/${id}`, { method: "DELETE" }),
  aiSuggest: (data: { intent_description: string; target_language?: string; tone?: string; recipient_name?: string }) =>
    request<any>("/messages/ai-suggest", { method: "POST", body: JSON.stringify(data) }),

  // Audio & Voices
  listVoices: () => request<any[]>("/audio/voices"),
  listAudioAssets: () => request<any[]>("/audio"),
  uploadAudio: (formData: FormData) => request<any>("/audio/upload", { method: "POST", body: formData }),
  deleteAudio: (id: number) => request<any>(`/audio/${id}`, { method: "DELETE" }),

  // Calls & Schedules
  getCallMetrics: () => request<any>("/calls/metrics"),
  listSchedules: (status?: string) => request<any[]>(`/calls/schedules${status ? `?status_filter=${status}` : ""}`),
  scheduleCall: (data: any) => request<any>("/calls/schedule", { method: "POST", body: JSON.stringify(data) }),
  cancelSchedule: (id: number) => request<any>(`/calls/schedules/${id}`, { method: "DELETE" }),
  listCallHistory: (params?: { status?: string; search?: string; limit?: number }) => {
    const q = new URLSearchParams();
    if (params?.status) q.append("status_filter", params.status);
    if (params?.search) q.append("search", params.search);
    if (params?.limit) q.append("limit", params.limit.toString());
    return request<any[]>(`/calls/history?${q.toString()}`);
  },
  retryCall: (callLogId: number) => request<any>(`/calls/history/${callLogId}/retry`, { method: "POST" }),

  // Admin
  getAdminMetrics: () => request<any>("/admin/metrics"),
  listUsers: (search?: string, role?: string, status?: string) => {
    const q = new URLSearchParams();
    if (search) q.append("search", search);
    if (role) q.append("role_filter", role);
    if (status) q.append("status_filter", status);
    return request<any[]>(`/admin/users?${q.toString()}`);
  },
  updateUserStatus: (userId: number, status: string, reason?: string) =>
    request<any>(`/admin/users/${userId}/status`, { method: "PUT", body: JSON.stringify({ status, reason }) }),
  updateUserRole: (userId: number, role: string) =>
    request<any>(`/admin/users/${userId}/role`, { method: "PUT", body: JSON.stringify({ role }) }),
  listAuditLogs: (limit: number = 100) => request<any[]>(`/admin/audit-logs?limit=${limit}`),
  listSettings: () => request<any[]>("/admin/settings"),
  updateSetting: (key: string, value: string, description?: string) =>
    request<any>(`/admin/settings/${encodeURIComponent(key)}`, { method: "PUT", body: JSON.stringify({ value, description }) }),

  // Analytics
  getAnalyticsSummary: () => request<any>("/analytics/summary"),
};
