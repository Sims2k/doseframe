"use client";

import { CheckCircle2Icon, CircleIcon, EllipsisIcon, GitBranchIcon, SaveIcon, SendIcon, XCircleIcon } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Hint } from "@/components/hint";
import { type DeviceProfile, type Evaluation, type Json, ProtocolForm } from "@/components/office/protocol-form";
import { LifecycleLine, StateBadge } from "@/components/office/state";
import { ResponsiveDialog } from "@/components/responsive-dialog";
import { Findings } from "@/components/results";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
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
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, api, type Finding, post, put } from "@/lib/api";
import { cn } from "@/lib/utils";

type Detail = {
  id: string;
  protocol: { id: string; name: string };
  medication: { id: string; name: string };
  number: number;
  state: string;
  author: string;
  reviewer: string | null;
  based_on: string | null;
  change_reason: string;
  effective_from: string | null;
  review_overdue: boolean;
  content: Json;
  events: { kind: string; at: string; actor: string | null; reason: string | null; fallback_note: string | null }[];
  evaluation: Evaluation;
  may: { edit: boolean; submit: boolean; review: boolean; withdraw: boolean; derive: boolean };
  approval_reasons: { not_author: boolean; approver_role: boolean; complete: boolean; cases_pass: boolean };
};
type Change = { path: string; before: string | null; after: string | null };
type Loaded = { detail: Detail; diff: Change[]; base: Detail | null };

async function fetchVersion(id: string): Promise<Loaded> {
  const detail = await api<Detail>(`/versions/${id}`);
  const diff = await api<Change[]>(`/versions/${id}/diff`);
  const base = detail.based_on ? await api<Detail>(`/versions/${detail.based_on}`) : null;
  return { detail, diff, base };
}

const errorText = (e: unknown, fallback: string) => (e instanceof ApiError && e.body ? e.body.error.message : fallback);

