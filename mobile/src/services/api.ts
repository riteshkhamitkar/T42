import axios from "axios";

import type { Task } from "../types";

const BASE_URL = process.env.EXPO_PUBLIC_BACKEND_HTTP_URL as string | undefined;

if (!BASE_URL) {
  console.warn(
    "EXPO_PUBLIC_BACKEND_HTTP_URL is not set; API calls will fail. " +
      "Add it to your .env and restart the Expo dev server.",
  );
}

const client = axios.create({
  baseURL: BASE_URL,
  timeout: 15_000,
});

export async function createTask(description: string, idempotencyKey?: string): Promise<Task> {
  const headers: Record<string, string> = {};
  if (idempotencyKey) {
    headers["Idempotency-Key"] = idempotencyKey;
  }
  const res = await client.post<Task>("/v1/tasks", { description }, { headers });
  return res.data;
}

export async function listTasks(): Promise<Task[]> {
  const res = await client.get<Task[]>("/v1/tasks");
  return res.data;
}

export async function getTask(taskId: string): Promise<Task> {
  const res = await client.get<Task>(`/v1/tasks/${taskId}`);
  return res.data;
}
