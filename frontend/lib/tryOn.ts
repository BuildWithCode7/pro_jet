// Local mode never falls back to a public service.
const host = "https://fashn-ai-fashn-vton-1-5.hf.space";
const api = host + "/gradio_api";

async function jpeg(blob: Blob, fast: boolean) {
  const image = await createImageBitmap(blob);
  try {
    const scale = Math.min(1, (fast ? 1024 : 1400) / Math.max(image.width, image.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(image.width * scale);
    canvas.height = Math.round(image.height * scale);
    canvas.getContext("2d")!.drawImage(image, 0, 0, canvas.width, canvas.height);
    return await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob(b => b ? resolve(b) : reject(new Error("Invalid image")), "image/jpeg", fast ? .9 : .94));
  } finally {
    image.close();
  }
}

export type PreviewMode = "outfit" | "tops" | "bottoms";

// Each mounted studio owns its cache. No photos are written to browser storage.
export class PreviewCache {
  private entries = new WeakMap<File, Map<string, Blob>>();

  forPhoto(file: File) {
    const results = this.entries.get(file) ?? new Map<string, Blob>();
    this.entries.set(file, results);
    return results;
  }

  clear() {
    this.entries = new WeakMap();
  }
}

async function localRender(photo: Blob, garment: string, fast: boolean, signal: AbortSignal) {
  if (!["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname))
    throw new Error("Open ShopSphere on localhost to use this computer’s Intel GPU.");
  const slug = /^\/products\/([\w-]+)\.jpg$/.exec(garment)?.[1];
  if (!slug) throw new Error("Unsupported garment.");
  const token = localStorage.getItem("token");
  const headers = new Headers({"Content-Type": "image/jpeg"});
  if (token) headers.set("Authorization", "Bearer " + token);
  const query = new URLSearchParams({slug, quality: fast ? "fast" : "detail"});
  const res = await fetch("/api/v1/store/try-on/local?" + query, {
    method: "POST", headers, body: photo, signal, redirect: "error", cache: "no-store",
  });
  const payload = await res.json();
  if (!res.ok || !payload.image)
    throw new Error(payload.detail || "Intel GPU preview failed. Check the backend terminal.");
  return new Blob([Uint8Array.from(atob(payload.image), c => c.charCodeAt(0))], {type: "image/jpeg"});
}

export async function tryOn(
  file: File, garments: string[], status: (s: string) => void, signal: AbortSignal,
  cache = new PreviewCache(), mode: PreviewMode = "outfit", fast = true, local = true,
) {
  async function request(url: string, init?: RequestInit) {
    const response = await fetch(url, { ...init, signal, credentials: "omit", referrerPolicy: "no-referrer" });
    if (!response.ok) throw new Error("Preview service unavailable");
    return response;
  }

  async function upload(image: Blob) {
    const body = new FormData();
    body.append("files", image, "image.jpg");
    const [path] = await (await request(api + "/upload", {method: "POST", body})).json();
    return {path, meta: {_type: "gradio.FileData"}};
  }

  const steps = local ? (fast ? "local10" : "local20") : (fast ? 20 : 50);
  const results = cache.forPhoto(file);
  const [bottom, top] = garments;
  const jeansKey = JSON.stringify([steps, bottom]);
  const key = mode === "bottoms" ? jeansKey : JSON.stringify([steps, mode, top, mode === "outfit" ? bottom : null]);
  signal.throwIfAborted();
  const cached = results.get(key);
  if (cached) return URL.createObjectURL(cached);

  async function garment(url: string) {
    if (!/^\/products\/[\w-]+\.jpg$/.test(url)) throw new Error("Missing product image");
    return upload(await (await request(url)).blob());
  }

  async function render(person: Awaited<ReturnType<typeof upload>>, clothing: Awaited<ReturnType<typeof upload>>,
                        category: "bottoms" | "tops") {
    const data = [person, clothing, category, "flat-lay", steps, 1.5, 42, true];
    const {event_id} = await (await request(api + "/call/try_on", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({data})
    })).json();
    const stream = await request(api + "/call/try_on/" + encodeURIComponent(event_id));
    const complete = (await stream.text()).match(/event: complete\r?\ndata: (.+)/);
    if (!complete) throw new Error("GPU queue unavailable");
    const [output] = JSON.parse(complete[1]);
    const remote = new URL(output.url, host);
    if (remote.origin !== host) throw new Error("Unexpected image host");
    return jpeg(await (await request(remote.href)).blob(), fast);
  }

  status("Preparing photos…");
  const jeans = mode === "outfit" ? results.get(jeansKey) : undefined;
  const needsBottom = mode !== "tops" && !jeans;
  if (local) {
    let photo = jeans ?? await jpeg(file, fast);
    if (needsBottom) {
      status("Intel GPU · Trying on jeans…");
      photo = await localRender(photo, bottom, fast, signal);
      signal.throwIfAborted();
      results.set(jeansKey, photo);
    }
    if (mode !== "bottoms") {
      status("Intel GPU · Trying on top…");
      photo = await localRender(photo, top, fast, signal);
      signal.throwIfAborted();
      results.set(key, photo);
    }
    return URL.createObjectURL(photo);
  }
  const [photo, pants, shirt] = await Promise.all([
    jeans ? upload(jeans) : jpeg(file, fast).then(upload),
    needsBottom ? garment(bottom) : undefined,
    mode !== "bottoms" ? garment(top) : undefined,
  ]);

  let person = photo;
  if (pants) {
    status(shirt ? "Trying on jeans · 1 of 2" : "Trying on jeans…");
    const result = await render(photo, pants, "bottoms");
    signal.throwIfAborted();
    results.set(jeansKey, result);
    if (!shirt) return URL.createObjectURL(result);
    person = await upload(result);
  }
  if (!shirt) throw new Error("Missing top");
  status(jeans ? "Reusing jeans · Trying on top…" : pants ? "Trying on top · 2 of 2" : "Trying on top…");
  const result = await render(person, shirt, "tops");
  signal.throwIfAborted();
  results.set(key, result);
  return URL.createObjectURL(result);
}
