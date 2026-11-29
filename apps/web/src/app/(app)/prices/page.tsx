import type { Metadata } from "next";

import { PricesScreen } from "@/features/prices/prices-screen";

export const metadata: Metadata = { title: "Price changes" };

export default function PricesPage() {
  return <PricesScreen />;
}
