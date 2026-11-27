"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ErrorAlert } from "@/components/error-alert";
import { type DeviceProfile, type Evaluation, ProtocolForm } from "@/components/office/protocol-form";
import { ChangesView } from "@/components/office/version/changes-view";
import { EditBar } from "@/components/office/version/edit-bar";
import { VersionHeader } from "@/components/office/version/header";
import { History } from "@/components/office/version/history";
import { ReviewPanel } from "@/components/office/version/review-panel";
import { type Change, type Detail, fetchVersion, type Loaded } from "@/components/office/version/types";
import { Findings } from "@/components/results";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { useAction } from "@/hooks/use-action";
import { ApiError, api, errorCode, post, put } from "@/lib/api";
import type { Json } from "@/lib/json-path";
import { cn } from "@/lib/utils";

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
  const { act, error, setError } = useAction(load);

  useEffect(() => {
    let active = true;
    fetchVersion(id)
      .then((loaded) => {
        if (active) apply(loaded);
      })
      .catch((e: unknown) => {
        if (active) setError({ code: errorCode(e) });
      });
    api<DeviceProfile[]>("/device-profiles")
      .then((list) => {
        if (active) setDevices(list);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [id, apply, setError]);

  // Live check while typing: reference cases and validation, nothing is saved.
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );
  const onEdit = (next: Json) => {
    setContent(next);
    setDirty(true);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      try {
        setEvaluation(await post<Evaluation>("/versions/evaluate", { content: next, protocol_id: detail?.protocol.id ?? null }));
      } catch (e) {
        if (e instanceof ApiError && e.body) {
          const message = t(`errors.${e.code}`, { defaultValue: t("errors.generic") });
          setEvaluation({
            submittable: false,
            cases: [],
            findings: [{ code: "invalid_content", severity: "block", message, params: {} }],
          });
        }
      }
    }, 400);
  };

  if (!detail) {
    if (error) return <ErrorAlert code={error.code} />;
    return <PageSkeleton />;
  }
  const editing = detail.may.edit;
  const changes = detail.based_on ? diff.length : 0;
  const save = () => put(`/versions/${detail.id}`, { content, change_reason: reason });

  return (
    <div className={cn("flex flex-col gap-6", editing && "pb-28")}>
      <VersionHeader detail={detail} onError={(code) => setError({ code })} act={act} />

      {error && (
        <div className="flex flex-col gap-2">
          <ErrorAlert code={error.code} />
          {error.findings && <Findings findings={error.findings} />}
        </div>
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
          onSave={() => act(save, t("office.saved"))}
          onSubmit={() =>
            act(async () => {
              await save();
              await post(`/versions/${detail.id}/submit`, {});
            }, t("office.submitted"))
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
