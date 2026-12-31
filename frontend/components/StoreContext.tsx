"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { api, type Product } from "@/lib/api";

export interface CartItem {
  key: string;
  product_id: string;
  slug: string;
  title: string;
  brand: string;
  image_url: string;
  price: number;
  mrp: number;
  selected_variant: string;
  quantity: number;
  stock_qty: number;
  delivery_days: number;
}

interface StoreContextValue {
  cart: CartItem[];
  wishlist: string[];
  cartOpen: boolean;
  setCartOpen: (open: boolean) => void;
  locationZip: string;
  setLocationZip: (zip: string) => void;
  toast: string | null;
  addToCart: (product: Product, variant?: string, quantity?: number, openDrawer?: boolean) => void;
  toggleWishlist: (product: Product) => void;
  isWishlisted: (productId: string) => boolean;
  updateQty: (key: string, quantity: number) => void;
  removeItem: (key: string) => void;
  clearCart: () => void;
  itemCount: number;
  subtotal: number;
  totalSavings: number;
}

const StoreContext = createContext<StoreContextValue | undefined>(undefined);

const CART_STORAGE_KEY = "shopsphere_cart_v1";
const WISHLIST_STORAGE_KEY = "shopsphere_wishlist_v1";
const LOC_STORAGE_KEY = "shopsphere_location_v1";

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const [cart, setCart] = useState<CartItem[]>([]);
  const [wishlist, setWishlist] = useState<string[]>([]);
  const [cartOpen, setCartOpen] = useState(false);
  const [locationZip, setLocationZipState] = useState("560001");
  const [toast, setToast] = useState<string | null>(null);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    try {
      const saved = localStorage.getItem(CART_STORAGE_KEY);
      if (saved) {
        const items: CartItem[] = JSON.parse(saved);
        setCart(items);
        // Refresh saved prices without replacing edits made while the requests run.
        for (const id of Array.from(new Set(items.map(item => item.product_id)))) {
          api.getProduct(id).then(({ price, mrp }) => {
            setCart(current => current.map(item => item.product_id === id ? { ...item, price, mrp } : item));
          }).catch(() => { /* Checkout revalidates prices if the catalog is offline. */ });
        }
      }
      const savedWish = localStorage.getItem(WISHLIST_STORAGE_KEY);
      if (savedWish) setWishlist(JSON.parse(savedWish));
      const savedLoc = localStorage.getItem(LOC_STORAGE_KEY);
      if (savedLoc && /^[1-9]\d{5}$/.test(savedLoc)) setLocationZipState(savedLoc);
    } catch {
      // ignore storage errors
    } finally {
      setHydrated(true);
    }
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    try {
      localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(cart));
      localStorage.setItem(WISHLIST_STORAGE_KEY, JSON.stringify(wishlist));
    } catch {
      // ignore
    }
  }, [cart, wishlist, hydrated]);

  const setLocationZip = (zip: string) => {
    setLocationZipState(zip);
    try {
      localStorage.setItem(LOC_STORAGE_KEY, zip);
    } catch {
      // ignore
    }
  };

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => {
      setToast((prev) => (prev === msg ? null : prev));
    }, 2600);
  };

  const toggleWishlist = (product: Product) => {
    setWishlist((prev) => {
      const exists = prev.includes(product.id);
      if (exists) {
        showToast(`Removed "${product.brand} ${product.subcategory}" from Wishlist`);
        return prev.filter((id) => id !== product.id);
      }
      showToast(`Saved "${product.brand} ${product.subcategory}" to Wishlist`);
      return [...prev, product.id];
    });
  };

  const isWishlisted = (productId: string) => wishlist.includes(productId);

  const addToCart = (
    product: Product,
    variant?: string,
    quantity = 1,
    openDrawer = false
  ) => {
    const defaultVariant =
      variant ||
      product.variants
        ?.map((v) => v.options?.[0])
        .filter(Boolean)
        .join(" / ") ||
      "Standard";
    const key = `${product.id}::${defaultVariant}`;

    setCart((prev) => {
      const existing = prev.find((i) => i.key === key);
      if (existing) {
        return prev.map((i) =>
          i.key === key
            ? { ...i, quantity: Math.min(product.stock_qty, i.quantity + quantity) }
            : i
        );
      }
      return [
        ...prev,
        {
          key,
          product_id: product.id,
          slug: product.slug,
          title: product.title,
          brand: product.brand,
          image_url: product.image_url,
          price: product.price,
          mrp: product.mrp,
          selected_variant: defaultVariant,
          quantity: Math.min(product.stock_qty, quantity),
          stock_qty: product.stock_qty,
          delivery_days: product.delivery_days,
        },
      ];
    });

    showToast(`Added "${product.brand} ${product.subcategory}" to Cart`);
    if (openDrawer) setCartOpen(true);
  };

  const updateQty = (key: string, quantity: number) => {
    if (quantity <= 0) {
      removeItem(key);
      return;
    }
    setCart((prev) =>
      prev.map((item) =>
        item.key === key ? { ...item, quantity: Math.min(item.stock_qty, quantity) } : item
      )
    );
  };

  const removeItem = (key: string) => {
    setCart((prev) => prev.filter((i) => i.key !== key));
  };

  const clearCart = () => setCart([]);

  const itemCount = cart.reduce((acc, i) => acc + i.quantity, 0);
  const subtotal = Number(cart.reduce((acc, i) => acc + i.price * i.quantity, 0).toFixed(2));
  const totalSavings = Number(
    cart.reduce((acc, i) => acc + Math.max(0, i.mrp - i.price) * i.quantity, 0).toFixed(2)
  );

  return (
    <StoreContext.Provider
      value={{
        cart,
        wishlist,
        cartOpen,
        setCartOpen,
        locationZip,
        setLocationZip,
        toast,
        addToCart,
        toggleWishlist,
        isWishlisted,
        updateQty,
        removeItem,
        clearCart,
        itemCount,
        subtotal,
        totalSavings,
      }}
    >
      {children}
      {toast && (
        <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 bg-slate-900 text-white text-xs font-semibold px-4 py-2.5 rounded-full shadow-lg border border-slate-700 flex items-center space-x-2 animate-fade-in">
          <span className="w-2 h-2 rounded-full bg-emerald-400" />
          <span>{toast}</span>
        </div>
      )}
    </StoreContext.Provider>
  );
}

export function useStore() {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error("useStore must be used inside StoreProvider");
  return ctx;
}
