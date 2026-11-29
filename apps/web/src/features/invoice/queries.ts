"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { api, unwrap } from "@/api/client";
import type { DocumentDetail, InvoiceIn } from "@/api/types";
import { documentsKey } from "@/features/documents/queries";

function useStoreDocument(id: string) {
  const queryClient = useQueryClient();
  return async (document: DocumentDetail) => {
    queryClient.setQueryData([...documentsKey, "detail", id], document);
    await queryClient.invalidateQueries({ queryKey: [...documentsKey, "list"] });
  };
}

export function useCorrectInvoice(id: string) {
  const store = useStoreDocument(id);
  return useMutation({
    mutationFn: (invoice: InvoiceIn) =>
      unwrap(api.PUT("/documents/{document_id}/invoice", { params: { path: { document_id: id } }, body: invoice })),
    onSuccess: store,
  });
}

export function useApprove(id: string) {
  const store = useStoreDocument(id);
  return useMutation({
    mutationFn: () => unwrap(api.POST("/documents/{document_id}/approve", { params: { path: { document_id: id } } })),
    onSuccess: store,
  });
}

export function useDeleteDocument(id: string) {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: () => unwrap(api.DELETE("/documents/{document_id}", { params: { path: { document_id: id } } })),
    onSuccess: async () => {
      queryClient.removeQueries({ queryKey: [...documentsKey, "detail", id] });
      await queryClient.invalidateQueries({ queryKey: [...documentsKey, "list"] });
      router.push("/documents");
    },
  });
}
