import { nanoid } from "nanoid/non-secure";
import { useEffect, useRef } from "react";
import { AppState, type AppStateStatus } from "react-native";

import { useAgentStore } from "../store/agentStore";
import { useTaskStore } from "../store/taskStore";
import type {
  AgentClientMessage,
  AgentPhase,
  AgentServerMessage,
} from "../types";

const WS_URL = process.env.EXPO_PUBLIC_BACKEND_WS_URL as string | undefined;

interface UseAgentWebSocketResult {
  sendApprove: () => void;
  sendStop: () => void;
  disconnect: () => void;
}

export function useAgentWebSocket(taskId: string, description: string): UseAgentWebSocketResult {
  const wsRef = useRef<WebSocket | null>(null);
  const initSentRef = useRef<boolean>(false);

  const addMessage = useAgentStore((s) => s.addMessage);
  const setSocketConnected = useAgentStore((s) => s.setSocketConnected);
  const setWaitingForApproval = useAgentStore((s) => s.setWaitingForApproval);
  const setDraftText = useAgentStore((s) => s.setDraftText);
  const setPhase = useAgentStore((s) => s.setPhase);
  const setFinalStatus = useAgentStore((s) => s.setFinalStatus);

  const updateTaskStatus = useTaskStore((s) => s.updateTaskStatus);

  useEffect(() => {
    if (!WS_URL) {
      console.warn("EXPO_PUBLIC_BACKEND_WS_URL is not set; WebSocket will not connect.");
      return;
    }

    const url = `${WS_URL}/v1/agent/connect?task_id=${encodeURIComponent(taskId)}`;
    const ws = new WebSocket(url);
    wsRef.current = ws;
    initSentRef.current = false;

    ws.onopen = () => {
      setSocketConnected(true);
      const initMsg: AgentClientMessage = {
        type: "init",
        task_id: taskId,
        description,
      };
      ws.send(JSON.stringify(initMsg));
      initSentRef.current = true;
    };

    ws.onmessage = (event) => {
      let data: AgentServerMessage;
      try {
        data = JSON.parse(String(event.data)) as AgentServerMessage;
      } catch (err) {
        console.warn("Failed to parse WS message:", err);
        return;
      }

      const ts = "ts" in data && data.ts ? data.ts : new Date().toISOString();

      if (data.type === "status") {
        const phase = data.phase as AgentPhase;
        setPhase(phase);
        if (
          phase === "drafting" ||
          phase === "self_review" ||
          phase === "executing" ||
          phase === "searching_vendors" ||
          phase === "analyzing_pricing"
        ) {
          updateTaskStatus(taskId, "running");
        }
        if (phase === "waiting_approval") {
          setWaitingForApproval(true);
          updateTaskStatus(taskId, "waiting_approval");
        }
        addMessage({
          id: nanoid(),
          type: "status",
          text: data.message,
          phase,
          ts,
        });
      } else if (data.type === "draft") {
        setDraftText(data.draft_text);
        setWaitingForApproval(true);
        updateTaskStatus(taskId, "waiting_approval");
        addMessage({
          id: nanoid(),
          type: "draft",
          text: data.draft_text,
          ts,
        });
      } else if (data.type === "final") {
        updateTaskStatus(taskId, data.status);
        setWaitingForApproval(false);
        setFinalStatus(data.status);
        setPhase(data.status === "success" ? "success" : data.status);
        addMessage({
          id: nanoid(),
          type: "final",
          text: data.message,
          ts,
        });
      }
    };

    ws.onerror = (err) => {
      console.warn("Agent WS error", err);
      setSocketConnected(false);
    };

    ws.onclose = () => {
      setSocketConnected(false);
    };

    const appStateListener = AppState.addEventListener("change", (state: AppStateStatus) => {
      if (state !== "active") {
        try {
          ws.close();
        } catch {
          // Already closed.
        }
      }
    });

    return () => {
      appStateListener.remove();
      try {
        ws.close();
      } catch {
        // ignore
      }
      wsRef.current = null;
    };
  }, [
    taskId,
    description,
    addMessage,
    setSocketConnected,
    setWaitingForApproval,
    setDraftText,
    setPhase,
    setFinalStatus,
    updateTaskStatus,
  ]);

  const sendApprove = (): void => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      return;
    }
    const msg: AgentClientMessage = { type: "approve", task_id: taskId };
    ws.send(JSON.stringify(msg));
  };

  const sendStop = (): void => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      return;
    }
    const msg: AgentClientMessage = { type: "stop", task_id: taskId };
    ws.send(JSON.stringify(msg));
  };

  const disconnect = (): void => {
    const ws = wsRef.current;
    if (ws) {
      try {
        ws.close();
      } catch {
        // ignore
      }
      wsRef.current = null;
    }
  };

  return { sendApprove, sendStop, disconnect };
}
