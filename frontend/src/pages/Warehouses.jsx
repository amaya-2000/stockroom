import { useState } from "react";

import { api } from "../api";
import { formValues, Pager, Status } from "../common";
import { qty } from "../format";
import { useFetch } from "../useFetch";

export default function Warehouses({ isManager }) {
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState(null);
  const [selected, setSelected] = useState(null); // warehouse whose stock we show
  const [error, setError] = useState("");
  const warehouses = useFetch(`/warehouses/?page=${page}`);
  const rows = warehouses.data?.results ?? [];

  async function save(event) {
    const values = formValues(event);
    values.is_active = values.is_active === "true";
    try {
      if (editing.id) await api(`/warehouses/${editing.id}/`, "PATCH", values);
      else await api("/warehouses/", "POST", values);
      setEditing(null);
      setError("");
      warehouses.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <>
      <div className="heading">
        <h2>Warehouses</h2>
        {isManager && <button onClick={() => setEditing({})}>Add warehouse</button>}
      </div>

      {editing && (
        <form className="card" key={editing.id ?? "new"} onSubmit={save}>
          <div className="grid">
            <label className="field">Name
              <input name="name" defaultValue={editing.name} required />
            </label>
            <label className="field">Location
              <input name="location" defaultValue={editing.location} />
            </label>
            <label className="field">Status
              <select name="is_active" defaultValue={String(editing.is_active ?? true)}>
                <option value="true">Active</option>
                <option value="false">Inactive</option>
              </select>
            </label>
          </div>
          {error && <p className="message error">{error}</p>}
          <div className="actions">
            <button>Save</button>
            <button type="button" className="secondary" onClick={() => setEditing(null)}>Cancel</button>
          </div>
        </form>
      )}

      <Status state={warehouses} empty="No warehouses yet." />
      {rows.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Name</th><th>Location</th><th>Status</th><th></th></tr>
            </thead>
            <tbody>
              {rows.map((w) => (
                <tr key={w.id}>
                  <td>{w.name}</td>
                  <td>{w.location || "—"}</td>
                  <td>{w.is_active ? "Active" : "Inactive"}</td>
                  <td>
                    <button className="link" onClick={() => setSelected(w)}>View stock</button>
                    {isManager && <button className="link" onClick={() => setEditing(w)}>Edit</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pager data={warehouses.data} page={page} setPage={setPage} />

      {selected && <WarehouseStock key={selected.id} warehouse={selected} />}
    </>
  );
}

function WarehouseStock({ warehouse }) {
  const [page, setPage] = useState(1);
  const stock = useFetch(`/warehouses/${warehouse.id}/stock/?page=${page}`);
  const rows = stock.data?.results ?? [];

  return (
    <>
      <h3>Stock in {warehouse.name}</h3>
      <Status state={stock} empty="This warehouse has no stock yet." />
      {rows.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>SKU</th><th>Product</th><th>Quantity</th></tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr key={s.id}>
                  <td>{s.sku}</td>
                  <td>{s.product_name}</td>
                  <td>{qty(s.quantity)} {s.unit}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pager data={stock.data} page={page} setPage={setPage} />
    </>
  );
}
