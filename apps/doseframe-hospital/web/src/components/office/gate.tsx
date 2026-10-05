"use client";

import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";
import { type Account, useSession } from "@/components/session";
import { Spinner } from "@/components/ui/spinner";

export type { Account };

/** The protocol office needs a personal login, because the four-eyes rule needs names. */
export function OfficeGate({ children }: { children: ReactNode }) {
  const { account } = useSession();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (account === null) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [account, pathname, router]);

  if (!account) {
    return (
      <div className="flex justify-center py-16">
        <Spinner />
      </div>
    );
  }
  return children;
}

export function useAccount(): { account: Account; logout: () => Promise<void> } {
  const { account, signOut } = useSession();
  if (!account) throw new Error("useAccount outside OfficeGate");
  return { account, logout: signOut };
}
