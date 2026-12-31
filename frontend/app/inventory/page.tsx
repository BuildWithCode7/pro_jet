"use client";
import { inr, INR_PER_USD } from "@/lib/money";


import { FormEvent, useEffect, useState } from "react";
import Replenishment from "@/components/Replenishment";
import Link from "next/link";
import { Boxes, Plus, Save, CheckCircle2, AlertTriangle } from "lucide-react";
import { api, Product } from "@/lib/api";

export default function InventoryPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [draftStock, setDraftStock] = useState<Record<string, number>>({});
  const [savingId, setSavingId] = useState<string | null>(null);
  const [savedBanner, setSavedBanner] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const [showCreate, setShowCreate] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newBrand, setNewBrand] = useState("");
  const [newCategory, setNewCategory] = useState("Electronics");
  const [newSubcategory, setNewSubcategory] = useState("Accessories");
  const [newSku, setNewSku] = useState("");
  const [newPrice, setNewPrice] = useState("7999");
  const [newMrp, setNewMrp] = useState("9999");
  const [newStock, setNewStock] = useState("25");
  const [newDesc, setNewDesc] = useState("");

  useEffect(() => {
    loadProducts();
  }, []);

  async function loadProducts() {
    setLoading(true);
    try {
      const list = await api.getProducts();
      setProducts(list);
      const map: Record<string, number> = {};
      list.forEach((p) => {
        map[p.id] = p.stock_qty;
      });
      setDraftStock(map);
    } catch (err) {
      console.error("Failed to fetch inventory:", err);
    } finally {
      setLoading(false);
    }
  }

  async function handleSaveStock(prod: Product) {
    const qty = draftStock[prod.id] ?? prod.stock_qty;
    setSavingId(prod.id);
    try {
      const updated = await api.updateProductStock(prod.slug, qty);
      setProducts((prev) => prev.map((p) => (p.id === prod.id ? updated : p)));
      setSavedBanner(`Updated stock for ${prod.sku} (${prod.brand}) to ${updated.stock_qty} units.`);
      setTimeout(() => setSavedBanner(null), 3000);
    } catch (err: any) {
      alert(err.message);
    } finally {
      setSavingId(null);
    }
  }

  async function handleCreateProduct(e: FormEvent) {
    e.preventDefault();
    try {
      await api.createProduct({
        title: newTitle,
        brand: newBrand,
        category: newCategory,
        subcategory: newSubcategory,
        sku: newSku,
        description: newDesc,
        price: Number(newPrice) / INR_PER_USD,
        mrp: Number(newMrp) / INR_PER_USD,
        stock_qty: Number(newStock),
      });
      setShowCreate(false);
      setNewTitle("");
      setNewBrand("");
      setNewSku("");
      setNewDesc("");
      await loadProducts();
    } catch (err: any) {
      alert(err.message);
    }
  }

  const totalUnits = products.reduce((a, p) => a + p.stock_qty, 0);
  const lowStockCount = products.filter((p) => p.stock_qty <= 15).length;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200 pb-6">
        <div>
          <h1 className="text-2xl font-black text-slate-950 flex items-center space-x-2">
            <Boxes className="w-6 h-6 text-amber-600" />
            <span>Seller Inventory &amp; Live Catalog Stock</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Inspect SKUs, pricing, warranties, and update live warehouse unit counts in real time.
          </p>
        </div>

        <button
          onClick={() => setShowCreate(!showCreate)}
          className="inline-flex items-center space-x-2 px-4 py-2.5 rounded-xl bg-amber-400 hover:bg-amber-500 text-slate-950 text-xs font-extrabold shadow-sm"
        >
          <Plus className="w-4 h-4" />
          <span>{showCreate ? "Close Form" : "Add Product Listing"}</span>
        </button>
      </div>

      {!loading && <Replenishment products={products} />}

      {/* Summary KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <span className="text-[11px] font-bold uppercase text-slate-500">Active SKUs</span>
          <p className="text-2xl font-black text-slate-950 mt-1">{products.length}</p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <span className="text-[11px] font-bold uppercase text-slate-500">Total Stock Units</span>
          <p className="text-2xl font-black text-emerald-700 mt-1">{totalUnits}</p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <span className="text-[11px] font-bold uppercase text-slate-500">Low Stock (&le; 15 units)</span>
          <p className="text-2xl font-black text-orange-600 mt-1 flex items-center space-x-2">
            <span>{lowStockCount}</span>
            {lowStockCount > 0 && <AlertTriangle className="w-5 h-5" />}
          </p>
        </div>
      </div>

      {savedBanner && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold flex items-center space-x-2">
          <CheckCircle2 className="w-4 h-4" />
          <span>{savedBanner}</span>
        </div>
      )}

      {showCreate && (
        <form
          onSubmit={handleCreateProduct}
          className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4"
        >
          <h2 className="text-sm font-extrabold text-slate-900">Create New Catalog Listing</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <input
              required
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Product Name / Title"
              className="sm:col-span-2 px-3 py-2 border border-slate-300 rounded-lg"
            />
            <input
              required
              value={newSku}
              onChange={(e) => setNewSku(e.target.value)}
              placeholder="SKU (e.g., EL-NEW-101)"
              className="px-3 py-2 border border-slate-300 rounded-lg uppercase"
            />
            <input
              required
              value={newBrand}
              onChange={(e) => setNewBrand(e.target.value)}
              placeholder="Brand Name"
              className="px-3 py-2 border border-slate-300 rounded-lg"
            />
            <select
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value)}
              className="px-3 py-2 border border-slate-300 rounded-lg bg-white"
            >
              <option>Electronics</option>
              <option>Mobiles &amp; Laptops</option>
              <option>Fashion &amp; Apparel</option>
              <option>Furniture</option>
              <option>Home Decor</option>
              <option>Health &amp; Medical</option>
              <option>Workout Supplements</option>
              <option>Home &amp; Kitchen</option>
            </select>
            <input
              required
              value={newSubcategory}
              onChange={(e) => setNewSubcategory(e.target.value)}
              placeholder="Subcategory"
              className="px-3 py-2 border border-slate-300 rounded-lg"
            />
            <input
              required
              type="number"
              step="0.01"
              value={newPrice}
              onChange={(e) => setNewPrice(e.target.value)}
              placeholder="Sale Price (₹)"
              className="px-3 py-2 border border-slate-300 rounded-lg"
            />
            <input
              required
              type="number"
              step="0.01"
              value={newMrp}
              onChange={(e) => setNewMrp(e.target.value)}
              placeholder="List MRP (₹)"
              className="px-3 py-2 border border-slate-300 rounded-lg"
            />
            <input
              required
              type="number"
              value={newStock}
              onChange={(e) => setNewStock(e.target.value)}
              placeholder="Opening Stock Qty"
              className="px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>
          <textarea
            required
            rows={2}
            value={newDesc}
            onChange={(e) => setNewDesc(e.target.value)}
            placeholder="Product description and required details..."
            className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg"
          />
          <button
            type="submit"
            className="px-5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold"
          >
            Publish Listing
          </button>
        </form>
      )}

      {/* Inventory Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading product inventory...</div>
        ) : (
          <table className="w-full text-left border-collapse text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase text-[10px]">
              <tr>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">SKU</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Price / MRP</th>
                <th className="px-4 py-3">Policy &amp; Warranty</th>
                <th className="px-4 py-3">Current Stock</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {products.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <div className="flex items-center space-x-3">
                      <div className="w-12 h-12 rounded-lg bg-white border border-slate-200 p-1 shrink-0">
                        <img
                          src={p.image_url}
                          alt={p.title}
                          className="w-full h-full object-contain"
                        />
                      </div>
                      <div className="max-w-xs">
                        <Link
                          href={`/products/${p.slug}`}
                          className="font-bold text-slate-900 hover:text-amber-700 line-clamp-1"
                        >
                          {p.title}
                        </Link>
                        <p className="text-[11px] text-slate-500">
                          {p.brand} &bull; {p.rating.toFixed(1)}&#9733; ({p.review_count})
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono font-semibold text-slate-700">{p.sku}</td>
                  <td className="px-4 py-3 text-slate-600">{p.category}</td>
                  <td className="px-4 py-3">
                    <span className="font-extrabold text-slate-950">{inr(p.price)}</span>
                    <span className="block text-[10px] text-slate-400 line-through">
                      {inr(p.mrp)}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    <span>{p.return_window_days}d Return</span>
                    <span className="block text-[10px] text-slate-400">
                      {p.warranty_months > 0 ? `${p.warranty_months}M Warranty` : "No Mfr Warranty"}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <input
                      type="number"
                      min={0}
                      max={10000}
                      value={draftStock[p.id] ?? p.stock_qty}
                      onChange={(e) =>
                        setDraftStock((prev) => ({
                          ...prev,
                          [p.id]: Math.max(0, Number(e.target.value)),
                        }))
                      }
                      className="w-20 px-2.5 py-1.5 border border-slate-300 rounded-lg font-bold text-slate-900 bg-white"
                    />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => handleSaveStock(p)}
                      disabled={savingId === p.id}
                      className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-bold transition"
                    >
                      <Save className="w-3.5 h-3.5" />
                      <span>{savingId === p.id ? "Saving..." : "Update"}</span>
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
