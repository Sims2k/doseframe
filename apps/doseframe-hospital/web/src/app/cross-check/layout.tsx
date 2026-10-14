import type { ReactNode } from "react";
import { WardGate } from "@/components/ward-gate";

/** A bedside page: behind the ward access code when the server has one. */
export default function BedsideLayout({ children }: { children: ReactNode }) {
  return <WardGate>{children}</WardGate>;
}
