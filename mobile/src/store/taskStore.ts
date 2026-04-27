import AsyncStorage from "@react-native-async-storage/async-storage";
import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

import type { Task, TaskStatus } from "../types";

interface TaskStoreState {
  tasks: Task[];
  selectedTaskId?: string;
  setTasks: (tasks: Task[]) => void;
  upsertTask: (task: Task) => void;
  /** Replace a previously-inserted optimistic placeholder with the authoritative
   *  server task once the API responds. */
  replaceTask: (tempId: string, real: Task) => void;
  /** Roll back an optimistic insert when the API call fails. */
  removeTask: (id: string) => void;
  setSelectedTask: (id?: string) => void;
  updateTaskStatus: (taskId: string, status: TaskStatus) => void;
}

export const useTaskStore = create<TaskStoreState>()(
  persist(
    (set, get) => ({
      tasks: [],
      selectedTaskId: undefined,
      setTasks: (tasks) => set({ tasks }),
      upsertTask: (task) => {
        const existing = get().tasks;
        const idx = existing.findIndex((t) => t.id === task.id);
        if (idx >= 0) {
          const updated = [...existing];
          updated[idx] = task;
          set({ tasks: updated });
        } else {
          set({ tasks: [task, ...existing] });
        }
      },
      replaceTask: (tempId, real) => {
        const existing = get().tasks;
        const idx = existing.findIndex((t) => t.id === tempId);
        if (idx >= 0) {
          const updated = [...existing];
          updated[idx] = real;
          set({
            tasks: updated,
            selectedTaskId: get().selectedTaskId === tempId ? real.id : get().selectedTaskId,
          });
        } else {
          set({ tasks: [real, ...existing] });
        }
      },
      removeTask: (id) => {
        const existing = get().tasks;
        set({
          tasks: existing.filter((t) => t.id !== id),
          selectedTaskId: get().selectedTaskId === id ? undefined : get().selectedTaskId,
        });
      },
      setSelectedTask: (id) => set({ selectedTaskId: id }),
      updateTaskStatus: (taskId, status) => {
        const updated = get().tasks.map((t) =>
          t.id === taskId ? { ...t, status, updated_at: new Date().toISOString() } : t,
        );
        set({ tasks: updated });
      },
    }),
    {
      name: "agent-task-store",
      storage: createJSONStorage(() => AsyncStorage),
      partialize: (state) => ({
        tasks: state.tasks,
        selectedTaskId: state.selectedTaskId,
      }),
    },
  ),
);
