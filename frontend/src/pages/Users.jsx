import { useState } from "react";

import { api } from "../api";
import { formValues, Pager, Status } from "../common";
import { when } from "../format";
import { useFetch } from "../useFetch";

export default function Users({ me }) {
  const [page, setPage] = useState(1);
  const [logPage, setLogPage] = useState(1);
  const [link, setLink] = useState("");
  const [error, setError] = useState("");
  const users = useFetch(`/users/?page=${page}`);
  const logs = useFetch(`/audit-logs/?page=${logPage}`);
  const company = useFetch("/company/");

  async function invite(event) {
    const values = formValues(event);
    const form = event.target;
    setError("");
    try {
      const result = await api("/invites/", "POST", values);
      setLink(result.invite_link);
      form.reset();
      logs.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  async function updateUser(id, changes) {
    setError("");
    try {
      await api(`/users/${id}/`, "PATCH", changes);
      users.reload();
      logs.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  async function changeSetting(event) {
    await api("/company/", "PATCH", { allow_negative_stock: event.target.checked });
    company.reload();
    logs.reload();
  }

  return (
    <>
      <h2>Users</h2>
      <form className="filters" onSubmit={invite}>
        <input name="email" type="email" placeholder="Email to invite" required />
        <select name="role" aria-label="Role" defaultValue="STAFF">
          <option value="STAFF">Staff</option>
          <option value="MANAGER">Manager</option>
          <option value="ADMIN">Admin</option>
        </select>
        <button>Create invite</button>
      </form>
      {link && <p className="message success">Send this link: <a href={link}>{link}</a></p>}
      {error && <p className="message error">{error}</p>}

      <Status state={users} />
      {users.data && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th></th></tr>
            </thead>
            <tbody>
              {users.data.results.map((u) => (
                <tr key={u.id}>
                  <td>{u.full_name}</td>
                  <td>{u.email}</td>
                  <td>
                    <select value={u.role} disabled={u.id === me.id} aria-label="Role"
                      onChange={(e) => updateUser(u.id, { role: e.target.value })}>
                      <option value="ADMIN">Admin</option>
                      <option value="MANAGER">Manager</option>
                      <option value="STAFF">Staff</option>
                    </select>
                  </td>
                  <td>{u.is_active ? "Active" : "Deactivated"}</td>
                  <td>
                    {u.id !== me.id && (
                      <button className="link" onClick={() => updateUser(u.id, { is_active: !u.is_active })}>
                        {u.is_active ? "Deactivate" : "Activate"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pager data={users.data} page={page} setPage={setPage} />

      <h3>Settings</h3>
      {company.data && (
        <label>
          <input type="checkbox" checked={company.data.allow_negative_stock} onChange={changeSetting} />
          {" "}Allow stock to go below zero
        </label>
      )}

      <h3>Audit log</h3>
      <Status state={logs} />
      {logs.data && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>When</th><th>Who</th><th>What</th></tr>
            </thead>
            <tbody>
              {logs.data.results.map((log) => (
                <tr key={log.id}>
                  <td>{when(log.created_at)}</td>
                  <td>{log.user_email}</td>
                  <td>{log.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pager data={logs.data} page={logPage} setPage={setLogPage} />
    </>
  );
}
