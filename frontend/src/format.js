export const money = (value) =>
  Number(value).toLocaleString("en-IN", { style: "currency", currency: "INR" });
export const qty = (value) => Number(value).toLocaleString("en-IN", { maximumFractionDigits: 3 });
export const when = (value) =>
  new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
