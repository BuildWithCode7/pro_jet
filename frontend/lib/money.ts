// Storefront demo rate. API prices and payment settlement are in USD.
export const INR_PER_USD = 80;
const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", minimumFractionDigits: 0, maximumFractionDigits: 2,
});
export const inr = (usd: number) => rupees.format(Math.round(usd * 100) * INR_PER_USD / 100);

export const localisePrices = (text: string) =>
  text.replace(/\$([\d,]+(?:\.\d+)?)/g, (_, amount) => inr(Number(amount.replaceAll(",", ""))));


// The API also returns a numbered list for text-only clients. The chat shows
// interactive cards in its place and keeps the optional question below them.
export function shoppingTurn(reply: string, count: number) {
  if (!count || !reply.includes("\n1. ")) return { text: localisePrices(reply) };
  const [list, ...after] = reply.split("\n\n");
  const rows = list.split("\n");
  if (rows.length !== count + 1) return { text: localisePrices(reply) };
  return { text: rows[0], afterProducts: after.join("\n\n") };
}
