import type { Light, Rating } from "./types";

export const scoreColor = (s: number) => (s >= 80 ? "#1f9d55" : s >= 60 ? "#7cb342" : s >= 40 ? "#f2a516" : s >= 20 ? "#ef7d2d" : "#e5483b");

export const ratingStyle: Record<Rating, { label: string; cls: string; dot: string }> = {
  good: { label: "Good", cls: "bg-basil-50 text-basil-700 dark:bg-basil-900/40 dark:text-basil-200", dot: "bg-basil-500" },
  neutral: { label: "Neutral", cls: "bg-soft text-muted", dot: "bg-gray-400" },
  caution: { label: "Limit", cls: "bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300", dot: "bg-saffron" },
  avoid: { label: "Avoid", cls: "bg-red-50 text-red-700 dark:bg-red-900/30 dark:text-red-300", dot: "bg-tomato" },
};

export const lightStyle: Record<Light, string> = {
  green: "bg-basil-500 text-white",
  amber: "bg-saffron text-white",
  red: "bg-tomato text-white",
};

export const NOVA: Record<number, { label: string; desc: string }> = {
  1: { label: "Unprocessed", desc: "Whole or minimally processed foods" },
  2: { label: "Culinary ingredient", desc: "Oils, butter, sugar, salt" },
  3: { label: "Processed", desc: "Whole foods with added salt, sugar or oil" },
  4: { label: "Ultra-processed", desc: "Industrial formulations with additives" },
};

export function shortDate(iso: string) {
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export function titleCase(s: string) {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Downscale a photo in the browser before upload: faster on mobile data, same accuracy. */
export async function compressImage(file: File, maxSide = 2000, quality = 0.9): Promise<Blob> {
  if (!file.type.startsWith("image/")) throw new Error("Please choose an image file");
  const bitmap = await createImageBitmap(file).catch(() => null);
  if (!bitmap) return file; // e.g. HEIC on some browsers: let the server handle it
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d")!.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve) => canvas.toBlob((b) => resolve(b ?? file), "image/jpeg", quality));
}
