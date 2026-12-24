import "./globals.css";
import Link from "next/link";
import Navbar from "@/components/Navbar";
import CartDrawer from "@/components/CartDrawer";
import ChatWidget from "@/components/ChatWidget";
import { StoreProvider } from "@/components/StoreContext";

export const metadata = {
  title: "ShopSphere India — Online Shopping for Electronics, Mobiles, Fashion & Home",
  description:
    "Amazon/Flipkart-style multi-category storefront with AI studio photography, live stock inventory, instant checkout, and order tracking.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#f1f3f6] text-slate-900 flex flex-col">
        <StoreProvider>
          <Navbar />
          <CartDrawer />
          <main className="flex-1">{children}</main>
          <ChatWidget />

          <footer className="bg-slate-950 text-slate-300 mt-12 border-t border-slate-800">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 grid grid-cols-2 md:grid-cols-4 gap-8 text-xs">
              <div className="space-y-2.5">
                <h4 className="font-bold text-white text-sm">ShopSphere Marketplace</h4>
                <p className="text-slate-400 leading-relaxed">
                  Complete multi-category e-commerce marketplace featuring real-time inventory
                  tracking, verified buyer reviews, instant checkout, and easy returns.
                </p>
              </div>
              <div className="space-y-2">
                <h4 className="font-bold text-white uppercase tracking-wider text-[11px]">Shop Categories</h4>
                <ul className="space-y-1.5 text-slate-400">
                  <li><Link href="/?category=Electronics" className="hover:text-white">Electronics</Link></li>
                  <li><Link href="/?category=Mobiles%20%26%20Laptops" className="hover:text-white">Mobiles &amp; Laptops</Link></li>
                  <li><Link href="/?category=Fashion%20%26%20Apparel" className="hover:text-white">Fashion &amp; Apparel</Link></li>
                  <li><Link href="/?category=Health%20%26%20Medical" className="hover:text-white">Health &amp; Medical</Link></li>
                  <li><Link href="/?category=Workout%20Supplements" className="hover:text-white">Workout Supplements</Link></li>
                  <li><Link href="/?category=Home%20%26%20Kitchen" className="hover:text-white">Home &amp; Kitchen</Link></li>
                </ul>
              </div>
              <div className="space-y-2">
                <h4 className="font-bold text-white uppercase tracking-wider text-[11px]">Your Account</h4>
                <ul className="space-y-1.5 text-slate-400">
                  <li><Link href="/orders" className="hover:text-white">Your Orders &amp; Tracking</Link></li>
                  <li><Link href="/search-agent" className="hover:text-white">AI Search Agent</Link></li>
                  <li><Link href="/?wishlist=true" className="hover:text-white">Saved Wishlist</Link></li>
                  <li><Link href="/checkout" className="hover:text-white">Checkout &amp; Promos</Link></li>
                  <li><Link href="/chat" className="hover:text-white">24/7 Support Chat</Link></li>
                </ul>
              </div>
              <div className="space-y-2">
                <h4 className="font-bold text-white uppercase tracking-wider text-[11px]">Seller &amp; Support Ops</h4>
                <ul className="space-y-1.5 text-slate-400">
                  <li><Link href="/inventory" className="hover:text-white">Seller Stock &amp; Catalog</Link></li>
                  <li><Link href="/inbox" className="hover:text-white">Support Agent Inbox</Link></li>
                  <li><Link href="/knowledge" className="hover:text-white">Store Policy KB</Link></li>
                  <li>Promo Code: <strong className="text-amber-400">WELCOME10</strong></li>
                </ul>
              </div>
            </div>
            <div className="border-t border-slate-900 py-4 text-center text-[11px] text-slate-500">
              ShopSphere E-Commerce &amp; Customer Support Platform &copy; 2026
            </div>
          </footer>
        </StoreProvider>
      </body>
    </html>
  );
}
