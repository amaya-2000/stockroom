// Three tiny helpers used by many pages.

// Shows "Loading", an error or "empty". Shows nothing when there are rows to list.
export function Status({ state, empty = "Nothing here yet." }) {
  if (state.error) return <p className="message error">{state.error}</p>;
  if (!state.data) return <p className="message">Loading…</p>;
  const rows = state.data.results ?? state.data;
  if (rows.length === 0) return <p className="message">{empty}</p>;
  return null;
}

// Previous / Next buttons
export function Pager({ data, page, setPage }) {
  if (!data || (!data.next && !data.previous)) return null;
  return (
    <div className="pager">
      <button disabled={!data.previous} onClick={() => setPage(page - 1)}>Previous</button>
      <span>Page {page}</span>
      <button disabled={!data.next} onClick={() => setPage(page + 1)}>Next</button>
    </div>
  );
}

// Reads all inputs of a submitted form: { name: value }
export function formValues(event) {
  event.preventDefault(); // stop the browser from reloading the page
  return Object.fromEntries(new FormData(event.target));
}
