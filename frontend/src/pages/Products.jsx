import { useState } from "react";

import { api } from "../api";
import { formValues, Pager, Status } from "../common";
import { money, qty } from "../format";
import { useFetch } from "../useFetch";

export default function Products({ isManager }) {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState(null); // null: form closed, {}: new, {...}: edit
  const [error, setError] = useState("");

  const products = useFetch(`/products/?page=${page}&search=${encodeURIComponent(search)}&category=${category}`);
  const categories = useFetch("/categories/?page_size=100");
  const categoryList = categories.data?.results ?? [];
  const rows = products.data?.results ?? [];

  function openForm(product) {
    setError("");
    setEditing(product);
  }

  async function save(event) {
    const values = formValues(event);
    values.category = values.category || null;
    values.is_active = values.is_active === "true";
    try {
      if (editing.id) await api(`/products/${editing.id}/`, "PATCH", values);
      else await api("/products/", "POST", values);
      setEditing(null);
      products.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  async function addCategory(event) {
    const values = formValues(event);
    const form = event.target;
    try {
      await api("/categories/", "POST", values);
      form.reset();
      categories.reload();
    } catch (e) {
      window.alert(e.message);
    }
  }

  return (
    <>
      <div className="heading">
        <h2>Products</h2>
        {isManager && <button onClick={() => openForm({})}>Add product</button>}
      </div>

      {editing && (
        <form className="card" key={editing.id ?? "new"} onSubmit={save}>
          <div className="grid">
            <label className="field">SKU
              <input name="sku" defaultValue={editing.sku} required />
            </label>
            <label className="field">Name
              <input name="name" defaultValue={editing.name} required />
            </label>
            <label className="field">Category
              <select name="category" defaultValue={editing.category ?? ""}>
                <option value="">None</option>
                {categoryList.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </label>
            <label className="field">Unit of measure
              <input name="unit" defaultValue={editing.unit ?? "pcs"} required />
            </label>
            <label className="field">Cost price
              <input name="cost_price" type="number" min="0" step="0.01" defaultValue={editing.cost_price} required />
            </label>
            <label className="field">Selling price
              <input name="selling_price" type="number" min="0" step="0.01" defaultValue={editing.selling_price} required />
            </label>
            <label className="field">Reorder level
              <input name="reorder_level" type="number" min="0" step="0.001" defaultValue={editing.reorder_level} required />
            </label>
            <label className="field">Barcode (optional)
              <input name="barcode" defaultValue={editing.barcode} />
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

      <div className="filters">
        <input placeholder="Search SKU, name, barcode" value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        <select value={category} aria-label="Category"
          onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
          <option value="">All categories</option>
          {categoryList.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      </div>

      <Status state={products} empty="No products found." />
      {rows.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>SKU</th><th>Name</th><th>In stock</th><th>Reorder at</th>
                <th>Selling price</th><th>Status</th><th></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.id}>
                  <td>{p.sku}</td>
                  <td>{p.name}</td>
                  <td>{qty(p.total_stock)} {p.unit}</td>
                  <td>{qty(p.reorder_level)}</td>
                  <td>{money(p.selling_price)}</td>
                  <td>{p.is_active ? "Active" : "Inactive"}</td>
                  <td>
                    {isManager && <button className="link" onClick={() => openForm(p)}>Edit</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pager data={products.data} page={page} setPage={setPage} />

      {isManager && (
        <>
          <h3>Add a category</h3>
          <form className="filters" onSubmit={addCategory}>
            <input name="name" placeholder="Category name" required />
            <button>Add category</button>
          </form>
        </>
      )}
    </>
  );
}
