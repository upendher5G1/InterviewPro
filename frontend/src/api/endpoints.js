import api, { API_URL } from "./client";

export const unwrap = (d) => (d && Array.isArray(d.results) ? d.results : d);
const get = (url, params) => api.get(url, { params }).then((r) => r.data);
const post = (url, body, config) => api.post(url, body, config).then((r) => r.data);
const patch = (url, body) => api.patch(url, body).then((r) => r.data);
const put = (url, body) => api.put(url, body).then((r) => r.data);
const del = (url, config) => api.delete(url, config).then((r) => r.data);

// Downloads a protected file (the browser cannot attach the in-memory JWT to a plain link).
export async function downloadFile(url, fallbackName) {
  const res = await api.get(url, { responseType: "blob", timeout: 60000 });
  const disposition = res.headers["content-disposition"] ?? "";
  const name = /filename="?([^";]+)"?/.exec(disposition)?.[1] ?? fallbackName;
  const link = document.createElement("a");
  link.href = URL.createObjectURL(res.data);
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 5000);
}

export const candidateApi = {
  dashboard: () => get("/candidates/me/dashboard/"),
  profile: () => get("/candidates/profile/"),
  updateProfile: (body) => patch("/candidates/profile/", body),
  addEducation: (b) => post("/candidates/education/", b),
  deleteEducation: (id) => del(`/candidates/education/${id}/`),
  addExperience: (b) => post("/candidates/experience/", b),
  deleteExperience: (id) => del(`/candidates/experience/${id}/`),
};

export const resumeApi = {
  list: () => get("/candidates/resumes/").then(unwrap),
  upload: (file) => {
    const form = new FormData();
    form.append("file", file);
    return post("/candidates/resumes/", form, { timeout: 60000 });
  },
  remove: (id) => del(`/candidates/resumes/${id}/`),
  setPrimary: (id) => post(`/candidates/resumes/${id}/set-primary/`),
  preview: (id) => get(`/candidates/resumes/${id}/preview/`),
};

export const jobApi = {
  list: (params) => get("/jobs/", params),
  get: (id) => get(`/jobs/${id}/`),
  create: (b) => post("/jobs/", b),
  update: (id, b) => patch(`/jobs/${id}/`, b),
  remove: (id) => del(`/jobs/${id}/`),
  roles: () => get("/job-roles/").then(unwrap),
};

export const applicationApi = {
  list: (params) => get("/applications/", params),
  apply: (job, cover_note) => post("/applications/", { job, cover_note }),
  withdraw: (id) => post(`/applications/${id}/withdraw/`),
  shortlist: (id) => post(`/applications/${id}/shortlist/`),
  reject: (id) => post(`/applications/${id}/reject/`),
  notes: (id, recruiter_notes) => patch(`/applications/${id}/`, { recruiter_notes }),
};

export const recruiterApi = {
  dashboard: () => get("/recruiter/dashboard/"),
  company: () => get("/recruiter/company/"),
  saveCompany: (b, exists) => (exists ? patch("/recruiter/company/", b) : post("/recruiter/company/", b)),
  profile: () => get("/recruiter/profile/"),
  candidates: (params) => get("/recruiter/candidates/", params),
  candidate: (id) => get(`/recruiter/candidates/${id}/`),
  interviews: (params) => get("/recruiter/interviews/", params),
  report: (id) => get(`/recruiter/interviews/${id}/report/`),
  override: (answerId, score, reason) => post(`/recruiter/answers/${answerId}/override/`, { score, reason }),
  clearOverride: (answerId) => del(`/recruiter/answers/${answerId}/override/`),
};

