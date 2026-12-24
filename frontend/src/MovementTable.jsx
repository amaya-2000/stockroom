import { money, qty, when } from "./format";

export default function MovementTable({ rows }) {
  if (rows.length === 0) return null;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>When</th><th>Type</th><th>Product</th><th>From</th><th>To</th>
            <th>Qty</th><th>Unit cost</th><th>Reference</th><th>By</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.id}>
              <td>{when(m.created_at)}</td>
              <td><span className="tag">{m.movement_type.replace("_", " ")}</span></td>
              <td>{m.product_name}</td>
              <td>{m.from_name ?? "—"}</td>
              <td>{m.to_name ?? "—"}</td>
              <td>{qty(m.quantity)}</td>
              <td>{money(m.unit_cost)}</td>
              <td>{m.reference || "—"}</td>
              <td>{m.created_by_name}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
