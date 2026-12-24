import { useEffect, useState } from "react";
import { Navigate, NavLink, Route, Routes } from "react-router-dom";

import { api, logout } from "./api";
import Auth from "./pages/Auth";
import Dashboard from "./pages/Dashboard";
import Movements from "./pages/Movements";
import Products from "./pages/Products";
import Reports from "./pages/Reports";
import Users from "./pages/Users";
import Warehouses from "./pages/Warehouses";

export default function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  // When the app opens: if we have a token, ask the server who we are
  useEffect(() => {
    if (!localStorage.getItem("access")) {
      setLoading(false);
      return;
    }
    api("/auth/me/")
      .then(setUser)
      .catch(() => localStorage.clear())
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="message">Loading…</p>;

  // Not logged in: only the login, signup and invite pages
  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Auth key="login" mode="login" />} />
        <Route path="/signup" element={<Auth key="signup" mode="signup" />} />
        <Route path="/accept-invite" element={<Auth key="invite" mode="invite" />} />
        <Route path="*" element={<Navigate to="/login" />} />
      </Routes>
    );
  }

  // Hiding links is only for convenience. The backend checks the role again.
  const isAdmin = user.role === "ADMIN";
  const isManager = isAdmin || user.role === "MANAGER";
  const home = isManager ? "/" : "/products";

  return (
    <div className="layout">
      <aside>
        <h1>StockRoom</h1>
        <p className="company">{user.company_name}</p>
        <nav>
          {isManager && <NavLink to="/" end>Dashboard</NavLink>}
          <NavLink to="/products">Products</NavLink>
          <NavLink to="/warehouses">Warehouses</NavLink>
          <NavLink to="/movements">Stock movements</NavLink>
          {isManager && <NavLink to="/reports">Reports</NavLink>}
          {isAdmin && <NavLink to="/users">Users</NavLink>}
        </nav>
        <div className="me">
          <span>{user.full_name} · {user.role.toLowerCase()}</span>
          <button className="secondary" onClick={logout}>Log out</button>
        </div>
      </aside>
      <main>
        <Routes>
          {isManager && <Route path="/" element={<Dashboard />} />}
          <Route path="/products" element={<Products isManager={isManager} />} />
          <Route path="/warehouses" element={<Warehouses isManager={isManager} />} />
          <Route path="/movements" element={<Movements isManager={isManager} />} />
          {isManager && <Route path="/reports" element={<Reports />} />}
          {isAdmin && <Route path="/users" element={<Users me={user} />} />}
          <Route path="*" element={<Navigate to={home} />} />
        </Routes>
      </main>
    </div>
  );
}
