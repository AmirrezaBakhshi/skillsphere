import { api } from "@/lib/api";

export type ChatMessage = {
  id: number;
  conversation_id: string;
  sender_id: string;
  sender_username: string;
  body: string;
  created_at: string;
};

export type Conversation = {
  id: string;
  participant_ids: string[];
  project_id: string | null;
  created_at: string;
  last_message: ChatMessage | null;
};

export async function startConversation(otherUserId: string): Promise<Conversation> {
  const { data } = await api.post<Conversation>("/chat/start/", { other_user_id: otherUserId });
  return data;
}

export async function fetchMyConversations(): Promise<Conversation[]> {
  const { data } = await api.get<Conversation[]>("/chat/mine/");
  return data;
}

export async function fetchMessages(conversationId: string): Promise<ChatMessage[]> {
  const { data } = await api.get<ChatMessage[]>(`/chat/${conversationId}/messages/`);
  return data;
}

export async function requestChatSocketTicket(): Promise<string> {
  const { data } = await api.post<{ ticket: string; expires_in: number }>("/chat/ws-ticket/", {});
  return data.ticket;
}

export function buildChatSocketUrl(conversationId: string, ticket: string): string {
  const httpBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
  const wsBase = httpBase.replace(/^http/, "ws").replace(/\/api\/v1$/, "");
  return `${wsBase}/ws/chat/${conversationId}/?ticket=${encodeURIComponent(ticket)}`;
}
