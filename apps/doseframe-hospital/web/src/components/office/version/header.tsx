"use client";

import { EllipsisIcon, GitBranchIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Hint } from "@/components/hint";
import { LifecycleLine, StateBadge } from "@/components/office/state";
import type { Detail } from "@/components/office/version/types";
import { WithdrawDialog } from "@/components/office/version/withdraw-dialog";
import { useLocale } from "@/components/providers";
import { titleText } from "@/lib/protocol-title";
import { Badge } from "@/components/ui/badge";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { Act } from "@/hooks/use-action";
import { errorCode, post } from "@/lib/api";
import { formatDate } from "@/lib/dates";

/** Where the version sits, who is involved, its lifecycle, and the actions on the whole version. */
export function VersionHeader({ detail, act, onError }: { detail: Detail; act: Act; onError: (code: string) => void }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const router = useRouter();
  const [withdrawing, setWithdrawing] = useState(false);
  const derive = async () => {
    try {
      const draft = await post<Detail>(`/versions/${detail.id}/derive-draft`, {});
      router.push(`/office/versions/${draft.id}`);
    } catch (e) {
      onError(errorCode(e));
    }
  };
  return (
    <div className="flex flex-col gap-4">
      <Breadcrumb>
        <BreadcrumbList>
          <BreadcrumbItem>
            <BreadcrumbLink asChild>
              <Link href="/office">{t("office.protocols")}</Link>
            </BreadcrumbLink>
          </BreadcrumbItem>
          <BreadcrumbSeparator />
          <BreadcrumbItem className="max-w-40 truncate sm:max-w-none">{titleText(detail.title, detail.protocol.name, (k: string, p?: Record<string, string>) => t(k, p), locale)}</BreadcrumbItem>
          <BreadcrumbSeparator />
          <BreadcrumbItem>
            <BreadcrumbPage>{t("version_short", { number: detail.number })}</BreadcrumbPage>
          </BreadcrumbItem>
        </BreadcrumbList>
      </Breadcrumb>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-2">
          <h1 className="text-3xl font-semibold sm:text-4xl">
            {titleText(detail.title, detail.protocol.name, (k: string, p?: Record<string, string>) => t(k, p), locale)} · {t("version_short", { number: detail.number })}
          </h1>
          <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <StateBadge state={detail.state} />
            {detail.review_overdue && <Badge variant="warning">{t("review_overdue")}</Badge>}
            <span>{detail.medication.name}</span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {detail.may.derive && (
            <Button onClick={derive}>
              <GitBranchIcon />
              {t("office.derive")}
            </Button>
          )}
          {detail.may.withdraw && (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline" size="icon" aria-label={t("office.more_actions")}>
                  <EllipsisIcon />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuItem variant="destructive" onSelect={() => setWithdrawing(true)}>
                  {t("office.withdraw")}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
        </div>
      </div>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-3 rounded-xl border bg-card px-4 py-3 text-sm sm:flex sm:flex-wrap sm:gap-x-10">
        <Meta label={t("office.author")} value={detail.author} />
        <Meta label={t("office.reviewer")} value={detail.reviewer} />
        <Meta
          label={t("office.effective_from")}
          value={detail.effective_from && formatDate(detail.effective_from, locale)}
        />
        {detail.based_on && (
          <Meta
            label={t("office.based_on")}
            value={
              <Link className="text-primary underline-offset-4 hover:underline" href={`/office/versions/${detail.based_on}`}>
                {t("office.previous_version")}
              </Link>
            }
          />
        )}
      </dl>
      <LifecycleLine state={detail.state} />
      {detail.may.derive && (
        <p className="flex items-start gap-1 text-sm text-muted-foreground">
          <span>{t("office.derive_hint")}</span>
          <Hint topic="derive" className="-mt-0.5" />
        </p>
      )}
      <WithdrawDialog detail={detail} act={act} open={withdrawing} onOpenChange={setWithdrawing} />
    </div>
  );
}

function Meta({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="truncate font-medium">{value || <span className="text-muted-foreground">—</span>}</dd>
    </div>
  );
}
