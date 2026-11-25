"use client";

import { useCallback, useState } from "react";
import type { Patient } from "@/components/flows/steps";
import type { Match, Quantity } from "@/lib/api";

type Prescription = { workflow: Match["workflow"]; dose: Quantity };

export function prescriptionFor(
  previous: Prescription | null,
  match: { workflow: Match["workflow"]; units: Pick<Match["units"], "dose"> },
): Quantity | null {
  if (!previous || previous.workflow !== match.workflow) return null;
  const units = match.units.dose;
  return [units.default, ...units.usual, ...units.more].includes(previous.dose.unit)
    ? previous.dose
    : null;
}

/**
 * The four steps shared by both bedside flows: patient, protocol, input, result. Each step is
 * done once its value is set; stepping back clears the newest one and keeps the patient's
 * input for the first step. `onResult` hears every change of the result, also a reset.
 */
export function useStepFlow<R>(onResult?: (result: R | null) => void) {
  const [round, setRound] = useState(0);
  const [patient, setPatient] = useState<Patient | null>(null);
  const [match, setMatch] = useState<Match | null>(null);
  const [result, setResultState] = useState<R | null>(null);
  const [lastPatient, setLastPatient] = useState<Patient | null>(null);
  const [prescription, setPrescription] = useState<Prescription | null>(null);
  const [draftWeight, setDraftWeight] = useState<Quantity | null>(null);

  const setResult = useCallback(
    (next: R | null) => {
      setResultState(next);
      onResult?.(next);
    },
    [onResult],
  );
  const restart = useCallback(() => {
    setPrescription(null);
    setDraftWeight(null);
    setLastPatient(null);
    setPatient(null);
    setMatch(null);
    setResult(null);
    setRound((r) => r + 1);
  }, [setResult]);
  const back = useCallback(() => {
    if (result) setResult(null);
    else if (match) {
      if (patient && draftWeight) setPatient({ ...patient, weight: draftWeight });
      setDraftWeight(null);
      setMatch(null);
    }
    else if (patient) {
      setPrescription(null);
      setLastPatient(patient);
      setPatient(null);
    }
  }, [result, match, patient, draftWeight, setResult]);

  const step = !patient ? 0 : !match ? 1 : !result ? 2 : 3;
  return { round, step, patient, setPatient, match, setMatch, result, setResult, lastPatient, restart, back, prescription, setPrescription, setDraftWeight };
}
