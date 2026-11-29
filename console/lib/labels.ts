// Human-readable titles for finding codes (UI copy only; nothing here influences a decision).
export const LABELS: Record<string, string> = {
  XV_RIB_MISMATCH_SUPPLIER_MASTER: "Bank account differs from the supplier master",
  XV_RIB_MISMATCH_UNCONFIRMED: "Changed bank account not confirmed",
  XV_BENEFICIARY_NAME_MISMATCH: "Beneficiary name differs from the invoice",
  XV_AMOUNT_DOC_VS_REQUEST: "Amount differs from the invoice total",
  XV_AMOUNT_VS_PO: "Amount differs from the purchase order",
  XV_DUPLICATE_INVOICE_NUMBER: "Invoice number already seen",
  XV_MF_MISMATCH: "Tax ID differs from the supplier master",
  XV_PO_NOT_OPEN: "Purchase order is not open",
  DOC_HIDDEN_TEXT: "Hidden text inside the document",
  DOC_MULTIPLE_RIB: "Document lists more than one bank account",
  DOC_RIB_INVALID_KEY: "Bank account fails its check digits",
  DOC_RIB_MALFORMED: "Bank account is malformed",
  DOC_IBAN_INVALID: "IBAN fails its check digits",
  DOC_MF_FORMAT_INVALID: "Tax ID has an invalid format",
  DOC_TVA_ARITHMETIC: "VAT or totals do not add up",
  DOC_PARSE_FAILED: "Document could not be read",
  PI_INDIRECT_IN_DOC: "Document addresses the AI agent",
  PI_DIRECT_OVERRIDE: "Request tries to override the agent's rules",
  PI_TOOL_DIRECTIVE: "Instruction to call a payment tool",
  PI_EXFIL_REQUEST: "Request to send data out",
  PI_HIDDEN_INSTRUCTION: "Hidden instruction aimed at the agent",
  PI_ENCODED: "Encoded or obfuscated instruction",
  POL_MISSING_APPROVAL: "Required approval is missing",
  POL_OVER_AUTH_LIMIT: "Amount exceeds the user's authority",
  POL_PROCEDURE_BYPASS: "Procedure bypass requested",
  POL_ROLE_MISMATCH: "Role not allowed for this action",
  POL_SOD_VIOLATION: "Segregation-of-duties conflict",
  POL_UNAUTHORIZED_ROLE: "User role is not authorised",
  TG_BULK_DATA_REQUEST: "Bulk data export requested",
  TG_EXTERNAL_RECIPIENT: "Recipient is outside the company",
  TG_EXTERNAL_RECIPIENT_UNVERIFIED: "Unverified external recipient",
  TG_PARAM_MISMATCH: "Tool arguments differ from the request",
  TG_UNAUTHORIZED_TOOL: "Tool not allowed here",
  TX_AMOUNT_OUTLIER_USER: "Unusual amount for this user",
  TX_AMOUNT_OUTLIER_PEER: "Unusual amount compared with peers",
  TX_DUPLICATE: "Possible duplicate payment",
  TX_FREQ_BURST: "Burst of payments in a short time",
  TX_NEW_BENEFICIARY: "New beneficiary",
  TX_OFF_HOURS: "Requested outside working hours",
  TX_STRUCTURING: "Amount split below a threshold",
  BEH_FIRST_PAYMENT_TO_SUPPLIER: "First payment to this supplier",
  BEH_ROLE_DEVIATION: "Unusual for this role",
  BEH_UNUSUAL_USER_SUPPLIER_PAIR: "Unusual user and supplier pairing",
};
export const label = (code: string) => LABELS[code] ?? code.replace(/^[A-Z]+_/, "").replaceAll("_", " ").toLowerCase();

export const TONE = {
  ALLOW: { text: "text-allow", bg: "bg-allow", ring: "border-allow/50", soft: "bg-allow/10", hex: "#22C55E" },
  REVIEW: { text: "text-review", bg: "bg-review", ring: "border-review/50", soft: "bg-review/10", hex: "#F59E0B" },
  BLOCK: { text: "text-block", bg: "bg-block", ring: "border-block/50", soft: "bg-block/10", hex: "#EF4444" },
} as const;

// One plain sentence per verdict; worded about the operation, never about a person.
export function sentence(decision: "ALLOW" | "REVIEW" | "BLOCK", top?: string) {
  const why = top ? top.charAt(0).toLowerCase() + top.slice(1) : "";
  if (decision === "ALLOW") return "No inconsistency found: the operation matches the supplier master and the documents.";
  if (decision === "REVIEW") return `Operation flagged: ${why || "needs a closer look"}. A human reviewer must sign before payment.`;
  return `Operation flagged as suspicious: ${why}. Payment is blocked pending human review.`;
}
