// Turns a DRF/axios error into { message, fields } for display.
function flatten(value) {
  if (Array.isArray(value)) return value.map(flatten).join(" ");
  if (value && typeof value === "object") return Object.values(value).map(flatten).join(" ");
  return String(value);
}

export function parseError(error) {
  if (!error.response) return { message: "Cannot reach the server. Check your connection and try again.", fields: {} };
  const { status, data } = error.response;
  if (status === 429) return { message: "Too many attempts. Please wait a minute and try again.", fields: {} };
  if (status >= 500) return { message: "Something went wrong on our side. Please try again.", fields: {} };
  if (data && typeof data === "object" && !Array.isArray(data)) {
    const { detail, code, ...rest } = data;
    const fields = Object.fromEntries(Object.entries(rest).map(([k, v]) => [k, flatten(v)]));
    return { message: detail ? flatten(detail) : "", fields, code };
  }
  return { message: "Request failed.", fields: {} };
}
