import api from "./client";

export const authApi = {
  register: (payload) => api.post("/auth/register/", payload).then((r) => r.data),
  login: (email, password) => api.post("/auth/login/", { email, password }).then((r) => r.data),
  logout: (refresh) => api.post("/auth/logout/", { refresh }),
  verifyEmail: (token) => api.post("/auth/verify-email/", { token }).then((r) => r.data),
  resendVerification: (email) => api.post("/auth/resend-verification/", { email }).then((r) => r.data),
  forgotPassword: (email) => api.post("/auth/forgot-password/", { email }).then((r) => r.data),
  resetPassword: (payload) => api.post("/auth/reset-password/", payload).then((r) => r.data),
  changePassword: (payload) => api.post("/auth/change-password/", payload).then((r) => r.data),
  me: () => api.get("/auth/me/").then((r) => r.data),
  updateMe: (payload) => api.patch("/auth/me/", payload).then((r) => r.data),
  accessCheck: (area) => api.get(`/auth/access/${area}/`).then((r) => r.data),
};
