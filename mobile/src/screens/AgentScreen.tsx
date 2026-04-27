import {
  useFocusEffect,
  useNavigation,
  useRoute,
  type RouteProp,
} from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  ActivityIndicator,
  FlatList,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { ChatMessage } from "../components/ChatMessage";
import { StatusPill } from "../components/StatusPill";
import { useAgentWebSocket } from "../hooks/useAgentWebSocket";
import { useAgentStore, type AgentMessage } from "../store/agentStore";

import type { RootStackParamList } from "./navigationTypes";

type Nav = NativeStackNavigationProp<RootStackParamList, "Agent">;
type Route = RouteProp<RootStackParamList, "Agent">;

export const AgentScreen: React.FC = () => {
  const navigation = useNavigation<Nav>();
  const route = useRoute<Route>();
  const { taskId, description } = route.params;

  const messages = useAgentStore((s) => s.messages);
  const currentPhase = useAgentStore((s) => s.currentPhase);
  const socketConnected = useAgentStore((s) => s.socketConnected);
  const waitingForApproval = useAgentStore((s) => s.waitingForApproval);
  const finalStatus = useAgentStore((s) => s.finalStatus);
  const reset = useAgentStore((s) => s.reset);

  // Reset on focus so each task open starts with a clean transcript.
  useFocusEffect(
    useCallback(() => {
      reset();
      return undefined;
    }, [reset]),
  );

  const { sendApprove, sendStop } = useAgentWebSocket(taskId, description);

  const [actionPending, setActionPending] = useState<"approve" | "stop" | null>(null);

  useEffect(() => {
    if (finalStatus) {
      setActionPending(null);
    }
  }, [finalStatus]);

  const onApprove = useCallback(() => {
    if (actionPending || !waitingForApproval) return;
    setActionPending("approve");
    sendApprove();
  }, [actionPending, sendApprove, waitingForApproval]);

  const onStop = useCallback(() => {
    if (actionPending || finalStatus) return;
    setActionPending("stop");
    sendStop();
  }, [actionPending, finalStatus, sendStop]);

  const renderItem = useCallback(
    ({ item }: { item: AgentMessage }) => <ChatMessage message={item} />,
    [],
  );

  const phaseLabel = useMemo(() => {
    if (finalStatus) return finalStatus;
    if (currentPhase) return currentPhase;
    return "connecting";
  }, [currentPhase, finalStatus]);

  return (
    <SafeAreaView style={styles.container} edges={["top", "left", "right"]}>
      <View style={styles.headerRow}>
        <TouchableOpacity onPress={() => navigation.goBack()} style={styles.backBtn}>
          <Text style={styles.backText}>{"< Back"}</Text>
        </TouchableOpacity>
        <View style={styles.headerCenter}>
          <Text style={styles.title}>Agent</Text>
          <View style={styles.phaseRow}>
            <StatusPill label={phaseLabel} phase={currentPhase} />
            <View
              style={[
                styles.dot,
                { backgroundColor: socketConnected ? "#10B981" : "#6B7280" },
              ]}
            />
            <Text style={styles.connText}>{socketConnected ? "live" : "offline"}</Text>
          </View>
        </View>
        <View style={styles.spacer} />
      </View>

      <View style={styles.descCard}>
        <Text style={styles.descLabel}>TASK</Text>
        <Text style={styles.descText}>{description}</Text>
      </View>

      <FlatList
        data={messages}
        inverted
        keyExtractor={(m) => m.id}
        renderItem={renderItem}
        contentContainerStyle={styles.list}
        ListEmptyComponent={
          <View style={styles.empty}>
            <ActivityIndicator color="#9CA3AF" />
            <Text style={styles.emptyText}>Waiting for the agent to start...</Text>
          </View>
        }
      />

      {waitingForApproval && !finalStatus ? (
        <View style={styles.actionsBar}>
          <TouchableOpacity
            style={[styles.actionBtn, styles.stopBtn, actionPending ? styles.disabled : null]}
            onPress={onStop}
            disabled={!!actionPending}
          >
            <Text style={styles.actionText}>
              {actionPending === "stop" ? "Stopping..." : "Stop"}
            </Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.actionBtn, styles.approveBtn, actionPending ? styles.disabled : null]}
            onPress={onApprove}
            disabled={!!actionPending}
          >
            <Text style={styles.actionText}>
              {actionPending === "approve" ? "Approving..." : "Approve & Send"}
            </Text>
          </TouchableOpacity>
        </View>
      ) : !finalStatus ? (
        <View style={styles.actionsBar}>
          <TouchableOpacity
            style={[styles.actionBtn, styles.stopBtn, actionPending ? styles.disabled : null]}
            onPress={onStop}
            disabled={!!actionPending}
          >
            <Text style={styles.actionText}>
              {actionPending === "stop" ? "Stopping..." : "Stop"}
            </Text>
          </TouchableOpacity>
        </View>
      ) : null}
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0B0F19" },
  headerRow: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 12,
    paddingTop: 4,
    paddingBottom: 8,
  },
  backBtn: { padding: 8, minWidth: 80 },
  backText: { color: "#93C5FD", fontSize: 14, fontWeight: "600" },
  headerCenter: { flex: 1, alignItems: "center" },
  spacer: { minWidth: 80 },
  title: { color: "#F9FAFB", fontSize: 18, fontWeight: "700" },
  phaseRow: { flexDirection: "row", alignItems: "center", marginTop: 4, gap: 6 },
  dot: { width: 8, height: 8, borderRadius: 4, marginLeft: 6 },
  connText: { color: "#9CA3AF", fontSize: 11 },
  descCard: {
    marginHorizontal: 16,
    marginBottom: 8,
    padding: 12,
    borderRadius: 12,
    backgroundColor: "#111827",
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: "#1F2937",
  },
  descLabel: { color: "#9CA3AF", fontSize: 11, marginBottom: 4, letterSpacing: 0.5 },
  descText: { color: "#E5E7EB", fontSize: 14 },
  list: { padding: 16, flexGrow: 1, justifyContent: "flex-end" },
  empty: { alignItems: "center", justifyContent: "center", padding: 32, gap: 12 },
  emptyText: { color: "#6B7280", fontSize: 13 },
  actionsBar: {
    flexDirection: "row",
    padding: 12,
    gap: 12,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: "#1F2937",
    backgroundColor: "#0B0F19",
  },
  actionBtn: {
    flex: 1,
    paddingVertical: 14,
    borderRadius: 12,
    alignItems: "center",
  },
  approveBtn: { backgroundColor: "#059669" },
  stopBtn: { backgroundColor: "#B91C1C" },
  disabled: { opacity: 0.5 },
  actionText: { color: "#F9FAFB", fontWeight: "700", fontSize: 14 },
});
