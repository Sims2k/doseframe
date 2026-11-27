"use client";

import { ChevronRightIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ErrorAlert } from "@/components/error-alert";
import { Hint } from "@/components/hint";
import { useAccount } from "@/components/office/gate";
import { NewProtocolDialog, type Template } from "@/components/office/new-protocol";
import { StateBadge } from "@/components/office/state";
import { useLocale } from "@/components/providers";
import { titleText } from "@/lib/protocol-title";
import type { ProtocolTitle } from "@/lib/api";
import { canWorkOnProtocols, isAdmin } from "@/components/session";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemTitle } from "@/components/ui/item";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, errorCode } from "@/lib/api";
import { formatDate } from "@/lib/dates";

type Version = {
  version_id: string;
  number: number;
  state: string;
  author: string;
  effective_from: string | null;
  review_due: string | null;
  review_overdue: boolean;
  fictitious: boolean;
};

type Overview = {
  protocol: { id: string; name: string };
  title: ProtocolTitle;
  medication: { id: string; name: string };
  versions: Version[];
};

type Row = { protocol: Overview["protocol"]; title: ProtocolTitle; medication: Overview["medication"]; version: Version };

/** Each tab answers one question: what is in use, what waits for me, what is being written. */
const TABS = {
  review: ["in_review"],
  drafts: ["draft"],
  active: ["published", "approved"],
  all: ["draft", "in_review", "approved", "published", "superseded", "withdrawn"],
} as const;
type Tab = keyof typeof TABS;

export default function OfficePage() {
  const { t } = useTranslation();
  const locale = useLocale();
  const { account } = useAccount();
  const [overview, setOverview] = useState<Overview[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab | null>(null);

  const mayWork = canWorkOnProtocols(account);

  useEffect(() => {
    if (!mayWork) return;
    api<Overview[]>("/protocols")
      .then(setOverview)
      .catch((e: unknown) => setError(errorCode(e)));
  }, [mayWork]);

  if (!mayWork) {
    return (
      <Empty className="border">
        <EmptyHeader>
          <EmptyTitle>{t("office.no_protocol_role_title")}</EmptyTitle>
          <EmptyDescription>{t("office.no_protocol_role")}</EmptyDescription>
        </EmptyHeader>
        {isAdmin(account) && (
          <EmptyContent>
            <Button asChild>
              <Link href="/office/users">{t("office.users")}</Link>
            </Button>
          </EmptyContent>
        )}
      </Empty>
    );
  }
  if (error) return <ErrorAlert code={error} />;
  if (!overview) {
    return (
      <div className="flex flex-col gap-6" aria-busy>
        <Skeleton className="h-9 w-48" />
        <Skeleton className="h-9 w-80 max-w-full" />
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="h-20 w-full rounded-xl" />
        ))}
      </div>
    );
  }

  const rows: Row[] = overview.flatMap((o) =>
    o.versions.map((version) => ({ protocol: o.protocol, title: o.title, medication: o.medication, version })),
  );
  const inTab = (name: Tab) => rows.filter((r) => (TABS[name] as readonly string[]).includes(r.version.state));
  const overdue = rows.filter((r) => r.version.review_overdue);
  // Each protocol's newest version can serve as the starting point for a new protocol.
  const templates: Template[] = overview.flatMap((o) => {
    const newest = [...o.versions].sort((a, b) => b.number - a.number)[0];
    return newest
      ? [{ versionId: newest.version_id, label: `${titleText(o.title, o.protocol.name, (k, p) => t(k, p), locale)} · ${t("version_short", { number: newest.number })}`, medicationId: o.medication.id }]
      : [];
  });
  const fallback: Tab =
    account.roles.includes("approver") && inTab("review").length > 0
      ? "review"
      : account.roles.includes("editor") && inTab("drafts").length > 0
        ? "drafts"
        : "active";
  const current = tab ?? fallback;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-semibold">{t("office.protocols")}</h1>
        {account.roles.includes("editor") && <NewProtocolDialog templates={templates} />}
      </div>
      {account.roles.includes("approver") && overdue.length > 0 && (
        <Alert variant="warning">
          <AlertDescription>
            <strong className="flex items-center gap-1">
              {t("office.overdue_title")}
              <Hint topic="review_due" className="-my-1" />
            </strong>
            <ul className="list-disc pl-5">
              {overdue.map(({ protocol, title, version }) => (
                <li key={version.version_id}>
                  <Link className="underline" href={`/office/versions/${version.version_id}`}>
                    {titleText(title, protocol.name, (k: string, p?: Record<string, string>) => t(k, p), locale)} · {t("version_short", { number: version.number })}
                  </Link>
                  {version.review_due && ` (${t("office.review_due")}: ${formatDate(version.review_due, locale)})`}
                </li>
              ))}
            </ul>
          </AlertDescription>
        </Alert>
      )}
      <Tabs value={current} onValueChange={(v) => setTab(v as Tab)}>
        <TabsList className="grid w-full grid-cols-2 group-data-[orientation=horizontal]/tabs:h-auto sm:flex sm:w-fit">
          {(Object.keys(TABS) as Tab[]).map((name) => (
            <TabsTrigger key={name} value={name} className="h-8 gap-2 px-3">
              {t(`office.tab.${name}`)}
              <span className="rounded-full bg-background/70 px-1.5 text-xs tabular-nums text-muted-foreground">
                {inTab(name).length}
              </span>
            </TabsTrigger>
          ))}
        </TabsList>
        {(Object.keys(TABS) as Tab[]).map((name) => (
          <TabsContent key={name} value={name} className="pt-2">
            <VersionList rows={inTab(name)} empty={t(`office.tab_empty.${name}`)} />
          </TabsContent>
        ))}
      </Tabs>
    </div>
  );
}

function VersionList({ rows, empty }: { rows: Row[]; empty: string }) {
  const { t } = useTranslation();
  const locale = useLocale();
  if (rows.length === 0) {
    return (
      <Empty className="border">
        <EmptyHeader>
          <EmptyTitle>{t("office.nothing_here")}</EmptyTitle>
          <EmptyDescription>{empty}</EmptyDescription>
        </EmptyHeader>
      </Empty>
    );
  }
  return (
    <ItemGroup className="gap-2">
      {rows.map(({ protocol, title, medication, version }) => (
        <Item key={version.version_id} variant="outline" asChild className="bg-card">
          <Link href={`/office/versions/${version.version_id}`}>
            <ItemContent>
              <ItemTitle className="flex-wrap">
                {titleText(title, protocol.name, (k: string, p?: Record<string, string>) => t(k, p), locale)}
                <span className="font-mono text-muted-foreground">{t("version_short", { number: version.number })}</span>
                <StateBadge state={version.state} />
                {version.review_overdue && <Badge variant="warning">{t("review_overdue")}</Badge>}
              </ItemTitle>
              <ItemDescription>
                {medication.name} · {t("office.author")}: {version.author}
                {version.effective_from && ` · ${t("office.effective_from")}: ${formatDate(version.effective_from, locale)}`}
              </ItemDescription>
            </ItemContent>
            <ItemActions>
              <ChevronRightIcon className="size-4 text-muted-foreground" />
            </ItemActions>
          </Link>
        </Item>
      ))}
    </ItemGroup>
  );
}
