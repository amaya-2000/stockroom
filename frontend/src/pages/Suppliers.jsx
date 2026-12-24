// Add, edit and delete suppliers (shown at the bottom of the movements page).
import { useState } from "react";

import { api } from "../api";
import { formValues, Status } from "../common";

export default function Suppliers({ suppliers }) {
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState("");
  const rows = suppliers.data?.results ?? [];

  async function save(event) {
    const values = formValues(event);
    const form = event.target;
    try {
      if (editing) await api(`/suppliers/${editing.id}/`, "PATCH", values);
      else await api("/suppliers/", "POST", values);
      form.reset();
      setEditing(null);
      setError("");
      suppliers.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  async function remove(supplier) {
    if (!window.confirm(`Delete ${supplier.name}?`)) return;
    try {
      await api(`/suppliers/${supplier.id}/`, "DELETE");
      suppliers.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <>
      <h3>Suppliers</h3>
      <Status state={suppliers} empty="No suppliers yet." />
      {rows.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Name</th><th>Email</th><th>Phone</th><th></th></tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr key={s.id}>
                  <td>{s.name}</td>
                  <td>{s.email || "—"}</td>
                  <td>{s.phone || "—"}</td>
                  <td>
                    <button className="link" onClick={() => setEditing(s)}>Edit</button>
                    <button className="link" onClick={() => remove(s)}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {error && <p className="message error">{error}</p>}
      <form className="filters" key={editing?.id ?? "new"} onSubmit={save}>
        <input name="name" placeholder="Supplier name" defaultValue={editing?.name} required />
        <input name="email" type="email" placeholder="Email" defaultValue={editing?.email} />
        <input name="phone" placeholder="Phone" defaultValue={editing?.phone} />
        <button>{editing ? "Save supplier" : "Add supplier"}</button>
      </form>
    </>
  );
}
