import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext.jsx";
import Login from "./pages/Login.jsx";
import WorkerHome from "./pages/WorkerHome.jsx";
import StartEncounter from "./pages/StartEncounter.jsx";
import Vitals from "./pages/Vitals.jsx";
import Result from "./pages/Result.jsx";
import Supervisor from "./pages/Supervisor.jsx";
import CaseDetail from "./pages/CaseDetail.jsx";

function Guard({ children, roles }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/home" replace />;
  return children;
}

export default function App() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/" element={user ? <Navigate to="/home" replace /> : <Login />} />
      <Route
        path="/home"
        element={
          <Guard>
            {user?.role === "SUPERVISOR" || user?.role === "ADMIN" ? <Supervisor /> : <WorkerHome />}
          </Guard>
        }
      />
      <Route
        path="/encounter/new"
        element={
          <Guard roles={["ASHA", "ANM", "ADMIN"]}>
            <StartEncounter />
          </Guard>
        }
      />
      <Route
        path="/encounter/:id/vitals"
        element={
          <Guard>
            <Vitals />
          </Guard>
        }
      />
      <Route
        path="/encounter/:id/result"
        element={
          <Guard>
            <Result />
          </Guard>
        }
      />
      <Route
        path="/cases/:id"
        element={
          <Guard>
            <CaseDetail />
          </Guard>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
