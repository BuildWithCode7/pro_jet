// Storefront demo rate. API prices and payment settlement are in USD.
export const INR_PER_USD = 80;
const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", minimumFractionDigits: 0, maximumFractionDigits: 2,
});
export const inr = (usd: number) => rupees.format(Math.round(usd * 100) * INR_PER_USD / 100);

// Preserve API budget semantics without changing the customer's visible message.
export const budgetToUsd = (text: string) =>
  text.replace(/(?:₹|\bRs\.?|\bINR)\s*([\d,]+(?:\.\d+)?)/gi, (original, amount) => {
    const value = Number(amount.replaceAll(",", ""));
    return Number.isFinite(value) ? "$" + (value / INR_PER_USD).toFixed(2) : original;
  });

export const localisePrices = (text: string) =>
  text.replace(/\$([\d,]+(?:\.\d+)?)/g, (_, amount) => inr(Number(amount.replaceAll(",", ""))));
