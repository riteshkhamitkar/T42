export type TaskStatus =
  | "scheduled"
  | "running"
  | "waiting_approval"
  | "success"
  | "cancelled"
  | "error";

export interface Task {
  id: string;
  description: string;
  status: TaskStatus;
  created_at: string;
  updated_at: string;
  last_error?: string | null;
}

export type AgentPhase =
  | "searching_vendors"
  | "analyzing_pricing"
  | "drafting"
  | "self_review"
  | "waiting_approval"
  | "executing"
  | "success"
  | "cancelled"
  | "error";

export type AgentMessageType = "status" | "draft" | "final";

export interface AgentStatusServerMessage {
  type: "status";
  task_id: string;
  phase: AgentPhase;
  message: string;
  ts: string;
}

export interface AgentDraftServerMessage {
  type: "draft";
  task_id: string;
  draft_text: string;
  ts: string;
}

export interface AgentFinalServerMessage {
  type: "final";
  task_id: string;
  status: "success" | "cancelled" | "error";
  message: string;
  ts: string;
}

export type AgentServerMessage =
  | AgentStatusServerMessage
  | AgentDraftServerMessage
  | AgentFinalServerMessage;

export interface AgentInitClientMessage {
  type: "init";
  task_id: string;
  description: string;
}

export interface AgentApproveClientMessage {
  type: "approve";
  task_id: string;
}

export interface AgentStopClientMessage {
  type: "stop";
  task_id: string;
}

export type AgentClientMessage =
  | AgentInitClientMessage
  | AgentApproveClientMessage
  | AgentStopClientMessage;
