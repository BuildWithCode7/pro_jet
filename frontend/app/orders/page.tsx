"use client";
import { inr } from "@/lib/money";


import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import {
  Package,
  Truck,
  CheckCircle2,
  Clock,
  Search,
  RotateCcw,
  XCircle,
  MessageSquare,
  MapPin,
} from "lucide-react";
import { api, Order } from "@/lib/api";

const TRACKING_STEPS = [
  { key: "placed", label: "Ordered" },
  { key: "confirmed", label: "Confirmed" },
  { key: "packed", label: "Packed" },
  { key: "shipped", label: "Shipped" },
  { key: "out_for_delivery", label: "Out for Delivery" },
  { key: "delivered", label: "Delivered" },
];

export default function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [orderLookup, setOrderLookup] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  // Modal states
  const [returnTarget, setReturnTarget] = useState<Order | null>(null);
  const [returnReason, setReturnReason] = useState("Size / fit not as expected");
  const [resolutionType, setResolutionType] = useState("refund");
  const [returnComments, setReturnComments] = useState("");
  const [actionBusy, setActionBusy] = useState(false);

  useEffect(() => {
    loadOrders();
  }, [statusFilter]);

  async function loadOrders(searchRef?: string) {
    setLoading(true);
    try {
      const data = await api.getOrders({
        order_number: (searchRef !== undefined ? searchRef : orderLookup) || undefined,
        status: statusFilter,
      });
      setOrders(data);
    } catch (err) {
      console.error("Failed to fetch orders:", err);
    } finally {
      setLoading(false);
    }
  }

  function handleSearchSubmit(e: FormEvent) {
    e.preventDefault();
    loadOrders(orderLookup);
  }

  async function handleCancelOrder(orderNumber: string) {
    if (!confirm(`Cancel order ${orderNumber}? Any online payment will be refunded automatically.`)) return;
    setActionBusy(true);
    try {
      await api.cancelOrder(orderNumber, "Cancelled by customer in Orders portal");
      await loadOrders();
    } catch (err: any) {
      alert(err.message);
    } finally {
      setActionBusy(false);
    }
  }

  async function handleReturnSubmit(e: FormEvent) {
    e.preventDefault();
    if (!returnTarget) return;
    setActionBusy(true);
    try {
      await api.requestReturn(returnTarget.order_number, {
        reason: returnReason,
        resolution_type: resolutionType,
        comments: returnComments || undefined,
      });
      setReturnTarget(null);
      setReturnComments("");
      await loadOrders();
    } catch (err: any) {
      alert(err.message);
    } finally {
      setActionBusy(false);
    }
  }

  const getStepIndex = (status: string) => {
    const idx = TRACKING_STEPS.findIndex((s) => s.key === status);
    return idx >= 0 ? idx : 0;
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-slate-200 pb-6">
        <div>
          <h1 className="text-2xl font-black text-slate-950 flex items-center space-x-2">
            <Package className="w-6 h-6 text-amber-600" />
            <span>Your Orders &amp; Live Tracking</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Track real-time carrier milestones, download receipts, cancel shipments, or initiate 30-day returns.
          </p>
        </div>

        <form onSubmit={handleSearchSubmit} className="flex space-x-2 w-full md:w-80">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={orderLookup}
              onChange={(e) => setOrderLookup(e.target.value)}
              placeholder="Search Order # (e.g., ORD-2026-1001)"
              className="w-full pl-9 pr-3 py-2 text-xs border border-slate-300 rounded-lg bg-white outline-none focus:ring-2 focus:ring-amber-400"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold"
          >
            Track
          </button>
        </form>
      </div>

      {/* Status Filter Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { key: "all", label: "All Orders" },
          { key: "out_for_delivery", label: "Out for Delivery" },
          { key: "shipped", label: "In Transit" },
          { key: "delivered", label: "Delivered" },
          { key: "return_requested", label: "Returns" },
          { key: "cancelled", label: "Cancelled" },
        ].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setStatusFilter(tab.key)}
            className={`px-3.5 py-1.5 rounded-full text-xs font-bold border transition ${
              statusFilter === tab.key
                ? "bg-slate-900 text-white border-slate-900"
                : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Orders List */}
      {loading ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-sm text-slate-500">
          Loading order history...
        </div>
      ) : orders.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center space-y-3">
          <Package className="w-12 h-12 text-slate-300 mx-auto" />
          <p className="text-sm font-bold text-slate-900">No matching orders found</p>
          <button
            onClick={() => {
              setOrderLookup("");
              setStatusFilter("all");
              loadOrders("");
            }}
            className="text-xs font-bold text-amber-700 hover:underline"
          >
            Show all orders
          </button>
        </div>
      ) : (
        <div className="space-y-6">
          {orders.map((order) => {
            const isTerminated = order.status === "awaiting_payment" || order.status === "cancelled" || order.status === "return_requested";
            const activeIdx = getStepIndex(order.status);

            return (
              <div
                key={order.id}
                className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden"
              >
                {/* Order Summary Top Strip */}
                <div className="bg-slate-50 border-b border-slate-200 px-6 py-4 flex flex-wrap items-center justify-between gap-4 text-xs">
                  <div className="flex flex-wrap gap-6">
                    <div>
                      <span className="text-slate-500 uppercase text-[10px] font-bold block">Order Placed</span>
                      <span className="font-semibold text-slate-900">
                        {new Date(order.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500 uppercase text-[10px] font-bold block">Total</span>
                      <span className="font-extrabold text-slate-900">{inr(order.total_amount)}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 uppercase text-[10px] font-bold block">Carrier &amp; Tracking</span>
                      <span className="font-mono font-semibold text-slate-800">
                        {order.carrier} &bull; {order.tracking_number}
                      </span>
                    </div>
                  </div>

                  <div className="text-right">
                    <span className="text-slate-500 uppercase text-[10px] font-bold block">Order #</span>
                    <span className="font-mono font-extrabold text-slate-950">{order.order_number}</span>
                  </div>
                </div>

                {/* Tracking Progress Bar */}
                <div className="p-6 space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center space-x-2">
                      {order.status === "delivered" ? (
                        <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                      ) : order.status === "cancelled" ? (
                        <XCircle className="w-5 h-5 text-red-600" />
                      ) : (
                        <Truck className="w-5 h-5 text-amber-600" />
                      )}
                      <h2 className="text-base font-extrabold text-slate-950 capitalize">
                        {order.status.replaceAll("_", " ")}
                      </h2>
                      {!isTerminated && order.status !== "delivered" && (
                        <span className="text-xs font-semibold text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full">
                          Arriving {order.estimated_delivery}
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {["placed", "confirmed", "packed", "shipped", "out_for_delivery"].includes(
                        order.status
                      ) && (
                        <button
                          onClick={() => handleCancelOrder(order.order_number)}
                          disabled={actionBusy}
                          className="px-3 py-1.5 rounded-lg border border-red-200 text-red-700 hover:bg-red-50 text-xs font-bold transition"
                        >
                          Cancel Order
                        </button>
                      )}
                      {order.status === "delivered" && (
                        <button
                          onClick={() => setReturnTarget(order)}
                          className="px-3 py-1.5 rounded-lg border border-amber-300 bg-amber-50 hover:bg-amber-100 text-amber-950 text-xs font-bold inline-flex items-center space-x-1 transition"
                        >
                          <RotateCcw className="w-3.5 h-3.5" />
                          <span>Return or Replace</span>
                        </button>
                      )}
                      <Link
                        href="/chat"
                        className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold inline-flex items-center space-x-1 transition"
                      >
                        <MessageSquare className="w-3.5 h-3.5" />
                        <span>Get Order Help</span>
                      </Link>
                    </div>
                  </div>

                  {/* Visual Stepper */}
                  {!isTerminated && (
                    <div className="grid grid-cols-6 gap-1 pt-2">
                      {TRACKING_STEPS.map((step, idx) => {
                        const completed = idx <= activeIdx;
                        return (
                          <div key={step.key} className="space-y-1.5">
                            <div
                              className={`h-2 rounded-full ${
                                completed ? "bg-emerald-600" : "bg-slate-200"
                              }`}
                            />
                            <p
                              className={`text-[10px] sm:text-xs font-semibold text-center ${
                                completed ? "text-emerald-800" : "text-slate-400"
                              }`}
                            >
                              {step.label}
                            </p>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {/* Line Items + Carrier Events Grid */}
                  <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 pt-2 border-t border-slate-100">
                    <div className="lg:col-span-7 space-y-3">
                      {order.items.map((item) => (
                        <div key={item.id} className="flex items-center justify-between gap-3 text-xs">
                          <div className="flex items-center space-x-3">
                            <Link
                              href={`/products/${item.product_slug}`}
                              className="w-16 h-16 rounded-xl overflow-hidden bg-white p-1 border border-slate-200 shrink-0"
                            >
                              <img
                                src={item.image_url}
                                alt={item.product_title}
                                className="w-full h-full object-contain"
                              />
                            </Link>
                            <div>
                              <Link
                                href={`/products/${item.product_slug}`}
                                className="font-bold text-slate-900 hover:text-amber-700 line-clamp-2"
                              >
                                {item.product_title}
                              </Link>
                              <p className="text-slate-500 mt-0.5">
                                {item.selected_variant} &bull; Qty: {item.quantity} &bull;{" "}
                                {item.return_window_days}-day returns
                              </p>
                            </div>
                          </div>
                          <span className="font-bold text-slate-900 shrink-0">
                            {inr(item.line_total)}
                          </span>
                        </div>
                      ))}
                    </div>

                    {/* Carrier Timeline */}
                    <div className="lg:col-span-5 bg-slate-50 rounded-xl p-4 border border-slate-100 space-y-2.5">
                      <p className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500 flex items-center space-x-1">
                        <MapPin className="w-3.5 h-3.5 text-amber-600" />
                        <span>Live Carrier Updates</span>
                      </p>
                      <div className="space-y-2.5">
                        {[...(order.tracking_events || [])].reverse().map((ev, i) => (
                          <div key={i} className="flex items-start space-x-2 text-xs">
                            <Clock className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                            <div>
                              <p className="font-bold text-slate-900">{ev.title}</p>
                              <p className="text-[11px] text-slate-600">{ev.detail}</p>
                              <p className="text-[10px] text-slate-400">
                                {ev.location} &bull; {new Date(ev.timestamp).toLocaleString()}
                              </p>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Return / Replace Modal */}
      {returnTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <form
            onSubmit={handleReturnSubmit}
            className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-md w-full p-6 space-y-4"
          >
            <h3 className="text-base font-black text-slate-950">
              Return / Replace Order {returnTarget.order_number}
            </h3>
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">Resolution Type</label>
              <select
                value={resolutionType}
                onChange={(e) => setResolutionType(e.target.value)}
                className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
              >
                <option value="refund">Full Refund ({inr(returnTarget.total_amount)})</option>
                <option value="replacement">Free Express Replacement</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">Reason for Return</label>
              <select
                value={returnReason}
                onChange={(e) => setReturnReason(e.target.value)}
                className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
              >
                <option>Size / fit not as expected</option>
                <option>Damaged or defective item received</option>
                <option>Wrong item delivered</option>
                <option>No longer needed</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">Additional Notes</label>
              <textarea
                rows={3}
                value={returnComments}
                onChange={(e) => setReturnComments(e.target.value)}
                placeholder="Describe any issue so pickup courier can verify cleanly..."
                className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg"
              />
            </div>
            <div className="flex justify-end space-x-2 pt-2">
              <button
                type="button"
                onClick={() => setReturnTarget(null)}
                className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-bold text-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={actionBusy}
                className="px-5 py-2 rounded-lg bg-amber-400 hover:bg-amber-500 text-slate-950 text-xs font-extrabold"
              >
                {actionBusy ? "Submitting..." : "Confirm Return Pickup"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
