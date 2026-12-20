"use client";

import { FormEvent, useState } from "react";
import { fetchJson } from "@/lib/api";

export default function Account() {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setBusy(true);
    try {
      const result = await fetchJson<{access_token: string}>("/auth/login", {
        method: "POST", body: JSON.stringify(Object.fromEntries(fields)),
      });
      localStorage.setItem("token", result.access_token);
      window.location.assign("/");
    } catch {
      setError("Sign-in failed. Check your email and password or contact your administrator.");
      setBusy(false);
    }
  }

  return <form onSubmit={signIn} className="mx-auto my-16 max-w-sm space-y-5 rounded-xl bg-white p-8 shadow">
    <h1 className="text-2xl font-bold">Sign in to ShopSphere</h1>
    <label className="block">Email<input className="mt-1 w-full rounded border p-2" type="email" name="email" autoComplete="username" required /></label>
    <label className="block">Password<input className="mt-1 w-full rounded border p-2" type="password" name="password" autoComplete="current-password" required /></label>
    {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    <button disabled={busy} className="w-full rounded bg-amber-400 p-3 font-bold">Sign in</button>
    <button type="button" className="text-sm underline" onClick={() => {
      localStorage.removeItem("token");
      window.location.assign("/");
    }}>Sign out on this device</button>
  </form>;
}
