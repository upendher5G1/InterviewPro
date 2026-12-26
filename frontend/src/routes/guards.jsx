import { Navigate, Outlet, useLocation } from "react-router-dom";
import { FullPageSpinner } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { homeFor } from "../utils/roles";

// Only signed-out visitors (login, register, forgot password). Signed-in users go to their dashboard.
export function PublicOnlyRoute() {
  const { user, booting } = useAuth();
  if (booting) return <FullPageSpinner />;
  return user ? <Navigate to={homeFor(user.role)} replace /> : <Outlet />;
}

// Any signed-in user, optionally restricted to roles. The backend enforces the same rules; this only shapes the UI.
export function ProtectedRoute({ roles }) {
  const { user, booting } = useAuth();
  const location = useLocation();
  if (booting) return <FullPageSpinner />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />;
  return <Outlet />;
}
