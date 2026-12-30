// Direct browser-to-Space calls keep customer images out of store logs and traces.
const host = "https://fashn-ai-fashn-vton-1-5.hf.space";
const api = host + "/gradio_api";

async function jpeg(blob: Blob) {
  const image = await createImageBitmap(blob);
  try {
    const scale = Math.min(1, 1400 / Math.max(image.width, image.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(image.width * scale);
    canvas.height = Math.round(image.height * scale);
    canvas.getContext("2d")!.drawImage(image, 0, 0, canvas.width, canvas.height);
    return await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob(b => b ? resolve(b) : reject(new Error("Invalid image")), "image/jpeg", .94));
  } finally {
    image.close();
  }
}

export async function tryOn(file: File, garments: string[], status: (s: string) => void, signal: AbortSignal) {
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

  status("Preparing your photo…");
  let person = await upload(await jpeg(file));
  let result: Blob | undefined;
  for (let i = 0; i < garments.length; i++) {
    const url = garments[i];
    status(i ? "Trying on the top · 2 of 2" : "Trying on the jeans · 1 of 2");
    if (!/^\/products\/[\w-]+\.jpg$/.test(url)) throw new Error("Missing product image");
    const garment = await upload(await (await request(url)).blob());
    const data = [person, garment, i ? "tops" : "bottoms", "flat-lay", 50, 1.5, 42, true];
    const {event_id} = await (await request(api + "/call/try_on", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({data})
    })).json();
    const stream = await request(api + "/call/try_on/" + encodeURIComponent(event_id));
    const complete = (await stream.text()).match(/event: complete\r?\ndata: (.+)/);
    if (!complete) throw new Error("GPU queue unavailable");
    const [output] = JSON.parse(complete[1]);
    const remote = new URL(output.url, host);
    if (remote.origin !== host) throw new Error("Unexpected image host");
    result = await (await request(remote.href)).blob();
    if (!i) person = await upload(await jpeg(result));
  }
  return URL.createObjectURL(await jpeg(result!));
}
