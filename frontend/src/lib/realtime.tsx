import { useQueryClient } from "@tanstack/react-query";
import * as React from "react";

import { useAuth } from "@/lib/auth";

export interface LiveNotification {
  id: string;
  title: string;
  description: string;
  href: string;
  timeAgo: string;
  unread: boolean;
}

interface RealtimeContextValue {
  connected: boolean;
  notifications: LiveNotification[];
  markAllRead: () => void;
}

const RealtimeContext = React.createContext<RealtimeContextValue>({
  connected: false,
  notifications: [],
  markAllRead: () => {},
});

function buildWebSocketUrl(token: string): string {
  const apiBase =
    import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000/api/v1";
  const wsBase = apiBase.replace(/^https:\/\//i, "wss://").replace(/^http:\/\//i, "ws://");
  return `${wsBase}/ws/updates?token=${encodeURIComponent(token)}`;
}

export function RealtimeProvider({ children }: { children: React.ReactNode }) {
  const { user, accessToken } = useAuth();
  const queryClient = useQueryClient();
  const [connected, setConnected] = React.useState(false);
  const [notifications, setNotifications] = React.useState<LiveNotification[]>([]);

  React.useEffect(() => {
    if (!user || !user.is_verified || !accessToken) {
      setConnected(false);
      setNotifications([]);
      return;
    }

    let closedIntentionally = false;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let heartbeatTimer: number | null = null;

    const connect = () => {
      if (closedIntentionally) return;
      try {
        socket = new WebSocket(buildWebSocketUrl(accessToken));
      } catch {
        setConnected(false);
        return;
      }

      socket.onopen = () => {
        setConnected(true);
        heartbeatTimer = window.setInterval(() => {
          if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send("ping");
          }
        }, 30_000);
      };

      socket.onmessage = (event) => {
        try {
          const payload = JSON.parse(String(event.data)) as Record<string, unknown>;
          const type = String(payload.type ?? "");
          if (type === "jobs_synced" || type === "application_updated") {
            const title = String(payload.title ?? "Workspace update");
            const description = String(payload.description ?? "Updated data is available.");
            const href = String(payload.href ?? "/jobs");
            setNotifications((prev) => [
              {
                id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
                title,
                description,
                href,
                timeAgo: "Just now",
                unread: true,
              },
              ...prev.slice(0, 14),
            ]);
            if (type === "jobs_synced") {
              void queryClient.invalidateQueries({ queryKey: ["jobs-search"] });
            } else {
              void queryClient.invalidateQueries({ queryKey: ["applications-me"] });
              void queryClient.invalidateQueries({ queryKey: ["jobs-search"] });
            }
          }
        } catch {
          // Ignore malformed WS payloads
        }
      };

      socket.onclose = () => {
        setConnected(false);
        if (heartbeatTimer !== null) {
          window.clearInterval(heartbeatTimer);
          heartbeatTimer = null;
        }
        if (!closedIntentionally) {
          reconnectTimer = window.setTimeout(connect, 5_000);
        }
      };

      socket.onerror = () => {
        socket?.close();
      };
    };

    connect();

    return () => {
      closedIntentionally = true;
      setConnected(false);
      if (heartbeatTimer !== null) window.clearInterval(heartbeatTimer);
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      if (socket && socket.readyState <= WebSocket.OPEN) {
        socket.close();
      }
    };
  }, [accessToken, queryClient, user]);

  const markAllRead = React.useCallback(() => {
    setNotifications((prev) => prev.map((item) => ({ ...item, unread: false })));
  }, []);

  const value = React.useMemo(
    () => ({ connected, notifications, markAllRead }),
    [connected, notifications, markAllRead]
  );

  return <RealtimeContext.Provider value={value}>{children}</RealtimeContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useRealtime(): RealtimeContextValue {
  return React.useContext(RealtimeContext);
}
