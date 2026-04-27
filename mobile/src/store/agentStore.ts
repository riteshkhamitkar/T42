import { create } from "zustand";

import type { AgentMessageType, AgentPhase } from "../types";

export interface AgentMessage {
  id: string;
  type: AgentMessageType;
  text: string;
  phase?: AgentPhase;
  ts: string;
}

interface AgentStoreState {
  messages: AgentMessage[];
  currentPhase?: AgentPhase;
  socketConnected: boolean;
  waitingForApproval: boolean;
  draftText?: string;
  finalStatus?: "success" | "cancelled" | "error";
  reset: () => void;
  addMessage: (msg: AgentMessage) => void;
  setSocketConnected: (v: boolean) => void;
  setWaitingForApproval: (v: boolean) => void;
  setDraftText: (text?: string) => void;
  setPhase: (phase?: AgentPhase) => void;
  setFinalStatus: (status?: "success" | "cancelled" | "error") => void;
}

export const useAgentStore = create<AgentStoreState>((set) => ({
  messages: [],
  currentPhase: undefined,
  socketConnected: false,
  waitingForApproval: false,
  draftText: undefined,
  finalStatus: undefined,
  reset: () =>
    set({
      messages: [],
      currentPhase: undefined,
      socketConnected: false,
      waitingForApproval: false,
      draftText: undefined,
      finalStatus: undefined,
    }),
  addMessage: (msg) => set((state) => ({ messages: [msg, ...state.messages] })),
  setSocketConnected: (v) => set({ socketConnected: v }),
  setWaitingForApproval: (v) => set({ waitingForApproval: v }),
  setDraftText: (text) => set({ draftText: text }),
  setPhase: (phase) => set({ currentPhase: phase }),
  setFinalStatus: (status) => set({ finalStatus: status }),
}));
