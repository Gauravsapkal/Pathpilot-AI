const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000/api/v1";

export interface HealthData {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface DependencyStatus {
  status: "ok" | "unavailable";
  detail: string | null;
}

export interface ReadinessData {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  dependencies: Record<string, DependencyStatus>;
}

export interface ApiEnvelope<T> {
  data: T;
  meta: {
    request_id: string;
  };
}

export async function fetchHealth(): Promise<ApiEnvelope<HealthData>> {
  const response = await fetch(`${API_BASE_URL}/health`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`Health check returned HTTP ${response.status}`);
  }
  return response.json() as Promise<ApiEnvelope<HealthData>>;
}

export async function fetchReadiness(): Promise<{
  httpStatus: number;
  payload: ApiEnvelope<ReadinessData>;
}> {
  const response = await fetch(`${API_BASE_URL}/health/ready`, {
    headers: { Accept: "application/json" },
  });
  const payload = (await response.json()) as ApiEnvelope<ReadinessData>;
  return { httpStatus: response.status, payload };
}

export { API_BASE_URL };
