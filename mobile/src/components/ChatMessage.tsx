import React from "react";
import { StyleSheet, Text, View } from "react-native";

import type { AgentMessage } from "../store/agentStore";

import { StatusPill } from "./StatusPill";

interface ChatMessageProps {
  message: AgentMessage;
}

function formatTs(ts: string): string {
  try {
    const d = new Date(ts);
    return d.toLocaleTimeString();
  } catch {
    return "";
  }
}

export const ChatMessage: React.FC<ChatMessageProps> = ({ message }) => {
  const { type, text, phase, ts } = message;

  if (type === "draft") {
    return (
      <View style={[styles.bubble, styles.draftBubble]}>
        <View style={styles.headerRow}>
          <StatusPill label="draft" phase="drafting" />
          <Text style={styles.ts}>{formatTs(ts)}</Text>
        </View>
        <Text style={styles.draftText}>{text}</Text>
      </View>
    );
  }

  if (type === "final") {
    return (
      <View style={[styles.bubble, styles.finalBubble]}>
        <View style={styles.headerRow}>
          <StatusPill label="final" phase="success" />
          <Text style={styles.ts}>{formatTs(ts)}</Text>
        </View>
        <Text style={styles.body}>{text}</Text>
      </View>
    );
  }

  return (
    <View style={[styles.bubble, styles.statusBubble]}>
      <View style={styles.headerRow}>
        <StatusPill phase={phase} />
        <Text style={styles.ts}>{formatTs(ts)}</Text>
      </View>
      <Text style={styles.body}>{text}</Text>
    </View>
  );
};

const styles = StyleSheet.create({
  bubble: {
    padding: 12,
    borderRadius: 12,
    marginVertical: 6,
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: "#1F2937",
  },
  statusBubble: {
    backgroundColor: "#111827",
  },
  draftBubble: {
    backgroundColor: "#0F172A",
    borderColor: "#1D4ED8",
  },
  finalBubble: {
    backgroundColor: "#052e2b",
    borderColor: "#10B981",
  },
  headerRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 6,
  },
  ts: {
    fontSize: 11,
    color: "#6B7280",
  },
  body: {
    color: "#E5E7EB",
    fontSize: 14,
    lineHeight: 20,
  },
  draftText: {
    color: "#F9FAFB",
    fontSize: 14,
    lineHeight: 20,
    fontFamily: undefined,
  },
});
