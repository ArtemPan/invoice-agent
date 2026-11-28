"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { api, unwrap } from "@/api/client";

export const meKey = ["me"] as const;

export type Credentials = { email: string; password: string };

export function useMe() {
  return useQuery({
    queryKey: meKey,
    queryFn: () => unwrap(api.GET("/auth/me")),
    retry: false,
    staleTime: 30_000,
  });
}

function useEnterApp() {
  const queryClient = useQueryClient();
  const router = useRouter();
  return async () => {
    queryClient.clear();
    router.push("/documents");
  };
}

export function useStartGuest() {
  const enter = useEnterApp();
  return useMutation({
    mutationFn: () => unwrap(api.POST("/auth/guest")),
    onSuccess: enter,
  });
}

export function useSignIn() {
  const enter = useEnterApp();
  return useMutation({
    mutationFn: (credentials: Credentials) => unwrap(api.POST("/auth/login", { body: credentials })),
    onSuccess: enter,
  });
}

export function useRegister() {
  const enter = useEnterApp();
  return useMutation({
    mutationFn: (credentials: Credentials) => unwrap(api.POST("/auth/register", { body: credentials })),
    onSuccess: enter,
  });
}

export function useSignOut() {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: () => unwrap(api.POST("/auth/logout")),
    onSuccess: () => {
      queryClient.clear();
      router.push("/");
    },
  });
}
