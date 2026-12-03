import type { ClientRow, SaveResult, Schema } from "./types";

async function parseJson<T>(res: Response): Promise<T> {
  const data = (await res.json()) as T;
  return data;
}

export async function fetchSchema(): Promise<Schema> {
  const res = await fetch("/api/schema");
  if (!res.ok) throw new Error("Could not load form schema");
  return parseJson<Schema>(res);
}

export async function fetchClients(): Promise<ClientRow[]> {
  const res = await fetch("/api/clients");
  if (!res.ok) throw new Error("Could not load clients");
  const data = await parseJson<{ clients: ClientRow[] }>(res);
  return data.clients || [];
}

export async function fetchBriefing(clientId: string) {
  const res = await fetch(`/api/briefing/${encodeURIComponent(clientId)}`);
  if (!res.ok) throw new Error("Could not load briefing");
  return parseJson<{
    exists: boolean;
    answers: Record<string, string>;
    saved_at?: string;
  }>(res);
}

export async function saveBriefing(
  clientId: string,
  answers: Record<string, string>,
): Promise<SaveResult> {
  const res = await fetch("/api/briefing", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ client_id: clientId, answers }),
  });
  return parseJson<SaveResult>(res);
}
