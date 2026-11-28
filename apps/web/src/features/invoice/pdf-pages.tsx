"use client";

import { useEffect, useRef, useState } from "react";

import { Spinner } from "@/components/ui/spinner";

type State = "loading" | "ready" | "failed";

async function renderPages(url: string, title: string, container: HTMLElement, isCancelled: () => boolean) {
  const pdfjs = await import("pdfjs-dist");
  pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).toString();
  const loading = pdfjs.getDocument({ url });
  try {
    const pdf = await loading.promise;
    const pixelRatio = window.devicePixelRatio || 1;
    const canvases: HTMLCanvasElement[] = [];
    for (let number = 1; number <= pdf.numPages && !isCancelled(); number += 1) {
      const page = await pdf.getPage(number);
      const scale = (container.clientWidth / page.getViewport({ scale: 1 }).width) * pixelRatio;
      const viewport = page.getViewport({ scale });
      const canvas = document.createElement("canvas");
      canvas.width = Math.floor(viewport.width);
      canvas.height = Math.floor(viewport.height);
      canvas.className = "w-full border-b border-line last:border-b-0";
      canvas.setAttribute("role", "img");
      canvas.setAttribute("aria-label", `${title}, page ${number} of ${pdf.numPages}`);
      await page.render({ canvas, viewport }).promise;
      canvases.push(canvas);
    }
    if (!isCancelled()) {
      container.replaceChildren(...canvases);
    }
  } finally {
    await loading.destroy();
  }
}

export function PdfPages({ url, title }: { url: string; title: string }) {
  const container = useRef<HTMLDivElement>(null);
  const [state, setState] = useState<State>("loading");

  useEffect(() => {
    const element = container.current;
    if (!element) {
      return;
    }
    let cancelled = false;
    renderPages(url, title, element, () => cancelled).then(
      () => !cancelled && setState("ready"),
      () => !cancelled && setState("failed"),
    );
    return () => {
      cancelled = true;
    };
  }, [url, title]);

  return (
    <div className="relative min-h-[60vh]">
      <div ref={container} />
      {state === "loading" ? (
        <div className="absolute inset-0 grid place-items-center text-muted">
          <Spinner className="size-6" />
        </div>
      ) : null}
      {state === "failed" ? (
        <p className="absolute inset-0 grid place-items-center p-6 text-center text-sm text-muted">
          The preview could not be drawn. Use Open to see the original file.
        </p>
      ) : null}
    </div>
  );
}
