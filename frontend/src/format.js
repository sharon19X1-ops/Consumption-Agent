export const usd = (v) =>
  v === null || v === undefined ? "—" : `$${Number(v).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;

export const num = (v) => Number(v || 0).toLocaleString("en-US");
