import { useEffect, useState } from "react";
import { loadIndex, type IndexItem } from "./api";

export type Loaded<T> = { state: "loading" } | { state: "error"; message: string } | { state: "ready"; value: T };

/** Run an async loader when its key changes; ignore answers that arrive after the key has moved on. */
export function useLoaded<T>(key: string, load: (signal: AbortSignal) => Promise<T>): Loaded<T> {
  const [result, setResult] = useState<{ key: string; loaded: Loaded<T> }>({ key, loaded: { state: "loading" } });
  useEffect(() => {
    const controller = new AbortController();
    setResult({ key, loaded: { state: "loading" } });
    load(controller.signal).then(
      (value) => !controller.signal.aborted && setResult({ key, loaded: { state: "ready", value } }),
      (e: unknown) =>
        !controller.signal.aborted &&
        setResult({ key, loaded: { state: "error", message: e instanceof Error ? e.message : String(e) } }),
    );
    return () => controller.abort();
    // The loader is keyed by `key`; callers pass a fresh closure on every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return result.key === key ? result.loaded : { state: "loading" };
}

export function useIndex(): Loaded<IndexItem[]> {
  return useLoaded("index", () => loadIndex());
}

export function useTitle(title: string | undefined): void {
  useEffect(() => {
    document.title = title ? `${title} · wsburroughs.link` : "The William S. Burroughs Collection of Bradley P. Allen";
  }, [title]);
}
