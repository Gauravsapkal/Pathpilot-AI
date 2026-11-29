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

export interface ApiErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: Array<{ field?: string; issue?: string }>;
  };
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, message: string, code = "API_ERROR") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

let getTokenFn: () => string | null = () => null;
let refreshTokenFn: () => Promise<string | null> = async () => null;

export function bindAuthTokenHandlers(
  getToken: () => string | null,
  refreshToken: () => Promise<string | null>
) {
  getTokenFn = getToken;
  refreshTokenFn = refreshToken;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { skipAuthRefresh?: boolean } = {}
): Promise<ApiEnvelope<T>> {
  const { skipAuthRefresh = false, headers: customHeaders, ...rest } = options;

  const execute = async (tokenOverride?: string | null) => {
    const token = tokenOverride !== undefined ? tokenOverride : getTokenFn();
    const headers = new Headers(customHeaders);
    headers.set("Accept", "application/json");
    if (rest.body && !(rest.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    return fetch(`${API_BASE_URL}${path}`, {
      ...rest,
      headers,
      credentials: "include",
    });
  };

  let response = await execute();
  if (response.status === 401 && !skipAuthRefresh) {
    const freshToken = await refreshTokenFn();
    if (freshToken) {
      response = await execute(freshToken);
    }
  }

  if (!response.ok) {
    let errorMessage = `Request failed with HTTP ${response.status}`;
    let errorCode = `HTTP_${response.status}`;
    try {
      const parsed = (await response.json()) as ApiErrorEnvelope;
      if (parsed.error?.message) {
        errorMessage = parsed.error.message;
      }
      if (parsed.error?.code) {
        errorCode = parsed.error.code;
      }
    } catch {
      // Non-JSON error body
    }
    throw new ApiError(response.status, errorMessage, errorCode);
  }

  if (response.status === 204) {
    return {
      data: undefined as T,
      meta: { request_id: response.headers.get("X-Request-ID") ?? "-" },
    };
  }

  return response.json() as Promise<ApiEnvelope<T>>;
}

export async function fetchHealth(): Promise<ApiEnvelope<HealthData>> {
  return apiRequest<HealthData>("/health", { skipAuthRefresh: true });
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
