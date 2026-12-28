import api from "@/lib/api";

// Back-office: a payout the team makes by itself, then records (ADR-086)

export interface ManualPayoutPreview {
  /** To pay now, once withheld what the host still owes */
  amount: number;
  withheld: number;
  /** Why it must not be paid now; empty: it can be */
  blocked: string;
  /** A second person must approve before anything is paid */
  validation: "" | "required" | "waiting";
  /** Where the money can leave from; empty: this money is not in the ledger yet */
  money_accounts: { code: string; label: string }[];
  default_account: string;
  account: { country: string; operator: string; number: string; holder: string } | null;
}

export interface ManualPayoutRecord {
  amount: number;
  reference: string;
  money_account: string;
}

const address = (type: string, id: string) => `/v1/admin/paiements/finances/versements/${type}/${id}/manual/`;

export async function readManualPayout(type: string, id: string) {
  return (await api.get<ManualPayoutPreview>(address(type, id))).data;
}

/** From the threshold, only asks a second person (202): nothing must be paid before. */
export async function recordManualPayout(type: string, id: string, payout: ManualPayoutRecord) {
  const answer = await api.post<{ detail: string }>(address(type, id), payout);
  return { waiting: answer.status === 202, message: answer.data.detail };
}
