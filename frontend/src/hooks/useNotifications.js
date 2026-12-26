import { useCallback, useEffect, useRef, useState } from "react";
import { notificationApi } from "../api/endpoints";
import { openSocket } from "../api/ws";

// Unread count + live push over WebSocket. If the socket cannot open (e.g. Redis not running) the count still
// refreshes every 60 seconds, so the bell degrades gracefully.
export function useNotifications(enabled) {
  const [unread, setUnread] = useState(0);
  const [toast, setToast] = useState(null);
  const socketRef = useRef(null);

  const refresh = useCallback(() => notificationApi.unread().then((d) => setUnread(d.unread)).catch(() => {}), []);

  useEffect(() => {
    if (!enabled) return undefined;
    let closed = false;
    let retry = 0;
    let timer;
    refresh();
    const poll = setInterval(refresh, 60000);

    async function connect() {
      try {
        const socket = await openSocket({
          scope: "notifications",
          path: "/ws/notifications/",
          onMessage: (msg) => {
            if (msg.type === "notification") {
              setUnread((n) => n + 1);
              setToast(msg.notification);
              setTimeout(() => setToast((t) => (t?.id === msg.notification.id ? null : t)), 6000);
            }
          },
          onClose: () => {
            if (!closed) timer = setTimeout(connect, Math.min(30000, 2000 * 2 ** retry++));
          },
        });
        socketRef.current = socket;
        retry = 0;
      } catch {
        if (!closed) timer = setTimeout(connect, Math.min(30000, 2000 * 2 ** retry++));
      }
    }
    connect();
    return () => {
      closed = true;
      clearTimeout(timer);
      clearInterval(poll);
      socketRef.current?.close();
    };
  }, [enabled, refresh]);

  return { unread, toast, dismissToast: () => setToast(null), refresh };
}
