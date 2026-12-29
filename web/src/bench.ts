export type Bottle = { ndc: string; damage: string; name: string; strength: string; form: string };
export type Order = {
  id: number;
  patient: string;
  drug: string;
  strength: string;
  form: string;
  ndc: string;
  quantity: number;
  directions: string;
  signed_by: string | null;
  shelf: Bottle[];
};
export type Verdict = "match" | "stop" | "check";
export type Scan = {
  scan_id: number;
  verdict: Verdict;
  reason: string;
  ndc: string | null;
  fields: { label: string; ordered: string; bottle: string; same: boolean }[];
  reading: { barcode: string | null; printed: string | null; boxes: { kind: string; x: number; y: number; w: number; h: number }[] };
  photo: string;
};
export type Logged = {
  id: number;
  order_id: number;
  patient: string;
  scanned_at: string;
  verdict: Verdict;
  reason: string;
  ndc: string | null;
  signed_by: string | null;
  note: string | null;
};
export type Evaluation = {
  trials: number;
  right_bottles: number;
  right_passed: number;
  wrong_bottles: number;
  wrong_passed: number;
  wrong_stopped: number;
  wrong_sent_to_hand_check: number;
};

export const STAMP: Record<Verdict, string> = { match: "Match", stop: "Do not dispense", check: "Check by hand" };

export function canSign(verdict: Verdict, initials: string, note: string): boolean {
  if (verdict === "stop" || !/^[A-Za-z]{2,4}$/.test(initials)) return false;
  return verdict === "match" || note.trim().length > 0;
}

export function labelUrl(bottle: Bottle): string {
  return `/api/label/${bottle.ndc}?damage=${bottle.damage}`;
}
