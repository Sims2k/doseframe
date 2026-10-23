"use client";

import { ChevronDownIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";

export type UnitChoices = { default: string; usual: string[]; more: string[] };

/** The unit beside a field as a menu: the protocol unit and usual units first, the rest under "more". */
export function UnitSelect({
  unit,
  units,
  onUnit,
  className,
}: {
  unit: string;
  units: UnitChoices;
  onUnit: (unit: string) => void;
  className?: string;
}) {
  const { t } = useTranslation();
  const first = [units.default, ...units.usual.filter((u) => u !== units.default)];
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        type="button"
        aria-label={t("units.choose", { unit })}
        className={cn(
          "inline-flex items-center gap-1 rounded-md px-1.5 py-1 font-mono text-sm text-muted-foreground hover:bg-accent hover:text-accent-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none",
          className,
        )}
      >
        {unit}
        <ChevronDownIcon className="size-4" aria-hidden="true" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuRadioGroup value={unit} onValueChange={onUnit}>
          {first.map((u) => (
            <DropdownMenuRadioItem key={u} value={u} className="font-mono">
              {u}
            </DropdownMenuRadioItem>
          ))}
          {units.more.length > 0 ? (
            <DropdownMenuSub>
              <DropdownMenuSubTrigger>{t("units.more")}</DropdownMenuSubTrigger>
              <DropdownMenuSubContent>
                {units.more.map((u) => (
                  <DropdownMenuRadioItem key={u} value={u} className="font-mono">
                    {u}
                  </DropdownMenuRadioItem>
                ))}
              </DropdownMenuSubContent>
            </DropdownMenuSub>
          ) : null}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