export default function VersionPage() {
  const { id } = useParams<{ id: string }>();
  const { t } = useTranslation();
  const [detail, setDetail] = useState<Detail | null>(null);
  const [base, setBase] = useState<Detail | null>(null);
  const [diff, setDiff] = useState<Change[]>([]);
  const [content, setContent] = useState<Json>(null);
  const [reason, setReason] = useState("");
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);
  const [devices, setDevices] = useState<DeviceProfile[]>([]);
  const [dirty, setDirty] = useState(false);
  const [message, setMessage] = useState<{ text: string; findings?: Finding[] } | null>(null);

  const apply = useCallback((loaded: Loaded) => {
    setDetail(loaded.detail);
    setContent(loaded.detail.content);
    setReason(loaded.detail.change_reason);
    setEvaluation(loaded.detail.evaluation);
    setDiff(loaded.diff);
    setBase(loaded.base);
    setDirty(false);
  }, []);
  const load = useCallback(() => fetchVersion(id).then(apply), [id, apply]);

  useEffect(() => {
    let active = true;
    fetchVersion(id)
      .then((loaded) => {
        if (active) apply(loaded);
      })
      .catch((e: unknown) => {
        if (active) setMessage({ text: t(`errors.${e instanceof ApiError ? e.code : "network"}`) });
      });
    api<DeviceProfile[]>("/device-profiles")
      .then((list) => {
        if (active) setDevices(list);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [id, apply, t]);

  // Live check while typing: reference cases and validation, nothing is saved.
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onEdit = (next: Json) => {
    setContent(next);
    setDirty(true);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      try {
        setEvaluation(await post<Evaluation>("/versions/evaluate", { content: next }));
      } catch (e) {
        if (e instanceof ApiError && e.body) {
          setEvaluation({
            submittable: false,
            cases: [],
            findings: [{ code: "invalid_content", severity: "block", message: e.body.error.message, params: {} }],
          });
        }
      }
    }, 400);
  };

  const act = async (action: () => Promise<unknown>, done: string) => {
    setMessage(null);
    try {
      await action();
      await load();
      toast.success(t(done));
      return true;
    } catch (e) {
      const body = e instanceof ApiError ? e.body : null;
      setMessage({ text: body?.error.message ?? t("errors.generic"), findings: body?.error.findings });
      return false;
    }
  };

  if (!detail) {
    if (message) return <Alert variant="destructive">{message.text}</Alert>;
    return <PageSkeleton />;
  }
  const editing = detail.may.edit;
  const changes = detail.based_on ? diff.length : 0;

  return (
    <div className={cn("flex flex-col gap-6", editing && "pb-28")}>
      <Header detail={detail} onError={(text) => setMessage({ text })} act={act} />

      {message && (
        <Alert variant="destructive">
          <AlertDescription>
            {message.text}
            {message.findings && <Findings findings={message.findings} />}
          </AlertDescription>
        </Alert>
      )}

      {detail.may.review && <ReviewPanel detail={detail} act={act} />}

      {editing && (
        <Card className="gap-3 border-primary/30 bg-accent/30">
          <CardHeader>
            <CardTitle className="text-base">{t("office.edit")}</CardTitle>
            <CardDescription>{t("office.edit_hint")}</CardDescription>
          </CardHeader>
          <CardContent>
            <Field>
              <FieldLabel htmlFor="reason">{t("office.reason")}</FieldLabel>
              <Textarea
                id="reason"
                className="bg-card"
                value={reason}
                onChange={(e) => {
                  setReason(e.target.value);
                  setDirty(true);
                }}
              />
            </Field>
          </CardContent>
        </Card>
      )}

      <Tabs defaultValue={detail.may.review && changes > 0 ? "changes" : "content"}>
        <TabsList className="w-full sm:w-fit">
          <TabsTrigger value="content">{t("office.content")}</TabsTrigger>
          {detail.based_on && (
            <TabsTrigger value="changes" className="gap-2">
              {t("office.changes")}
              {changes > 0 && (
                <Badge variant="warning" className="px-1.5">
                  {changes}
                </Badge>
              )}
            </TabsTrigger>
          )}
          <TabsTrigger value="history">{t("office.history")}</TabsTrigger>
        </TabsList>
        <TabsContent value="content" className="pt-2">
          <ProtocolForm
            value={content}
            base={base?.content ?? undefined}
            onChange={onEdit}
            readOnly={!editing}
            evaluation={evaluation}
            devices={devices}
          />
        </TabsContent>
        {detail.based_on && (
          <TabsContent value="changes" className="pt-2">
            <ChangesView detail={detail} diff={diff} />
          </TabsContent>
        )}
        <TabsContent value="history" className="pt-2">
          <History events={detail.events} />
        </TabsContent>
      </Tabs>

      {editing && (
        <EditBar
          dirty={dirty}
          evaluation={evaluation}
          onSave={() => act(() => put(`/versions/${detail.id}`, { content, change_reason: reason }), "office.saved")}
          onSubmit={() =>
            act(async () => {
              await put(`/versions/${detail.id}`, { content, change_reason: reason });
              await post(`/versions/${detail.id}/submit`, {});
            }, "office.submitted")
          }
        />
      )}
    </div>
  );
}

function PageSkeleton() {
  return (
    <div className="flex flex-col gap-6" aria-busy>
      <Skeleton className="h-4 w-48" />
      <Skeleton className="h-9 w-80 max-w-full" />
      <Skeleton className="h-16 w-full rounded-xl" />
      <Skeleton className="h-40 w-full rounded-xl" />
      <Skeleton className="h-64 w-full rounded-xl" />
    </div>
  );
}

type Act = (action: () => Promise<unknown>, done: string) => Promise<boolean>;

