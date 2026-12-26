export const ROLE_HOME = {
  CANDIDATE: "/candidate",
  RECRUITER: "/recruiter",
  ADMIN: "/admin",
};

export const ROLE_LABEL = {
  CANDIDATE: "Candidate",
  RECRUITER: "Recruiter",
  ADMIN: "Administrator",
};

export const homeFor = (role) => ROLE_HOME[role] ?? "/login";
