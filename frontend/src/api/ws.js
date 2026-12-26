import api, { API_URL } from "./client";

const WS_ORIGIN = new URL(API_URL, window.location.href).origin.replace(/^http/, "ws");

// Browsers cannot send an Authorization header on a WebSocket, so we exchange our login for a one-use ticket that
// is valid for 60 seconds and bound to this one purpose.
export async function openSocket({ scope, id, path, onMessage, onClose }) {
  const { data } = await api.post("/ws/ticket/", { scope, id });
  const socket = new WebSocket(`${WS_ORIGIN}${path}?ticket=${encodeURIComponent(data.ticket)}`);
  socket.onmessage = (event) => {
    try {
      onMessage(JSON.parse(event.data));
    } catch {
      /* ignore malformed frames */
    }
  };
  socket.onclose = (event) => onClose?.(event);
  await new Promise((resolve, reject) => {
    socket.onopen = resolve;
    socket.addEventListener("close", () => reject(new Error("closed")), { once: true });
  });
  return socket;
}

// Same, but for the join flow where /join/ already returned a ticket.
export function openWithTicket({ path, ticket, onMessage, onClose }) {
  const socket = new WebSocket(`${WS_ORIGIN}${path}?ticket=${encodeURIComponent(ticket)}`);
  socket.onmessage = (event) => {
    try {
      onMessage(JSON.parse(event.data));
    } catch {
      /* ignore */
    }
  };
  socket.onclose = (event) => onClose?.(event);
  return new Promise((resolve, reject) => {
    socket.onopen = () => resolve(socket);
    socket.addEventListener("close", () => reject(new Error("closed")), { once: true });
  });
}
