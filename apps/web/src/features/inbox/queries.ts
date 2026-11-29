"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { api, unwrap } from "@/api/client";
import { meKey } from "@/features/auth/queries";
import { documentsKey } from "@/features/documents/queries";

const inboxKey = ["inbox"] as const;
const REFRESH_EVERY = 20_000;

export function useInbox() {
  const queryClient = useQueryClient();
  const inbox = useQuery({
    queryKey: inboxKey,
    queryFn: () => unwrap(api.GET("/inbox")),
    refetchInterval: (query) => (query.state.data?.enabled ? REFRESH_EVERY : false),
  });
  const latest = inbox.data?.messages[0]?.id;

  useEffect(() => {
    if (latest) {
      void queryClient.invalidateQueries({ queryKey: documentsKey });
      void queryClient.invalidateQueries({ queryKey: meKey });
    }
  }, [latest, queryClient]);

  return inbox;
}

export function useCheckInbox() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.POST("/inbox/check")),
    onSuccess: (inbox) => queryClient.setQueryData(inboxKey, inbox),
  });
}
