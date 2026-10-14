"use client";

import type { FormEvent, ReactNode } from "react";
import { useTranslation } from "react-i18next";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  Drawer,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
  DrawerTrigger,
} from "@/components/ui/drawer";
import { useMediaQuery } from "@/hooks/use-media-query";

/**
 * A dialog on wider screens and a bottom sheet on phones, where it sits within thumb reach and
 * leaves the page visible above (the shadcn/ui responsive dialog pattern).
 */
export function ResponsiveDialog({
  open,
  onOpenChange,
  trigger,
  title,
  description,
  onSubmit,
  footer,
  children,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  trigger?: ReactNode;
  title: string;
  description?: string;
  onSubmit?: (event: FormEvent) => void;
  footer: ReactNode;
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const desktop = useMediaQuery("(min-width: 640px)");
  const Body = onSubmit ? "form" : "div";

  if (desktop) {
    return (
      <Dialog open={open} onOpenChange={onOpenChange}>
        {trigger && <DialogTrigger asChild>{trigger}</DialogTrigger>}
        <DialogContent className="sm:max-w-lg" closeLabel={t("close")}>
          <Body className="flex flex-col gap-6" onSubmit={onSubmit}>
            <DialogHeader>
              <DialogTitle>{title}</DialogTitle>
              {description && <DialogDescription>{description}</DialogDescription>}
            </DialogHeader>
            {children}
            <DialogFooter>{footer}</DialogFooter>
          </Body>
        </DialogContent>
      </Dialog>
    );
  }
  return (
    <Drawer open={open} onOpenChange={onOpenChange} repositionInputs={false}>
      {trigger && <DrawerTrigger asChild>{trigger}</DrawerTrigger>}
      <DrawerContent className="max-h-[92svh]">
        <Body className="flex min-h-0 flex-col" onSubmit={onSubmit}>
          <DrawerHeader className="text-left">
            <DrawerTitle>{title}</DrawerTitle>
            {description && <DrawerDescription>{description}</DrawerDescription>}
          </DrawerHeader>
          <div className="min-h-0 overflow-y-auto px-4 pb-2">{children}</div>
          <DrawerFooter className="[&>button]:w-full">{footer}</DrawerFooter>
        </Body>
      </DrawerContent>
    </Drawer>
  );
}
