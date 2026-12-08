export type SupportedLanguage = "en" | "hi" | "kn";

export type MemoryCategory = "preference" | "contact_note" | "routine" | "instruction";

export type MemorySource = "manual" | "assistant_confirmed";

export type DeliveryChannel = "SMS" | "EMAIL";

export type DeliveryStatus = "QUEUED" | "SENT" | "LOGGED_DEV" | "FAILED";

export interface SuggestedMemoryCandidate {
  category: MemoryCategory;
  title: string;
  content: string;
  language: SupportedLanguage;
}

export interface AssistantActionLink {
  label: string;
  href: string;
}

export interface AssistantMessage {
  id: number;
  conversation_id: number;
  role: "user" | "assistant";
  content: string;
  language: SupportedLanguage | string;
  voice_used?: string | null;
  response_status: string;
  created_at: string;
}

export interface AssistantConversation {
  id: number;
  title: string;
  language: SupportedLanguage | string;
  message_count: number;
  last_message_preview?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AssistantChatRequest {
  conversation_id?: number;
  message: string;
  language: SupportedLanguage;
  voice_mode?: boolean;
  voice_used?: string;
}

export interface AssistantChatResponse {
  conversation_id: number;
  conversation_title: string;
  user_message: AssistantMessage;
  assistant_message: AssistantMessage;
  response_status: string;
  suggested_memory?: SuggestedMemoryCandidate | null;
  suggested_actions: AssistantActionLink[];
}

export interface VoiceOption {
  id: string;
  name: string;
  gender: string;
  language: string;
  description: string;
}

export type SpeechRecognitionStatus =
  | "idle"
  | "listening"
  | "processing"
  | "denied"
  | "unsupported"
  | "error";

export type AISpeakingStatus = "idle" | "speaking" | "interrupted";

export interface UserMemoryItem {
  id: number;
  user_id: number;
  category: MemoryCategory | string;
  title: string;
  content: string;
  language: SupportedLanguage | string;
  source: MemorySource | string;
  is_approved: boolean;
  created_at: string;
  updated_at: string;
}

export interface UserPreferencesSummary {
  preferred_language: string;
  preferred_voice: string;
  timezone: string;
  notification_preferences: string;
  allow_profile_sharing: boolean;
  auto_store_transcripts: boolean;
}

export interface MemoryOverviewResponse {
  memories: UserMemoryItem[];
  preferences: UserPreferencesSummary;
  privacy_policy_note: string;
}

export interface MemoryCreatePayload {
  category: MemoryCategory;
  title: string;
  content: string;
  language: SupportedLanguage;
  source?: MemorySource;
  explicit_confirmation: boolean;
}

export interface MemoryUpdatePayload {
  category?: MemoryCategory;
  title?: string;
  content?: string;
  language?: SupportedLanguage;
  is_approved?: boolean;
}

export interface CommunicationSendPayload {
  channel: DeliveryChannel;
  contact_id?: number;
  recipient?: string;
  subject?: string;
  content: string;
  language?: SupportedLanguage;
  confirmed: boolean;
}

export interface CommunicationDeliveryItem {
  id: number;
  user_id: number;
  contact_id?: number | null;
  contact_name?: string | null;
  channel: DeliveryChannel | string;
  recipient: string;
  subject?: string | null;
  message_preview: string;
  status: DeliveryStatus | string;
  provider: string;
  provider_message_id?: string | null;
  error_detail?: string | null;
  created_at: string;
  updated_at: string;
}

export interface CommunicationDeliverySummary {
  total: number;
  sent: number;
  logged_dev: number;
  failed: number;
  sms_count: number;
  email_count: number;
  smtp_configured?: boolean;
  sms_configured?: boolean;
}

export interface CommunicationDeliveryListResponse {
  summary: CommunicationDeliverySummary;
  items: CommunicationDeliveryItem[];
}

export interface DashboardNotificationItem {
  id: string;
  category: "CALL" | "SCHEDULE" | "DELIVERY" | "ASSISTANT" | string;
  severity: "info" | "success" | "warning" | "error" | string;
  title: string;
  message: string;
  timestamp: string;
  href: string;
}

export interface RecentConversationSummary {
  id: number;
  title: string;
  language: string;
  message_count: number;
  last_message_preview?: string | null;
  updated_at: string;
}

export interface AnalyticsSummaryResponse {
  total_calls_all_time: number;
  completion_rate_percent: number;
  average_duration_seconds: number;
  status_distribution: Array<{ status: string; count: number }>;
  language_distribution: Array<{ language: string; count: number }>;
  activity_trend: Array<{
    date: string;
    calls_scheduled: number;
    calls_completed: number;
    calls_failed: number;
  }>;
}
