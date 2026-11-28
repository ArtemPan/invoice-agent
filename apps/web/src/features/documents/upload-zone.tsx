"use client";

import { FileUp } from "lucide-react";
import { type ChangeEvent, type DragEvent, useId, useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/cn";

import { useUpload } from "./queries";

type Failure = { file: string; message: string };

export function UploadZone({ disabled = false }: { disabled?: boolean }) {
  const upload = useUpload();
  const inputId = useId();
  const [dragging, setDragging] = useState(false);
  const [failures, setFailures] = useState<Failure[]>([]);

  async function send(files: File[]) {
    const failed: Failure[] = [];
    for (const file of files) {
      try {
        await upload.mutateAsync(file);
      } catch (error) {
        failed.push({ file: file.name, message: (error as Error).message });
      }
    }
    setFailures(failed);
  }

  function pick(event: ChangeEvent<HTMLInputElement>) {
    void send(Array.from(event.target.files ?? []));
    event.target.value = "";
  }

  function drop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    if (!disabled) {
      void send(Array.from(event.dataTransfer.files));
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <label
        htmlFor={inputId}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
        className={cn(
          "flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed border-line bg-white px-6 py-8 text-center transition-colors",
          "hover:border-brand/50 has-focus-visible:border-brand",
          dragging && "border-brand bg-brand/5",
          disabled && "cursor-not-allowed opacity-60 hover:border-line",
        )}
      >
        {upload.isPending ? (
          <Spinner className="size-6 text-brand" />
        ) : (
          <FileUp aria-hidden className="size-6 text-brand" />
        )}
        <span className="font-medium">
          {upload.isPending ? "Uploading…" : "Drop invoice PDFs here or choose files"}
        </span>
        <span className="text-sm text-muted">
          PDF up to 4 MB. Please do not upload confidential documents: the demo uses the free Gemini tier.
        </span>
        <input
          id={inputId}
          type="file"
          accept="application/pdf"
          multiple
          disabled={disabled || upload.isPending}
          onChange={pick}
          className="sr-only"
        />
      </label>
      {failures.map((failure) => (
        <Alert key={failure.file} tone="error">
          <span className="font-medium">{failure.file}:</span> {failure.message}
        </Alert>
      ))}
    </div>
  );
}
