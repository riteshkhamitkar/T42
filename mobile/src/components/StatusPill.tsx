import React from "react";
import { StyleSheet, Text, View } from "react-native";

import type { AgentPhase, TaskStatus } from "../types";

type Tone = "neutral" | "info" | "warn" | "success" | "danger";

const STATUS_TONE: Record<TaskStatus, Tone> = {
  scheduled: "neutral",
  running: "info",
  waiting_approval: "warn",
  success: "success",
  cancelled: "neutral",
  error: "danger",
};

const PHASE_TONE: Record<AgentPhase, Tone> = {
  searching_vendors: "info",
  analyzing_pricing: "info",
  drafting: "info",
  self_review: "info",
  waiting_approval: "warn",
  executing: "info",
  success: "success",
  cancelled: "neutral",
  error: "danger",
};

const TONE_STYLES: Record<Tone, { bg: string; fg: string }> = {
  neutral: { bg: "#1F2937", fg: "#D1D5DB" },
  info: { bg: "#1E3A8A", fg: "#BFDBFE" },
  warn: { bg: "#78350F", fg: "#FDE68A" },
  success: { bg: "#064E3B", fg: "#A7F3D0" },
  danger: { bg: "#7F1D1D", fg: "#FCA5A5" },
};

function prettify(value: string): string {
  return value.replaceAll("_", " ");
}

interface StatusPillProps {
  status?: TaskStatus;
  phase?: AgentPhase;
  label?: string;
}

export const StatusPill: React.FC<StatusPillProps> = ({ status, phase, label }) => {
  const tone: Tone = status ? STATUS_TONE[status] : phase ? PHASE_TONE[phase] : "neutral";
  const text = label ?? status ?? phase ?? "idle";
  const { bg, fg } = TONE_STYLES[tone];

  return (
    <View style={[styles.pill, { backgroundColor: bg }]}>
      <Text style={[styles.text, { color: fg }]}>{prettify(text)}</Text>
    </View>
  );
};

const styles = StyleSheet.create({
  pill: {
    alignSelf: "flex-start",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
  },
  text: {
    fontSize: 12,
    fontWeight: "600",
    letterSpacing: 0.3,
    textTransform: "uppercase",
  },
});
