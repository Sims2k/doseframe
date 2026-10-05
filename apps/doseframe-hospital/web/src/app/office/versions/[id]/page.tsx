"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { ContentEditor } from "@/components/office/content-editor";
import { Hint } from "@/components/hint";
import { LifecycleLine, StateBadge } from "@/components/office/state";
import { Q } from "@/components/quantity";
import { Findings } from "@/components/results";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, api, type Finding, post, put, type Quantity } from "@/lib/api";

type CaseRow = {
  direction: string;
  weight: Quantity;
  input: Quantity;
  expected: Quantity;
  computed: Quantity | null;
  passed: boolean;
  error: string | null;
};
type Evaluation = { submittable: boolean; findings: Finding[]; cases: CaseRow[] };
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
  content: Record<string, never>;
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

export default function VersionPage() {
  const { id } = useParams<{ id: string }>();
  const { t, i18n } = useTranslation();
  const router = useRouter();
  const [detail, setDetail] = useState<Detail | null>(null);
  const [base, setBase] = useState<Detail | null>(null);
  const [diff, setDiff] = useState<Change[]>([]);
  const [content, setContent] = useState<unknown>(null);
  const [reason, setReason] = useState("");
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);
  const [message, setMessage] = useState<{ variant: "ok" | "block"; text: string; findings?: Finding[] } | null>(null);

  const apply = useCallback((loaded: Loaded) => {
    setDetail(loaded.detail);
    setContent(loaded.detail.content);
    setReason(loaded.detail.change_reason);
    setEvaluation(loaded.detail.evaluation);
    setDiff(loaded.diff);
    setBase(loaded.base);
  }, []);
  const load = useCallback(() => fetchVersion(id).then(apply), [id, apply]);

  useEffect(() => {
    let active = true;
    fetchVersion(id)
      .then((loaded) => {
        if (active) apply(loaded);
      })
      .catch((e: unknown) => {
        if (active) setMessage({ variant: "block", text: t(`errors.${e instanceof ApiError ? e.code : "network"}`) });
      });
    return () => {
      active = false;
    };
  }, [id, apply, t]);

  // Live check while typing: reference cases and validation, nothing is saved.
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onEdit = (next: unknown) => {
    setContent(next);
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
    } catch (e) {
      const body = e instanceof ApiError ? e.body : null;
      setMessage({
        variant: "block",
        text: body?.error.message ?? t("errors.generic"),
        findings: body?.error.findings,
      });
    }
  };

  if (!detail) return message ? <Alert variant={message.variant === "ok" ? "success" : "destructive"}>{message.text}</Alert> : null;
  const editing = detail.may.edit;

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-2">
        <Link href="/office" className="text-sm text-primary">
          ← {t("office.protocols")}
        </Link>
        <h1 className="flex flex-wrap items-center gap-3 text-3xl font-semibold">
          {detail.protocol.name} · {t("version_short", { number: detail.number })}
          <StateBadge state={detail.state} />
          {detail.review_overdue && <Badge variant="warning">{t("review_overdue")}</Badge>}
        </h1>
        <p className="text-sm text-muted-foreground">
          {detail.medication.name} · {t("office.author")}: {detail.author}
          {detail.reviewer && ` · ${t("office.reviewer")}: ${detail.reviewer}`}
          {detail.effective_from && ` · ${t("office.effective_from")}: ${detail.effective_from}`}
          {detail.based_on && (
            <>
              {" · "}
              <Link className="text-primary underline" href={`/office/versions/${detail.based_on}`}>
                {t("office.based_on")}
              </Link>
            </>
          )}
        </p>
        <LifecycleLine state={detail.state} />
      </div>

      {message && (
        <Alert variant={message.variant === "ok" ? "success" : "destructive"}>
          {message.text}
          {message.findings && <div className="mt-2"><Findings findings={message.findings} /></div>}
        </Alert>
      )}

      {detail.may.derive && (
        <div>
          <Button
            onClick={async () => {
              try {
                const draft = await post<Detail>(`/versions/${detail.id}/derive-draft`, {});
                router.push(`/office/versions/${draft.id}`);
              } catch (e) {
                setMessage({ variant: "block", text: e instanceof ApiError && e.body ? e.body.error.message : t("errors.generic") });
              }
            }}
          >
            {t("office.derive")}
          </Button>
          <p className="mt-1 flex items-start gap-1 text-sm text-muted-foreground">
            <span>{t("office.derive_hint")}</span>
            <Hint topic="derive" className="-mt-0.5" />
          </p>
        </div>
      )}

      {diff.length > 0 && detail.based_on && (
        <Card>
          <CardHeader>
            <CardTitle>{t("office.changes")}</CardTitle>
            {detail.change_reason && <CardDescription>{t("office.reason")}: {detail.change_reason}</CardDescription>}
          </CardHeader>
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
                  <TableRow key={c.path} className="bg-warn/10">
                    <TableCell className="font-mono text-xs">{c.path}</TableCell>
                    <TableCell>{c.before ?? "—"}</TableCell>
                    <TableCell className="font-semibold">{c.after ?? "—"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {evaluation && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-1">
            {t("office.reference_cases")}
            <Hint topic="reference_cases" />
          </CardTitle>
            <CardDescription>{t("office.reference_cases_text")}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("weight")}</TableHead>
                  <TableHead>{t("office.case_input")}</TableHead>
                  <TableHead>{t("office.expected")}</TableHead>
                  <TableHead>{t("office.computed")}</TableHead>
                  <TableHead>{t("office.result")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {evaluation.cases.map((c, index) => (
                  <TableRow key={index}>
                    <TableCell><Q q={c.weight} /></TableCell>
                    <TableCell><Q q={c.input} /></TableCell>
                    <TableCell><Q q={c.expected} digits={8} /></TableCell>
                    <TableCell><Q q={c.computed} digits={8} /></TableCell>
                    <TableCell>
                      <Badge variant={c.passed ? "success" : "destructive"}>{c.passed ? t("office.passed") : t("office.failed")}</Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <Findings findings={evaluation.findings} />
          </CardContent>
        </Card>
      )}

      {detail.may.review && (
        <ReviewPanel detail={detail} act={act} />
      )}

      <Card>
        <CardHeader>
          <CardTitle>{editing ? t("office.edit") : t("office.content")}</CardTitle>
          {editing && <CardDescription>{t("office.edit_hint")}</CardDescription>}
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <ContentEditor
            value={content as never}
            base={(base?.content as never) ?? undefined}
            onChange={onEdit}
            readOnly={!editing}
          />
          {editing && (
            <>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="reason">{t("office.reason")}</Label>
                <Textarea id="reason" value={reason} onChange={(e) => setReason(e.target.value)} />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  onClick={() => act(() => put(`/versions/${detail.id}`, { content, change_reason: reason }), "office.saved")}
                >
                  {t("office.save")}
                </Button>
                <Button
                  disabled={!evaluation?.submittable}
                  onClick={() =>
                    act(async () => {
                      await put(`/versions/${detail.id}`, { content, change_reason: reason });
                      await post(`/versions/${detail.id}/submit`, {});
                    }, "office.submitted")
                  }
                >
                  {t("office.submit")}
                </Button>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {detail.may.withdraw && <WithdrawPanel detail={detail} act={act} />}

      <Card>
        <CardHeader>
          <CardTitle>{t("office.history")}</CardTitle>
        </CardHeader>
        <CardContent>
          <ol className="flex flex-col gap-1 text-sm">
            {detail.events.map((e, index) => (
              <li key={index}>
                <span className="text-muted-foreground">{new Date(e.at).toLocaleString(i18n.language)}</span>{" "}
                <strong>{t(`events.${e.kind}`)}</strong>
                {e.actor && ` · ${e.actor}`}
                {e.reason && ` · ${e.reason}`}
                {e.fallback_note && ` · ${t("office.fallback")}: ${e.fallback_note}`}
              </li>
            ))}
          </ol>
        </CardContent>
      </Card>
    </div>
  );
}

type Act = (action: () => Promise<unknown>, done: string) => Promise<void>;

function ReviewPanel({ detail, act }: { detail: Detail; act: Act }) {
  const { t } = useTranslation();
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [rejectReason, setRejectReason] = useState("");
  const reasons = detail.approval_reasons;
  const may = Object.values(reasons).every(Boolean);
  return (
    <Card className="border-primary/50">
      <CardHeader>
        <CardTitle className="flex items-center gap-1">
            {t("office.review")}
            <Hint topic="four_eyes" />
          </CardTitle>
        <CardDescription>{t("office.review_hint")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <ul className="flex flex-col gap-1 text-sm">
          {(Object.keys(reasons) as (keyof typeof reasons)[]).map((key) => (
            <li key={key}>
              {reasons[key] ? "✓" : "✗"} {t(`office.why.${key}`)}
            </li>
          ))}
        </ul>
        {may && (
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex flex-col gap-1.5">
              <div className="flex items-center gap-1">
                <Label htmlFor="effective">{t("office.effective_from")}</Label>
                <Hint topic="effective_from" />
              </div>
              <Input id="effective" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
            </div>
            <Button onClick={() => act(() => post(`/versions/${detail.id}/approve`, { effective_from: date }), "office.approved")}>
              {t("office.approve")}
            </Button>
          </div>
        )}
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="reject">{t("office.reject_reason")}</Label>
          <Textarea id="reject" value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} />
          <div>
            <Button
              variant="outline"
              disabled={!rejectReason.trim()}
              onClick={() => act(() => post(`/versions/${detail.id}/reject`, { reason: rejectReason }), "office.rejected")}
            >
              {t("office.reject")}
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function WithdrawPanel({ detail, act }: { detail: Detail; act: Act }) {
  const { t } = useTranslation();
  const [reason, setReason] = useState("");
  const [fallback, setFallback] = useState("");
  return (
    <Card className="border-destructive/50">
      <CardHeader>
        <CardTitle className="flex items-center gap-1">
            {t("office.withdraw")}
            <Hint topic="withdraw" />
          </CardTitle>
        <CardDescription>{t("office.withdraw_hint")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="withdraw-reason">{t("office.reason")}</Label>
          <Textarea id="withdraw-reason" value={reason} onChange={(e) => setReason(e.target.value)} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="fallback">{t("office.fallback")}</Label>
          <Input id="fallback" value={fallback} onChange={(e) => setFallback(e.target.value)} />
        </div>
        <div>
          <Button
            variant="destructive"
            disabled={!reason.trim()}
            onClick={() =>
              act(() => post(`/versions/${detail.id}/withdraw`, { reason, fallback_note: fallback }), "office.withdrawn")
            }
          >
            {t("office.withdraw")}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
