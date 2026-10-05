"use client";

import type { ReactNode } from "react";
import { OfficeGate } from "@/components/office/gate";

export default function OfficeLayout({ children }: { children: ReactNode }) {
  return <OfficeGate>{children}</OfficeGate>;
}
