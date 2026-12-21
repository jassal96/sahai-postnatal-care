import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { useNet } from "../context/NetContext.jsx";

export default function StatusBar({ extra }) {
  const { user, logout } = useAuth();
  const { online } = useNet();
  return (
    <header className="mast">
      <Link to="/home" className="brand" aria-label="SahAI home">
        <svg width="34" height="34" viewBox="0 0 36 36" aria-hidden="true">
          <rect width="36" height="36" rx="11" fill="#086359"/>
          <path d="M8 15q0-8 10-3 10-5 10 3 0 6-10 13Q8 21 8 15Z" stroke="white" fill="none" strokeWidth="2"/>
          <path d="M5 18h9l2-4 4 8 2-4h9" stroke="#a5ebc9" fill="none" strokeWidth="2"/>
        </svg>SahAI
      </Link>
      <span className={online ? "connected" : "offline"}>{online ? "Online" : "Offline"}</span>
      {user && <>
        <span className="worker">{user.display_name} · {user.role}</span>
        <button className="sign-out" onClick={logout}>Sign out</button>
      </>}
      {extra}
    </header>
  );
}
