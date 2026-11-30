"use client";

import { useMutation } from "@tanstack/react-query";

import { api, unwrap } from "@/api/client";
import type { ChatMessageIn } from "@/api/types";

export function useAsk() {
  return useMutation({
    mutationFn: (messages: ChatMessageIn[]) => unwrap(api.POST("/chat", { body: { messages } })),
  });
}
