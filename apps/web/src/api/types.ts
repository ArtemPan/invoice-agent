import type { components } from "./schema";

type Schemas = components["schemas"];

export type Me = Schemas["MeOut"];
export type User = Schemas["UserOut"];
export type Allowance = Schemas["AllowanceOut"];
export type DocumentDetail = Schemas["DocumentOut"];
export type DocumentSummary = Schemas["DocumentSummaryOut"];
export type DocumentList = Schemas["DocumentListOut"];
export type DocumentStatus = Schemas["DocumentStatus"];
export type Invoice = Schemas["Invoice"];
export type LineItem = Schemas["LineItem"];
export type Party = Schemas["Party"];
export type Issue = Schemas["Issue"];

export const PENDING_STATUSES: readonly DocumentStatus[] = ["queued", "processing"];

export function isPending(status: DocumentStatus): boolean {
  return PENDING_STATUSES.includes(status);
}

export type InvoiceIn = Schemas["InvoiceIn"];
export type PriceChange = Schemas["PriceChangeOut"];
export type Inbox = Schemas["InboxOut"];
export type InboxMessage = Schemas["InboxMessageOut"];
export type ChatAnswer = Schemas["ChatOut"];
export type ChatMessageIn = Schemas["ChatMessageIn"];
