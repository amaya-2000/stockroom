import { Status } from "../common";
import { money } from "../format";
import MovementTable from "../MovementTable";
import { useFetch } from "../useFetch";

export default function Dashboard() {
  const dashboard = useFetch("/reports/dashboard/");
  const data = dashboard.data;

  if (!data) return <Status state={dashboard} />;

  return (
    <>
      <h2>Dashboard</h2>
      <div className="stats">
        <div className="card"><span>Total SKUs</span><strong>{data.total_skus}</strong></div>
        <div className="card">
          <span>Stock value</span><strong>{money(data.total_stock_value)}</strong>
        </div>
        <div className="card">
          <span>Low-stock products</span><strong>{data.low_stock_count}</strong>
        </div>
      </div>
      <h3>Recent movements</h3>
      {data.recent_movements.length === 0 && <p className="message">No movements yet.</p>}
      <MovementTable rows={data.recent_movements} />
    </>
  );
}
