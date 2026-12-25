"use client";

import { useEffect, useState } from "react";
import { getStockPlan, planCsv, type Product, type StockPlan } from "@/lib/api";

export default function Replenishment({ products }: { products: Product[] }) {
  const [lead, setLead] = useState(7);
  const [buffer, setBuffer] = useState(3);
  const [demo, setDemo] = useState(false);
  const [plan, setPlan] = useState<StockPlan>();
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setError(false);
    setPlan(undefined);
    getStockPlan(lead, buffer, demo, controller.signal)
      .then(data => { if (!controller.signal.aborted) setPlan(data); })
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [lead, buffer, demo, products]);
  const items = plan?.rows.filter(row => row.suggested || row.status === "empty") ?? [];
  return <details className="rounded-xl bg-white p-4 shadow-sm">
    <summary className="cursor-pointer font-bold">Restock planner · {plan ? items.length + " items to review" : "View estimates"}</summary>
    <div className="my-4 flex flex-wrap items-center gap-4 text-sm">
      <label>Lead time <select value={lead} onChange={e => setLead(Number(e.target.value))}>
        {[3,7,14,28].map(n => <option key={n} value={n}>{n} days</option>)}</select></label>
      <label>Safety buffer <select value={buffer} onChange={e => setBuffer(Number(e.target.value))}>
        {[0,3,7,14].map(n => <option key={n} value={n}>{n} days</option>)}</select></label>
      <label><input type="checkbox" checked={demo} onChange={e => setDemo(e.target.checked)} /> Simulated example</label>
      {plan && items.length > 0 && <a className="text-blue-700 underline" download="restock.csv"
        href={"data:text/csv;charset=utf-8," + encodeURIComponent(planCsv(plan))}>Export CSV</a>}
    </div>
    {error && <p>Unable to load stock estimates.</p>}
    {plan && <p className="text-sm text-slate-600">{plan.scenario ? "Simulated figures" : "Store orders"} · Last {plan.window} days.
      Estimates require {plan.minimum_orders} orders per item. Review open purchase orders before buying.</p>}
    {items.map(row => <div key={row.sku} className="flex justify-between gap-3 border-b py-3 text-sm">
      <div>{row.title}<p className="text-xs text-slate-500">{row.sku} · {row.stock} left · {row.units} ordered</p></div>
      <strong className="shrink-0">{row.suggested === null ? "Manual review" : "Reorder " + row.suggested}</strong>
    </div>)}
  </details>;
}
