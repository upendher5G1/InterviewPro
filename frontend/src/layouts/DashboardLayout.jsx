import {
  Bell, BookOpen, Briefcase, Building2, CalendarClock, CreditCard, FileText, LayoutDashboard, LogOut, Megaphone,
  MessageSquare, Settings, Shield, UserCircle, Users, Video,
} from "lucide-react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useNotifications } from "../hooks/useNotifications";
import { homeFor, ROLE_LABEL } from "../utils/roles";

const NAV = {
  CANDIDATE: [
    { to: "/candidate", label: "Dashboard", icon: LayoutDashboard, end: true },
    { to: "/candidate/interviews", label: "AI interviews", icon: MessageSquare },
    { to: "/candidate/sessions", label: "Live interviews", icon: Video },
    { to: "/candidate/jobs", label: "Jobs", icon: Briefcase },
    { to: "/candidate/applications", label: "Applications", icon: FileText },
    { to: "/candidate/resumes", label: "Resumes", icon: BookOpen },
    { to: "/candidate/profile", label: "Profile", icon: UserCircle },
    { to: "/candidate/billing", label: "Plan & billing", icon: CreditCard },
  ],
  RECRUITER: [
    { to: "/recruiter", label: "Dashboard", icon: LayoutDashboard, end: true },
    { to: "/recruiter/company", label: "Company", icon: Building2 },
    { to: "/recruiter/jobs", label: "Jobs", icon: Briefcase },
    { to: "/recruiter/applications", label: "Applications", icon: FileText },
    { to: "/recruiter/candidates", label: "Candidates", icon: Users },
    { to: "/recruiter/interviews", label: "AI interview reports", icon: MessageSquare },
    { to: "/recruiter/sessions", label: "Live interviews", icon: CalendarClock },
  ],
  ADMIN: [
    { to: "/admin", label: "Overview", icon: LayoutDashboard, end: true },
    { to: "/admin/manage", label: "Manage data", icon: Settings },
    { to: "/admin/broadcast", label: "Announcements", icon: Megaphone },
  ],
};

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { unread, toast, dismissToast } = useNotifications(true);
  const nav = [...NAV[user.role], { to: "/account", label: "Account", icon: Shield }];

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="min-h-screen bg-slate-50 md:flex">
      <aside className="border-b border-slate-200 bg-white md:min-h-screen md:w-60 md:shrink-0 md:border-b-0 md:border-r">
        <Link to={homeFor(user.role)} className="block px-5 py-4 text-lg font-semibold tracking-tight text-slate-900">
          InterviewPro <span className="text-indigo-600">AI</span>
        </Link>
        <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col">
          {nav.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium ${
                  isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-100"
                }`
              }
            >
              <Icon size={18} aria-hidden="true" /> {label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
          <div>
            <p className="text-sm font-medium text-slate-900">{user.first_name || user.email}</p>
            <p className="text-xs text-slate-500">{ROLE_LABEL[user.role]}</p>
          </div>
          <div className="flex items-center gap-1">
            <Link to="/notifications" className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100" aria-label={`Notifications, ${unread} unread`}>
              <Bell size={18} aria-hidden="true" />
              {unread > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-semibold text-white">
                  {unread > 99 ? "99+" : unread}
                </span>
              )}
            </Link>
            <button onClick={handleLogout} className="inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100">
              <LogOut size={16} aria-hidden="true" /> Sign out
            </button>
          </div>
        </header>
        <main className="p-4 sm:p-6">
          <Outlet />
        </main>
        {toast && (
          <div role="status" className="fixed bottom-4 right-4 z-50 max-w-sm rounded-xl border border-slate-200 bg-white p-4 shadow-lg">
            <p className="text-sm font-semibold text-slate-900">{toast.title}</p>
            {toast.body && <p className="mt-1 text-sm text-slate-600">{toast.body}</p>}
            <button onClick={dismissToast} className="mt-2 text-xs font-medium text-indigo-600">Dismiss</button>
          </div>
        )}
      </div>
    </div>
  );
}
