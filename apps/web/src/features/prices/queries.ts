"use client";

import { useQuery } from "@tanstack/react-query";

import { api, unwrap } from "@/api/client";

export function usePriceChanges() {
  return useQuery({
    queryKey: ["prices", "changes"],
    queryFn: () => unwrap(api.GET("/prices/changes")),
  });
}
