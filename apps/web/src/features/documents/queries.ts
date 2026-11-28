"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, toApiError, unwrap } from "@/api/client";
import { type DocumentDetail, type DocumentStatus, isPending } from "@/api/types";
import { meKey } from "@/features/auth/queries";

const POLL_INTERVAL = 2_000;

export const documentsKey = ["documents"] as const;

export function useDocuments(status: DocumentStatus | undefined) {
  return useQuery({
    queryKey: [...documentsKey, "list", status ?? "all"],
    queryFn: () => unwrap(api.GET("/documents", { params: { query: { status, limit: 100 } } })),
    refetchInterval: (query) =>
      query.state.data?.items.some((item) => isPending(item.status)) ? POLL_INTERVAL : false,
  });
}

export function useDocument(id: string) {
  return useQuery({
    queryKey: [...documentsKey, "detail", id],
    queryFn: () => unwrap(api.GET("/documents/{document_id}", { params: { path: { document_id: id } } })),
    refetchInterval: (query) => (query.state.data && isPending(query.state.data.status) ? POLL_INTERVAL : false),
  });
}

async function uploadPdf(file: File): Promise<DocumentDetail> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch("/api/documents", { method: "POST", body: form });
  const body: unknown = await response.json().catch(() => undefined);
  if (!response.ok) {
    throw toApiError(response.status, body);
  }
  return body as DocumentDetail;
}

export function useUpload() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: uploadPdf,
    onSettled: async () => {
      await queryClient.invalidateQueries({ queryKey: documentsKey });
      await queryClient.invalidateQueries({ queryKey: meKey });
    },
  });
}
