import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { useNavigation } from "@react-navigation/native";
import { nanoid } from "nanoid/non-secure";
import React, { useCallback, useEffect, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  RefreshControl,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { StatusPill } from "../components/StatusPill";
import { createTask, listTasks } from "../services/api";
import { useTaskStore } from "../store/taskStore";
import type { Task } from "../types";

import type { RootStackParamList } from "./navigationTypes";

type Nav = NativeStackNavigationProp<RootStackParamList, "Tasks">;

export const TasksScreen: React.FC = () => {
  const navigation = useNavigation<Nav>();
  const tasks = useTaskStore((s) => s.tasks);
  const setTasks = useTaskStore((s) => s.setTasks);
  const upsertTask = useTaskStore((s) => s.upsertTask);
  const replaceTask = useTaskStore((s) => s.replaceTask);
  const removeTask = useTaskStore((s) => s.removeTask);
  const setSelectedTask = useTaskStore((s) => s.setSelectedTask);

  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const data = await listTasks();
      // Preserve any in-flight optimistic placeholders (`temp-...` ids).
      const pending = useTaskStore
        .getState()
        .tasks.filter((t) => t.id.startsWith("temp-"));
      setTasks([...pending, ...data]);
    } catch (err) {
      console.warn("Failed to list tasks:", err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [setTasks]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSubmit = useCallback(async () => {
    const trimmed = description.trim();
    if (!trimmed || submitting) return;

    setSubmitting(true);

    // --- Optimistic UI ---
    // Add the task to the local list with status="scheduled" *immediately*,
    // before the API call returns. We use a `temp-` prefixed id and reconcile
    // it once the server replies.
    const idempotencyKey = nanoid();
    const tempId = `temp-${idempotencyKey}`;
    const nowIso = new Date().toISOString();
    const optimisticTask: Task = {
      id: tempId,
      description: trimmed,
      status: "scheduled",
      created_at: nowIso,
      updated_at: nowIso,
      last_error: null,
    };
    upsertTask(optimisticTask);
    setSelectedTask(tempId);
    setDescription("");

    try {
      const created = await createTask(trimmed, idempotencyKey);
      replaceTask(tempId, created);
      setSelectedTask(created.id);
      navigation.navigate("Agent", {
        taskId: created.id,
        description: created.description,
      });
    } catch (err) {
      console.warn("createTask failed:", err);
      // Rollback the optimistic insert.
      removeTask(tempId);
      Alert.alert("Failed to create task", "Check your backend connection and try again.");
    } finally {
      setSubmitting(false);
    }
  }, [
    description,
    navigation,
    removeTask,
    replaceTask,
    setSelectedTask,
    submitting,
    upsertTask,
  ]);

  const renderItem = useCallback(
    ({ item }: { item: Task }) => {
      const isOptimistic = item.id.startsWith("temp-");
      return (
        <TouchableOpacity
          style={[styles.taskCard, isOptimistic ? styles.taskCardOptimistic : null]}
          disabled={isOptimistic}
          activeOpacity={isOptimistic ? 1 : 0.7}
          onPress={() => {
            setSelectedTask(item.id);
            navigation.navigate("Agent", {
              taskId: item.id,
              description: item.description,
            });
          }}
        >
          <View style={styles.taskHeader}>
            <StatusPill status={item.status} />
            <Text style={styles.taskTime}>
              {isOptimistic ? "saving..." : new Date(item.created_at).toLocaleString()}
            </Text>
          </View>
          <Text style={styles.taskDesc} numberOfLines={3}>
            {item.description}
          </Text>
        </TouchableOpacity>
      );
    },
    [navigation, setSelectedTask],
  );

  return (
    <SafeAreaView style={styles.container} edges={["top", "left", "right"]}>
      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <View style={styles.header}>
          <Text style={styles.title}>TryAngle42</Text>
          <Text style={styles.subtitle}>Agentic outreach tasks</Text>
        </View>

        <View style={styles.inputCard}>
          <Text style={styles.label}>New task</Text>
          <TextInput
            style={styles.input}
            multiline
            placeholder="e.g. Research 3 caterers in Bangalore for a 50-person event and draft outreach."
            placeholderTextColor="#6B7280"
            value={description}
            onChangeText={setDescription}
            editable={!submitting}
          />
          <TouchableOpacity
            style={[styles.button, submitting || !description.trim() ? styles.buttonDisabled : null]}
            onPress={handleSubmit}
            disabled={submitting || !description.trim()}
          >
            {submitting ? (
              <ActivityIndicator color="#fff" />
            ) : (
              <Text style={styles.buttonText}>Schedule task</Text>
            )}
          </TouchableOpacity>
        </View>

        <View style={styles.listHeader}>
          <Text style={styles.sectionTitle}>Recent tasks</Text>
        </View>

        {loading && tasks.length === 0 ? (
          <View style={styles.center}>
            <ActivityIndicator color="#9CA3AF" />
          </View>
        ) : (
          <FlatList
            data={tasks}
            keyExtractor={(t) => t.id}
            renderItem={renderItem}
            contentContainerStyle={styles.listContent}
            refreshControl={
              <RefreshControl
                refreshing={refreshing}
                onRefresh={() => {
                  setRefreshing(true);
                  void load();
                }}
                tintColor="#9CA3AF"
              />
            }
            ListEmptyComponent={
              <View style={styles.center}>
                <Text style={styles.emptyText}>No tasks yet. Create your first one above.</Text>
              </View>
            }
          />
        )}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0B0F19" },
  flex: { flex: 1 },
  header: {
    paddingHorizontal: 20,
    paddingTop: 8,
    paddingBottom: 12,
  },
  title: { color: "#F9FAFB", fontSize: 28, fontWeight: "700" },
  subtitle: { color: "#9CA3AF", fontSize: 14, marginTop: 2 },
  inputCard: {
    marginHorizontal: 16,
    marginBottom: 12,
    padding: 16,
    backgroundColor: "#111827",
    borderRadius: 16,
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: "#1F2937",
  },
  label: { color: "#9CA3AF", marginBottom: 6, fontSize: 12, letterSpacing: 0.4 },
  input: {
    minHeight: 80,
    color: "#F9FAFB",
    fontSize: 14,
    backgroundColor: "#0B0F19",
    borderRadius: 10,
    padding: 12,
    textAlignVertical: "top",
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: "#1F2937",
  },
  button: {
    marginTop: 12,
    backgroundColor: "#2563EB",
    paddingVertical: 12,
    borderRadius: 10,
    alignItems: "center",
  },
  buttonDisabled: { backgroundColor: "#1F2937" },
  buttonText: { color: "#F9FAFB", fontWeight: "600", fontSize: 14 },
  listHeader: { paddingHorizontal: 20, paddingTop: 4, paddingBottom: 6 },
  sectionTitle: { color: "#9CA3AF", fontSize: 13, letterSpacing: 0.5, textTransform: "uppercase" },
  listContent: { paddingHorizontal: 16, paddingBottom: 32 },
  taskCard: {
    backgroundColor: "#111827",
    borderRadius: 14,
    padding: 14,
    marginVertical: 6,
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: "#1F2937",
  },
  taskCardOptimistic: {
    opacity: 0.7,
    borderStyle: "dashed",
    borderColor: "#374151",
  },
  taskHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 8,
  },
  taskTime: { color: "#6B7280", fontSize: 11 },
  taskDesc: { color: "#E5E7EB", fontSize: 14, lineHeight: 20 },
  center: { alignItems: "center", justifyContent: "center", padding: 24 },
  emptyText: { color: "#6B7280", fontSize: 13 },
});