function Header({ detail, act, onError }: { detail: Detail; act: Act; onError: (text: string) => void }) {
  const { t } = useTranslation();
  const router = useRouter();
  const [withdrawing, setWithdrawing] = useState(false);
  const derive = async () => {
    try {
      const draft = await post<Detail>(`/versions/${detail.id}/derive-draft`, {});
      router.push(`/office/versions/${draft.id}`);
    } catch (e) {
      onError(errorText(e, t("errors.generic")));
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
          <BreadcrumbItem className="max-w-40 truncate sm:max-w-none">{detail.protocol.name}</BreadcrumbItem>
          <BreadcrumbSeparator />
          <BreadcrumbItem>
            <BreadcrumbPage>{t("version_short", { number: detail.number })}</BreadcrumbPage>
          </BreadcrumbItem>
        </BreadcrumbList>
      </Breadcrumb>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-2">
          <h1 className="text-3xl font-semibold sm:text-4xl">
            {detail.protocol.name} · {t("version_short", { number: detail.number })}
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
        <Meta label={t("office.effective_from")} value={detail.effective_from} />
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
      <dd className="truncate font-medium">{value ?? <span className="text-muted-foreground">—</span>}</dd>
    </div>
  );
}

/** Save and submit stay in reach while scrolling through a long protocol. */
function EditBar({
  dirty,
  evaluation,
  onSave,
  onSubmit,
}: {
  dirty: boolean;
  evaluation: Evaluation | null;
  onSave: () => void;
  onSubmit: () => void;
}) {
  const { t } = useTranslation();
  const ready = evaluation?.submittable ?? false;
  return (
    <div className="fixed inset-x-0 bottom-0 z-30 border-t bg-background/90 backdrop-blur-md print:hidden">
      <div className="mx-auto flex max-w-3xl flex-wrap items-center gap-3 px-4 py-3 sm:px-6">
        <div className="flex min-w-0 flex-1 items-center gap-2 text-sm">
          {ready ? (
            <CheckCircle2Icon className="size-4 shrink-0 text-success" />
          ) : (
            <XCircleIcon className="size-4 shrink-0 text-destructive" />
          )}
          <span className="truncate">{ready ? t("office.ready_to_submit") : t("office.not_ready")}</span>
          {dirty && <Badge variant="soft">{t("office.unsaved")}</Badge>}
        </div>
        <div className="flex w-full gap-2 sm:w-auto">
          <Button variant="outline" className="flex-1 sm:flex-none" onClick={onSave}>
            <SaveIcon />
            <span className="sm:hidden">{t("office.save_short")}</span>
            <span className="hidden sm:inline">{t("office.save")}</span>
          </Button>
          <Button className="flex-1 sm:flex-none" disabled={!ready} onClick={onSubmit}>
            <SendIcon />
            <span className="sm:hidden">{t("office.submit_short")}</span>
            <span className="hidden sm:inline">{t("office.submit")}</span>
          </Button>
        </div>
      </div>
    </div>
  );
}

function ReviewPanel({ detail, act }: { detail: Detail; act: Act }) {
  const { t } = useTranslation();
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [rejecting, setRejecting] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const reasons = detail.approval_reasons;
  const may = Object.values(reasons).every(Boolean);
  return (
    <Card className="border-primary/40">
      <CardHeader>
        <CardTitle className="flex items-center gap-1">
          {t("office.review")}
          <Hint topic="four_eyes" />
        </CardTitle>
        <CardDescription>{t("office.review_hint")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        <ul className="grid gap-2 sm:grid-cols-2">
          {(Object.keys(reasons) as (keyof typeof reasons)[]).map((key) => (
            <li
              key={key}
              className={cn(
                "flex items-start gap-2 rounded-lg border px-3 py-2 text-sm",
                reasons[key] ? "border-success/30 bg-success-soft/50" : "border-destructive/30 bg-destructive/5",
              )}
            >
              {reasons[key] ? (
                <CheckCircle2Icon className="mt-0.5 size-4 shrink-0 text-success" />
              ) : (
                <CircleIcon className="mt-0.5 size-4 shrink-0 text-destructive" />
              )}
              {t(`office.why.${key}`)}
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap items-end gap-3">
          {may && (
            <>
              <Field className="w-auto">
                <FieldLabel htmlFor="effective" className="flex items-center gap-1">
                  {t("office.effective_from")}
                  <Hint topic="effective_from" className="-my-1" />
                </FieldLabel>
                <Input id="effective" type="date" className="w-44" value={date} onChange={(e) => setDate(e.target.value)} />
              </Field>
              <Button onClick={() => act(() => post(`/versions/${detail.id}/approve`, { effective_from: date }), "office.approved")}>
                {t("office.approve")}
              </Button>
            </>
          )}
          <Button variant="outline" onClick={() => setRejecting(true)}>
            {t("office.reject")}
          </Button>
        </div>
      </CardContent>
      <ResponsiveDialog
        open={rejecting}
        onOpenChange={setRejecting}
        title={t("office.reject")}
        description={t("office.reject_text")}
        onSubmit={async (event) => {
          event.preventDefault();
          const ok = await act(() => post(`/versions/${detail.id}/reject`, { reason: rejectReason }), "office.rejected");
          if (ok) setRejecting(false);
        }}
        footer={
          <Button type="submit" disabled={!rejectReason.trim()}>
            {t("office.reject")}
          </Button>
        }
      >
        <Field>
          <FieldLabel htmlFor="reject">{t("office.reject_reason")}</FieldLabel>
          <Textarea id="reject" value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} />
        </Field>
      </ResponsiveDialog>
    </Card>
  );
}

/** Withdrawing stops the version on the ward at once, so it asks for confirmation first. */
function WithdrawDialog({
  detail,
  act,
  open,
  onOpenChange,
}: {
  detail: Detail;
  act: Act;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { t } = useTranslation();
  const [reason, setReason] = useState("");
  const [fallback, setFallback] = useState("");
  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="flex items-center gap-1">
            {t("office.withdraw")}
            <Hint topic="withdraw" />
          </AlertDialogTitle>
          <AlertDialogDescription>{t("office.withdraw_hint")}</AlertDialogDescription>
        </AlertDialogHeader>
        <FieldGroup>
          <Field>
            <FieldLabel htmlFor="withdraw-reason">{t("office.reason")}</FieldLabel>
            <Textarea id="withdraw-reason" value={reason} onChange={(e) => setReason(e.target.value)} />
          </Field>
          <Field>
            <FieldLabel htmlFor="fallback">{t("office.fallback")}</FieldLabel>
            <Input id="fallback" value={fallback} onChange={(e) => setFallback(e.target.value)} />
            <FieldDescription>{t("office.fallback_text")}</FieldDescription>
          </Field>
        </FieldGroup>
        <AlertDialogFooter>
          <AlertDialogCancel>{t("office.cancel")}</AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            disabled={!reason.trim()}
            onClick={() =>
              act(() => post(`/versions/${detail.id}/withdraw`, { reason, fallback_note: fallback }), "office.withdrawn")
            }
          >
            {t("office.withdraw")}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

function ChangesView({ detail, diff }: { detail: Detail; diff: Change[] }) {
  const { t } = useTranslation();
  if (diff.length === 0) {
    return (
      <Empty className="border">
        <EmptyHeader>
          <EmptyTitle>{t("office.no_changes")}</EmptyTitle>
          <EmptyDescription>{t("office.no_changes_text")}</EmptyDescription>
        </EmptyHeader>
      </Empty>
    );
  }
  return (
    <Card className="gap-4">
      {detail.change_reason && (
        <CardHeader>
          <CardDescription>
            {t("office.reason")}: <span className="text-foreground">{detail.change_reason}</span>
          </CardDescription>
        </CardHeader>
      )}
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("office.field")}</TableHead>
              <TableHead>{t("office.before")}</TableHead>
              <TableHead>{t("office.after")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {diff.map((c) => (
              <TableRow key={c.path}>
                <TableCell className="font-mono text-xs text-muted-foreground">{c.path}</TableCell>
                <TableCell className="text-muted-foreground line-through decoration-destructive/50">{c.before ?? "—"}</TableCell>
                <TableCell className="font-medium">{c.after ?? "—"}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function History({ events }: { events: Detail["events"] }) {
  const { t, i18n } = useTranslation();
  return (
    <ol className="relative ml-1 flex flex-col gap-5 border-l pl-6">
      {[...events].reverse().map((e, index) => (
        <li key={`${e.kind}-${e.at}-${index}`} className="relative">
          <span
            aria-hidden
            className={cn(
              "absolute top-1.5 -left-[29px] size-2.5 rounded-full ring-4 ring-background",
              index === 0 ? "bg-primary" : "bg-muted-foreground/40",
            )}
          />
          <div className="flex flex-wrap items-baseline gap-x-2">
            <span className="font-medium">{t(`events.${e.kind}`)}</span>
            {e.actor && <span className="text-sm text-muted-foreground">{e.actor}</span>}
          </div>
          <time className="text-xs text-muted-foreground" dateTime={e.at}>
            {new Date(e.at).toLocaleString(i18n.language, { dateStyle: "medium", timeStyle: "short" })}
          </time>
          {e.reason && <p className="mt-1 text-sm">{e.reason}</p>}
          {e.fallback_note && (
            <p className="mt-1 text-sm text-muted-foreground">
              {t("office.fallback")}: {e.fallback_note}
            </p>
          )}
        </li>
      ))}
    </ol>
  );
}
