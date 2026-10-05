import { cva, type VariantProps } from "class-variance-authority";
import type * as React from "react";
import { cn } from "@/lib/utils";

const alertVariants = cva("relative w-full rounded-xl border px-4 py-3 text-sm [&_strong]:font-semibold", {
  variants: {
    variant: {
      info: "border-border bg-muted/50",
      warn: "border-warn/50 bg-warn/10 text-warn-foreground",
      block: "border-destructive/60 bg-destructive/10 text-destructive",
      ok: "border-ok/50 bg-ok/10 text-ok-foreground",
    },
  },
  defaultVariants: { variant: "info" },
});

export function Alert({
  className,
  variant,
  ...props
}: React.ComponentProps<"div"> & VariantProps<typeof alertVariants>) {
  return <div role="alert" className={cn(alertVariants({ variant }), className)} {...props} />;
}
