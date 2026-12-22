export const API_BASE_URL =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ||
  "http://localhost:8000/api";

async function readError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // Use a stable fallback for non-JSON error responses.
  }
  return `Request failed (${response.status})`;
}

export type AuthUser = {
    id: string;
    name: string;
    email: string | null;
    phone: string | null;
    avatar_url: string | null;
    auth_provider: string;
};

export type UsageStatus = {
    free_words_remaining: number;
    subscription_status: string;
    subscription_active_until: string | null;
    price_inr: number;
    duration_days: number;
    generation_allowed: boolean;
};

export async function getCurrentUser(): Promise<AuthUser | null> {
    const response = await fetch(`${API_BASE_URL}/auth/me`, { credentials: "include" });
    if (response.status === 401) return null;
    if (!response.ok) throw new Error(await readError(response));
    return response.json();
}

export async function updateProfile(payload: { name?: string; avatar_url?: string }): Promise<AuthUser> {
    const response = await fetch(`${API_BASE_URL}/auth/me`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(payload),
    });
    if (!response.ok) throw new Error(await readError(response));
    return response.json();
}

export async function logout(): Promise<void> {
    const response = await fetch(`${API_BASE_URL}/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
    if (!response.ok) throw new Error(await readError(response));
}

export async function requestOtp(channel: "email" | "phone", recipient: string) {
    const response = await fetch(`${API_BASE_URL}/auth/otp/request`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ channel, recipient }),
    });
    if (!response.ok) throw new Error(await readError(response));
    return response.json();
}

export async function verifyOtp(channel: "email" | "phone", recipient: string, otp: string): Promise<AuthUser> {
    const response = await fetch(`${API_BASE_URL}/auth/otp/verify`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ channel, recipient, otp }),
    });
    if (!response.ok) throw new Error(await readError(response));
    return response.json();
}

export function googleLoginUrl(): string {
    return `${API_BASE_URL}/auth/google/login`;
}

export function appleLoginUrl(): string {
    return `${API_BASE_URL}/auth/apple/login`;
}

export async function getUsage(): Promise<UsageStatus> {
    const response = await fetch(`${API_BASE_URL}/billing/usage`, { credentials: "include" });
    if (!response.ok) throw new Error(await readError(response));
    return response.json();
}

export async function createPaymentOrder() {
    const response = await fetch(`${API_BASE_URL}/billing/create-order`, {
      method: "POST",
      credentials: "include",
    });
    if (!response.ok) throw new Error(await readError(response));
    return response.json();
}

export async function verifyPayment(payload: {
    razorpay_order_id: string;
    razorpay_payment_id: string;
    razorpay_signature: string;
  }) {
    const response = await fetch(`${API_BASE_URL}/billing/verify`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(payload),
    });
    if (!response.ok) throw new Error(await readError(response));
    return response.json();
}

export async function patchConversation(
  conversationId: string,
  payload: { objective: string; preferences: { style: string } },
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(await readError(response));
}

export async function renameConversation(conversationId: string, title: string): Promise<{ id: string; title: string }> {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  });
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export async function deleteConversation(conversationId: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}`, {
    method: "DELETE",
    credentials: "include",
  });
  if (!response.ok) throw new Error(await readError(response));
}

export async function updateSuggestionSelection(
  suggestionId: string,
  selected: boolean,
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/conversations/suggestions/${suggestionId}/selection`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ selected }),
    },
  );
  if (!response.ok) throw new Error(await readError(response));
}

export async function submitSuggestionFeedback(
  suggestionId: string,
  rating: number,
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/conversations/suggestions/${suggestionId}/feedback`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ rating }),
    },
  );
  if (!response.ok) throw new Error(await readError(response));
}

export type MemoryItem = {
  id: string;
  category: string;
  content: string;
  source: string;
  confidence: number;
};

export type StyleProfile = {
  language: string;
  sentence_length: string;
  emoji_usage: string;
  humor_style: string;
  flirting_style: string;
  vocabulary: string;
  manually_configured: boolean;
};

export async function getMemories(conversationId: string): Promise<MemoryItem[]> {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/memories`, { credentials: "include" });
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export async function createMemory(conversationId: string, content: string, category = "other"): Promise<MemoryItem> {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/memories`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ category, content, source: "manual", confidence: 100 }),
  });
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export async function updateMemory(conversationId: string, memoryId: string, content: string): Promise<MemoryItem> {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/memories/${memoryId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ content }),
  });
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export async function deleteMemory(conversationId: string, memoryId: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/memories/${memoryId}`, {
    method: "DELETE",
    credentials: "include",
  });
  if (!response.ok) throw new Error(await readError(response));
}

export async function getStyle(conversationId: string): Promise<StyleProfile> {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/style`, { credentials: "include" });
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export async function updateStyle(conversationId: string, payload: Partial<StyleProfile>): Promise<StyleProfile> {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/style`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export async function previewChatImport(conversationId: string, text: string, userLabel = "Me", personLabel = "Person") {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/imports/chat/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ text, user_label: userLabel, person_label: personLabel }),
  });
  if (!response.ok) throw new Error(await readError(response));
  return response.json() as Promise<{ messages: Array<{ role: "user" | "person"; content: string }> }>;
}

export async function previewScreenshotImport(conversationId: string, screenshots: string[]) {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/imports/screenshots/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ screenshots }),
  });
  if (!response.ok) throw new Error(await readError(response));
  return response.json() as Promise<{
    provider: string;
    messages: Array<{ role: "user" | "person"; content: string }>;
  }>;
}

export async function confirmConversationImport(conversationId: string, messages: Array<{ role: "user" | "person"; content: string }>) {
  const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/imports/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ messages }),
  });
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}
