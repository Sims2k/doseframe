"use client";

import { PlusIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { ErrorAlert } from "@/components/error-alert";
import { ResponsiveDialog } from "@/components/responsive-dialog";
import { Button } from "@/components/ui/button";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectSeparator, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useLocale } from "@/components/providers";
import { api, errorCode, post, type ProtocolTitle } from "@/lib/api";
import { titleText } from "@/lib/protocol-title";

const NEW = "__new";

export type Template = { versionId: string; label: string; medicationId: string };

/**
 * A new protocol starts as a copy of an existing one. The copy is an ordinary draft: the editor
 * changes its values and reference cases, and it is approved like every other change.
 */
export function NewProtocolDialog({ templates }: { templates: Template[] }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [medications, setMedications] = useState<{ id: string; name: string }[]>([]);
  const [medication, setMedication] = useState("");
  const [newMedication, setNewMedication] = useState({ name: "", active_ingredient: "" });
  const [name, setName] = useState("");
  const [template, setTemplate] = useState(templates[0]?.versionId ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    api<{ id: string; name: string }[]>("/office/medications")
      .then(setMedications)
      .catch(() => setMedications([]));
  }, [open]);

  const creatingMedication = medication === NEW;
  const ready =
    template &&
    (creatingMedication ? newMedication.name.trim() && newMedication.active_ingredient.trim() : medication);

  const create = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!ready) return;
    setBusy(true);
    setError(null);
    try {
      const medicationId = creatingMedication
        ? (await post<{ id: string }>("/office/medications", { ...newMedication, trade_names: [] })).id
        : medication;
      const source = await api<{ content: unknown }>(`/versions/${template}`);
      const draft = await post<{ id: string; title: ProtocolTitle }>("/protocols", {
        medication_id: medicationId,
        name: name.trim(),
        content: source.content,
      });
      toast.success(t("office.protocol_created", { name: titleText(draft.title, name.trim(), (k, p) => t(k, p), locale) }));
      setOpen(false);
      router.push(`/office/versions/${draft.id}`);
    } catch (e) {
      setError(errorCode(e));
      setBusy(false);
    }
  };

  return (
    <ResponsiveDialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) {
          setError(null);
          setBusy(false);
        }
      }}
      trigger={
        <Button>
          <PlusIcon />
          {t("office.new_protocol")}
        </Button>
      }
      title={t("office.new_protocol")}
      description={t("office.new_protocol_text")}
      onSubmit={create}
      footer={
        <Button type="submit" disabled={!ready || busy}>
          {t("office.create_draft")}
        </Button>
      }
    >
      <FieldGroup>
        <Field>
          <FieldLabel htmlFor="new-medication">{t("medication")}</FieldLabel>
          <Select value={medication} onValueChange={setMedication}>
            <SelectTrigger id="new-medication" className="w-full">
              <SelectValue placeholder={t("office.choose")} />
            </SelectTrigger>
            <SelectContent>
              {medications.map((m) => (
                <SelectItem key={m.id} value={m.id}>
                  {m.name}
                </SelectItem>
              ))}
              <SelectSeparator />
              <SelectItem value={NEW}>{t("office.new_medication")}</SelectItem>
            </SelectContent>
          </Select>
        </Field>
        {creatingMedication && (
          <div className="grid gap-4 rounded-lg border bg-muted/40 p-3 sm:grid-cols-2">
            <Field>
              <FieldLabel htmlFor="medication-name">{t("office.medication_name")}</FieldLabel>
              <Input
                id="medication-name"
                className="bg-card"
                value={newMedication.name}
                onChange={(e) => setNewMedication({ ...newMedication, name: e.target.value })}
              />
            </Field>
            <Field>
              <FieldLabel htmlFor="active-ingredient">{t("office.active_ingredient")}</FieldLabel>
              <Input
                id="active-ingredient"
                className="bg-card"
                value={newMedication.active_ingredient}
                onChange={(e) => setNewMedication({ ...newMedication, active_ingredient: e.target.value })}
              />
            </Field>
          </div>
        )}
        <Field>
          <FieldLabel htmlFor="protocol-name">{t("office.protocol_name")}</FieldLabel>
          <Input id="protocol-name" value={name} onChange={(e) => setName(e.target.value)} />
          <FieldDescription>{t("office.protocol_name_text")}</FieldDescription>
        </Field>
        <Field>
          <FieldLabel htmlFor="template">{t("office.template")}</FieldLabel>
          <Select value={template} onValueChange={setTemplate}>
            <SelectTrigger id="template" className="w-full">
              <SelectValue placeholder={t("office.choose")} />
            </SelectTrigger>
            <SelectContent>
              {templates.map((tpl) => (
                <SelectItem key={tpl.versionId} value={tpl.versionId}>
                  {tpl.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <FieldDescription>{t("office.template_text")}</FieldDescription>
        </Field>
        {error && <ErrorAlert code={error} />}
      </FieldGroup>
    </ResponsiveDialog>
  );
}