export const interviewApi = {
  capabilities: () => get("/interviews/capabilities/"),
  list: () => get("/interviews/"),
  start: (role) => post("/interviews/", { role }),
  get: (id) => get(`/interviews/${id}/`),
  end: (id) => post(`/interviews/${id}/end/`),
  round: (id, n) => get(`/interviews/${id}/rounds/${n}/`),
  startRound: (id, n, retry) => post(`/interviews/${id}/rounds/${n}/${retry ? "retry" : "start"}/`),
  answer: (id, n, body) => post(`/interviews/${id}/rounds/${n}/answers/`, body),
  finish: (id, n) => post(`/interviews/${id}/rounds/${n}/finish/`),
  runCode: (id, n, body) => post(`/interviews/${id}/rounds/${n}/run-code/`, body, { timeout: 40000 }),
  transcribe: (id, n, blob) => {
    const form = new FormData();
    form.append("audio", blob, "answer.webm");
    return post(`/interviews/${id}/rounds/${n}/transcribe/`, form, { timeout: 60000 });
  },
  report: (id) => get(`/interviews/${id}/report/`),
  reportPdf: (id) => downloadFile(`/interviews/${id}/report.pdf`, "interview-report.pdf"),
};

export const sessionApi = {
  list: (params) => get("/sessions/", params).then(unwrap),
  get: (id) => get(`/sessions/${id}/`),
  create: (b) => post("/sessions/", b),
  respond: (id, accept) => post(`/sessions/${id}/respond/`, { accept }),
  reschedule: (id, scheduled_start) => post(`/sessions/${id}/reschedule/`, { scheduled_start }),
  cancel: (id) => post(`/sessions/${id}/cancel/`),
  join: (id) => post(`/sessions/${id}/join/`),
  end: (id) => post(`/sessions/${id}/end/`),
  messages: (id) => get(`/sessions/${id}/messages/`),
  notes: (id) => get(`/sessions/${id}/notes/`),
  addNote: (id, text) => post(`/sessions/${id}/notes/`, { text }),
  feedback: (id) => get(`/sessions/${id}/feedback/`),
  saveFeedback: (id, b) => put(`/sessions/${id}/feedback/`, b),
  consent: (id, granted) => post(`/sessions/${id}/consent/`, { granted }),
  recordings: (id) => get(`/sessions/${id}/recordings/`),
  uploadRecording: (id, blob, seconds) => {
    const form = new FormData();
    form.append("file", blob, "interview.webm");
    form.append("duration_seconds", String(seconds));
    return post(`/sessions/${id}/recordings/`, form, { timeout: 300000 });
  },
  downloadRecording: (id, rid) => downloadFile(`/sessions/${id}/recordings/${rid}/`, "interview.webm"),
  deleteRecording: (id, rid) => del(`/sessions/${id}/recordings/${rid}/`),
  calendar: () => downloadFile("/sessions/calendar.ics", "interviews.ics"),
};

export const notificationApi = {
  list: (params) => get("/notifications/", params),
  unread: () => get("/notifications/unread-count/"),
  read: (id) => post(`/notifications/${id}/read/`),
  readAll: () => post("/notifications/read-all/"),
};

export const billingApi = {
  plans: () => get("/billing/plans/"),
  subscription: () => get("/billing/subscription/"),
  checkout: (plan) => post("/billing/checkout/", { plan }),
  verify: (payment, provider_payment_id, signature) => post("/billing/verify/", { payment, provider_payment_id, signature }),
  cancel: () => post("/billing/subscription/cancel/"),
  payments: () => get("/billing/payments/"),
};

export const adminApi = {
  resources: () => get("/admin/resources/"),
  schema: (name) => get(`/admin/${name}/schema/`),
  list: (name, params) => get(`/admin/${name}/`, params),
  create: (name, b) => post(`/admin/${name}/`, b),
  update: (name, id, b) => patch(`/admin/${name}/${id}/`, b),
  remove: (name, id) => del(`/admin/${name}/${id}/`),
  stats: () => get("/admin/stats/"),
  broadcast: (b) => post("/admin/broadcast/", b),
};

export const privacyApi = {
  exportData: () => downloadFile("/auth/me/export/", "my-data.json"),
  deleteAccount: (password, confirm) => post("/auth/me/delete/", { password, confirm }),
};

export { API_URL };
