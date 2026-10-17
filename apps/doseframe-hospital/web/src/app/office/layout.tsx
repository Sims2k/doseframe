"use client";

import type { ReactNode } from "react";
import { OfficeGate } from "@/components/office/gate";
import { TestServerBanner } from "@/components/office/test-server-banner";

export default function OfficeLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex flex-col gap-6">
      <TestServerBanner />
      <OfficeGate>{children}</OfficeGate>
    </div>
  );
}
