"use client";

import { CircleHelpIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Popover, PopoverContent, PopoverDescription, PopoverHeader, PopoverTitle, PopoverTrigger } from "@/components/ui/popover";
import type { HintTopic } from "@/lib/hints";
import { cn } from "@/lib/utils";

export type { HintTopic };


/**
 * A small (?) that opens a short explanation. A popover rather than a tooltip, so it works the
 * same with a mouse, a finger on a ward tablet, and the keyboard.
 */
export function Hint({ topic, className }: { topic: HintTopic; className?: string }) {
  const { t } = useTranslation();
  const title = t(`hints.${topic}.title`);
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          aria-label={t("hints.open", { topic: title })}
          className={cn(
            "inline-flex size-6 shrink-0 items-center justify-center rounded-full align-middle text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none",
            className,
          )}
        >
          <CircleHelpIcon className="size-4" />
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-80 max-w-[calc(100vw-2rem)]">
        <PopoverHeader>
          <PopoverTitle>{title}</PopoverTitle>
          <PopoverDescription className="leading-relaxed">{t(`hints.${topic}.body`)}</PopoverDescription>
        </PopoverHeader>
      </PopoverContent>
    </Popover>
  );
}
