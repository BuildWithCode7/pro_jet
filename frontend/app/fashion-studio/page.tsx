"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useStore } from "@/components/StoreContext";
import { fetchJson, Product } from "@/lib/api";
import { inr } from "@/lib/money";
import { tryOn } from "@/lib/tryOn";

type Look = [Product, Product];
const field = "rounded-xl border border-slate-300 bg-white p-3 text-sm";
const action = "rounded-xl bg-blue-700 px-5 py-3 text-sm font-bold text-white disabled:opacity-50";
const pictured: Record<string, string> = {
  "urbanweave-cotton-hoodie": "Forest Olive",
  "threadcraft-oxford-button-shirt": "Sky Blue",
  "denimforge-slim-stretch-jeans": "Deep Indigo",
};

function usePreview(url: string) {
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
}

export default function Studio() {
  const { addToCart } = useStore();
  const [prompt, setPrompt] = useState("");
  const [size, setSize] = useState("");
  const [waist, setWaist] = useState("");
  const [keep, setKeep] = useState("");
  const [looks, setLooks] = useState<Look[]>([]);
  const [index, setIndex] = useState(0);
  const [searching, setSearching] = useState(true);
  const [error, setError] = useState("");
  const [file, setFile] = useState<File>();
  const [original, setOriginal] = useState("");
  const [preview, setPreview] = useState("");
  const [consent, setConsent] = useState(false);
  const [progress, setProgress] = useState("");
  const [notice, setNotice] = useState("");
  const pending = useRef<AbortController>();
  const search = useRef<AbortController>();
  const look = looks[index];
  usePreview(original);
  usePreview(preview);

  function reset() {
    pending.current?.abort();
    setProgress(""); setPreview(""); setNotice("");
  }

  async function find() {
    search.current?.abort();
    const controller = search.current = new AbortController();
    reset(); setSearching(true); setError(""); setLooks([]); setIndex(0);
    try {
      const params = new URLSearchParams({prompt, size, waist, keep});
      const results = await fetchJson<Look[]>("/store/outfits?" + params, {signal: controller.signal});
      if (!controller.signal.aborted) setLooks(results);
    } catch {
      if (!controller.signal.aborted) setError("Couldn’t load the catalog. Please try again.");
    } finally {
      if (!controller.signal.aborted) setSearching(false);
    }
  }

  useEffect(() => {
    void find();
    return () => { search.current?.abort(); pending.current?.abort(); };
  }, []);

  async function generate() {
    if (!file || !consent || !look) return;
    reset();
    const controller = pending.current = new AbortController();
    const timer = setTimeout(() => {
      if (pending.current === controller) {
        controller.abort(); setProgress(""); setNotice("Preview timed out. Try again later.");
      }
    }, 300000);
    try {
      const url = await tryOn(file, [look[1].image_url, look[0].image_url],
        s => { if (!controller.signal.aborted) setProgress(s); }, controller.signal);
      if (controller.signal.aborted) URL.revokeObjectURL(url);
      else setPreview(url);
    } catch {
      if (!controller.signal.aborted) setNotice("Preview failed. Check your photo or retry when the free GPU is available.");
    } finally {
      clearTimeout(timer);
      if (pending.current === controller) setProgress("");
    }
  }

  const sizesMatch = look?.every((p,i) => p.variants[0]?.options.includes(i ? waist : size));

  return <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 text-slate-900">
    <header className="rounded-3xl bg-blue-950 p-7 text-white">
      <p className="text-xs font-bold uppercase tracking-widest text-amber-300">ShopSphere / Fashion studio</p>
      <h1 className="mt-3 text-3xl font-bold">Virtual Trial Room</h1>
      <p className="mt-2 text-blue-100">Pair a shirt or hoodie with jeans. Try your favourite combination on your own photo.</p>
    </header>
    <form className="flex flex-wrap gap-2" onSubmit={e => {e.preventDefault(); void find();}}>
      <input aria-label="Style and budget" className={field+" min-w-48 flex-1"} maxLength={300} value={prompt}
        onChange={e => setPrompt(e.target.value)} placeholder="Try “office shirt and jeans under ₹9,000”" />
      <select className={field} aria-label="Top size" value={size} onChange={e => setSize(e.target.value)}>
        <option value="">Any top size</option>{["S","M","L","XL","XXL"].map(s => <option key={s}>{s}</option>)}
      </select>
      <select className={field} aria-label="Waist" value={waist} onChange={e => setWaist(e.target.value)}>
        <option value="">Any waist</option>{[30,32,34,36,38].map(w => <option key={w}>{w}W</option>)}
      </select>
      <button className={action}>Find outfits</button>
      {keep && <button type="button" className={field} onClick={() => setKeep("")}>Keeping {keep} ×</button>}
    </form>
    <p role="status">{searching ? "Checking stock…" : error || (!look && "No matching pair. Try a different budget, size or style.")}</p>
    {look && <div className="grid gap-6 lg:grid-cols-2">
      <section className="space-y-4">
        <div className="flex gap-2">{looks.map(([top, bottom], i) =>
          <button key={i} aria-pressed={index === i} className={field+(index === i ? " ring-2 ring-blue-600" : "")}
            onClick={() => {reset(); setIndex(i);}}>Look {i+1} · {inr(Number(top.price)+Number(bottom.price))}</button>)}</div>
        {look.map((p,i) => <article key={p.id} className="flex gap-4 rounded-2xl border bg-white p-4">
          <img src={p.image_url} alt={p.title} className="w-1/3 rounded-xl object-contain"/>
          <div className="space-y-3">
            <Link href={"/products/"+p.slug} className="font-semibold hover:underline">{p.title}</Link>
            <p>{inr(p.price)} · {p.stock_qty} in stock</p>
            <p className="text-sm text-slate-600">{pictured[p.slug]} {p.variants[0]?.options.join(" · ")}</p>
            <button className="text-sm font-bold text-blue-700" onClick={() => setKeep(keep === p.slug ? "" : p.slug)}>
              {keep === p.slug ? "Release" : "Keep"} {i ? "jeans" : "top"} for next search</button>
          </div>
        </article>)}
        <button className={action+" w-full"} disabled={!sizesMatch}
          onClick={() => look.forEach((p,i) => addToCart(p, [i ? waist : size, pictured[p.slug]].filter(Boolean).join(" / "), 1, i === 1))}>
          {sizesMatch ? "Add both to cart" : size && waist ? "Size unavailable · Select Find outfits again" : "Choose top size and waist to add both"}</button>
        <p className="text-xs text-slate-500">Stock is tracked per product. Only pictured colours are used.</p>
      </section>
      <section className="space-y-4 rounded-3xl border bg-white p-6">
        <h2 className="text-xl font-bold">See it on you</h2>
        <p className="text-sm">Use a clear, fully clothed, front-facing full-body photo of yourself. JPEG or PNG, up to 8 MB.</p>
        {original && <div className="flex gap-2">{[original, preview].map((src,i) => src &&
          <figure className="flex-1" key={i}><img src={src} className="max-h-96 w-full object-contain" alt={i ? "AI preview" : "Original"}/>
          <figcaption className="text-center text-xs">{i ? "AI preview" : "Original"}</figcaption></figure>)}</div>}
        {file ? <button className="text-sm font-bold text-blue-700" onClick={() => {
          reset(); setOriginal(""); setFile(undefined); setConsent(false);
        }}>Remove local photo and preview</button> :
        <input className="w-full text-sm" type="file" accept="image/jpeg,image/png" onChange={e => {
          const f = e.target.files?.[0];
          if (!f) return;
          if (!["image/jpeg","image/png"].includes(f.type) || f.size > 8*1024*1024) {
            setNotice("Choose a JPEG or PNG under 8 MB."); e.target.value = ""; return;
          }
          reset(); setFile(f); setOriginal(URL.createObjectURL(f));
        }}/>}
        <label className="flex items-start gap-3 text-sm"><input className="mt-1" type="checkbox" checked={consent}
          onChange={e => {setConsent(e.target.checked); reset();}}/>
          I’m 18+ and agree to send my photo and intermediate preview to the public FASHN demo on Hugging Face. The service may retain files or make them accessible by link. Use a non-sensitive photo.</label>
        {progress ? <button className={action} onClick={reset}>Stop waiting</button> :
          <button className={action} disabled={!file || !consent} onClick={generate}>Try on this look</button>}
        <p role="status" className="text-sm">{progress || notice}</p>
        <p className="text-xs text-slate-500">Free shared GPU · Availability varies. Generated images may change details and cannot predict fit. <a className="underline" href="https://huggingface.co/spaces/fashn-ai/fashn-vton-1.5" target="_blank" rel="noreferrer">FASHN VTON 1.5 demo</a></p>
      </section>
    </div>}
  </div>;
}
