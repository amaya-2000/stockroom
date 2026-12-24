import { useState } from "react";

import { Pager, Status } from "../common";
import { money, qty } from "../format";
import { useFetch } from "../useFetch";

export default function Reports() {
  const [lowPage, setLowPage] = useState(1);
  const [valuePage, setValuePage] = useState(1);
  const low = useFetch(`/reports/low-stock/?page=${lowPage}`);
  const value = useFetch(`/reports/valuation/?page=${valuePage}`);
  const summary = useFetch("/reports/stock-summary/");

  return (
    <>
      <h2>Reports</h2>

      <h3>Low stock</h3>
      <Status state={low} empty="No product is low on stock." />
      {low.data?.results.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>SKU</th><th>Product</th><th>In stock</th><th>Reorder at</th></tr>
            </thead>
            <tbody>
              {low.data.results.map((p) => (
                <tr key={p.id}>
                  <td>{p.sku}</td>
                  <td>{p.name}</td>
                  <td>{qty(p.total_stock)} {p.unit}</td>
                  <td>{qty(p.reorder_level)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pager data={low.data} page={lowPage} setPage={setLowPage} />

      <h3>Inventory valuation (weighted average cost)</h3>
      {value.data && <p className="total">Total: {money(value.data.total_value)}</p>}
      <Status state={value} />
      {value.data?.results.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>SKU</th><th>Product</th><th>Quantity</th><th>Average cost</th><th>Value</th></tr>
            </thead>
            <tbody>
              {value.data.results.map((p) => (
                <tr key={p.id}>
                  <td>{p.sku}</td>
                  <td>{p.name}</td>
                  <td>{qty(p.total_stock)}</td>
                  <td>{money(p.average_cost)}</td>
                  <td>{money(p.value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pager data={value.data} page={valuePage} setPage={setValuePage} />

      <h3>Stock per warehouse</h3>
      <Status state={summary} />
      {summary.data?.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Warehouse</th><th>Products</th><th>Units</th><th>Value</th></tr>
            </thead>
            <tbody>
              {summary.data.map((w) => (
                <tr key={w.id}>
                  <td>{w.name}</td>
                  <td>{w.products}</td>
                  <td>{qty(w.quantity)}</td>
                  <td>{money(w.value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
