import { useState } from "react";

import { api } from "../api";
import { formValues, Pager, Status } from "../common";
import MovementTable from "../MovementTable";
import { useFetch } from "../useFetch";
import Suppliers from "./Suppliers";

export default function Movements({ isManager }) {
  const [type, setType] = useState("PURCHASE_IN");
  const [direction, setDirection] = useState("in"); // for adjustment and return
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [filterType, setFilterType] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);

  const history = useFetch(
    `/movements/?page=${page}&movement_type=${filterType}&date_from=${dateFrom}&date_to=${dateTo}`,
  );
  const products = useFetch("/products/?is_active=true&page_size=100");
  const warehouses = useFetch("/warehouses/?is_active=true&page_size=100");
  const suppliers = useFetch("/suppliers/?page_size=100");

  // Which boxes does this type need?
  const either = type === "ADJUSTMENT" || type === "RETURN";
  const needsFrom = type === "SALE_OUT" || type === "TRANSFER" || (either && direction === "out");
  const needsTo = type === "PURCHASE_IN" || type === "TRANSFER" || (either && direction === "in");

  async function record(event) {
    const values = formValues(event);
    const form = event.target;
    values.movement_type = type;
    if (!values.unit_cost) delete values.unit_cost;
    if (!values.supplier) delete values.supplier;
    setMessage("");
    setError("");
    try {
      await api("/movements/", "POST", values);
      form.reset();
      setMessage("Movement recorded.");
      setPage(1);
      history.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  const warehouseOptions = (warehouses.data?.results ?? []).map((w) => (
    <option key={w.id} value={w.id}>{w.name}</option>
  ));

  return (
    <>
      <h2>Stock movements</h2>
      <form className="card" onSubmit={record}>
        <div className="grid">
          <label className="field">Type
            <select value={type} onChange={(e) => setType(e.target.value)}>
              <option value="PURCHASE_IN">Purchase in</option>
              <option value="SALE_OUT">Sale out</option>
              {isManager && <option value="TRANSFER">Transfer</option>}
              {isManager && <option value="ADJUSTMENT">Adjustment</option>}
              {isManager && <option value="RETURN">Return</option>}
            </select>
          </label>
          {either && (
            <label className="field">Direction
              <select value={direction} onChange={(e) => setDirection(e.target.value)}>
                <option value="in">Stock in</option>
                <option value="out">Stock out</option>
              </select>
            </label>
          )}
          <label className="field">Product
            <select name="product" required>
              <option value="">Choose…</option>
              {(products.data?.results ?? []).map((p) => (
                <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>
              ))}
            </select>
          </label>
          {needsFrom && (
            <label className="field">From warehouse
              <select name="from_warehouse" required>
                <option value="">Choose…</option>
                {warehouseOptions}
              </select>
            </label>
          )}
          {needsTo && (
            <label className="field">To warehouse
              <select name="to_warehouse" required>
                <option value="">Choose…</option>
                {warehouseOptions}
              </select>
            </label>
          )}
          <label className="field">Quantity
            <input name="quantity" type="number" min="0.001" step="0.001" required />
          </label>
          {needsTo && !needsFrom && (
            <label className="field">Unit cost
              <input name="unit_cost" type="number" min="0" step="0.0001" required={type === "PURCHASE_IN"} />
            </label>
          )}
          {type === "PURCHASE_IN" && (
            <label className="field">Supplier (optional)
              <select name="supplier">
                <option value="">None</option>
                {(suppliers.data?.results ?? []).map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </label>
          )}
          <label className="field">Reference number<input name="reference" maxLength={60} /></label>
          <label className="field">Note<input name="note" maxLength={300} /></label>
        </div>
        {error && <p className="message error">{error}</p>}
        <div className="actions"><button>Record movement</button></div>
      </form>
      {message && <p className="message success">{message}</p>}

      <h3>History</h3>
      <div className="filters">
        <select value={filterType} aria-label="Type"
          onChange={(e) => { setFilterType(e.target.value); setPage(1); }}>
          <option value="">All types</option>
          <option value="PURCHASE_IN">Purchase in</option>
          <option value="SALE_OUT">Sale out</option>
          <option value="TRANSFER">Transfer</option>
          <option value="ADJUSTMENT">Adjustment</option>
          <option value="RETURN">Return</option>
        </select>
        <label>From <input type="date" value={dateFrom}
          onChange={(e) => { setDateFrom(e.target.value); setPage(1); }} /></label>
        <label>To <input type="date" value={dateTo}
          onChange={(e) => { setDateTo(e.target.value); setPage(1); }} /></label>
      </div>
      <Status state={history} empty="No movements found." />
      <MovementTable rows={history.data?.results ?? []} />
      <Pager data={history.data} page={page} setPage={setPage} />

      {isManager && <Suppliers suppliers={suppliers} />}
    </>
  );
}
