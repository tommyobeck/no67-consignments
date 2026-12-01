import "server-only";
import { ROLES } from "./brand.ts";
import { listAllAgreements } from "./docuseal.ts";
import type { Customer } from "./document.ts";

/**
 * Builds the list of people you have sent documents to, from DocuSeal.
 * One entry per email address, using the most recent details; older documents
 * (sent before full details were saved) contribute name and email only.
 */
export async function listCustomers(): Promise<Customer[]> {
  let subs;
  try {
    subs = await listAllAgreements();
  } catch (err) {
    console.error("[customers] could not load from DocuSeal", err);
    return [];
  }
  const byEmail = new Map<string, { c: Customer; at: string }>();
  for (const sub of subs) {
    for (const s of sub.submitters) {
      if (s.role === ROLES.company || !s.email) continue;
      const email = s.email.toLowerCase();
      let saved: Partial<Customer> = {};
      try {
        const raw = s.metadata?.contact;
        saved = typeof raw === "string" ? JSON.parse(raw) : {};
      } catch {
        saved = {};
      }
      const name = (typeof s.metadata?.consignorName === "string" ? (s.metadata.consignorName as string) : "") || saved.name || s.name || "";
      const found: Customer = {
        type: saved.type === "company" ? "company" : "individual",
        name,
        signatoryName: saved.signatoryName ?? "",
        signatoryRole: saved.signatoryRole ?? "",
        email,
        phone: saved.phone ?? "",
        address: saved.address ?? "",
      };
      const prev = byEmail.get(email);
      if (!prev) {
        byEmail.set(email, { c: found, at: sub.created_at });
        continue;
      }
      // Keep the newest values, but don't let an empty newer field wipe an older one.
      const newer = sub.created_at > prev.at;
      const [a, b] = newer ? [found, prev.c] : [prev.c, found];
      const merged: Customer = {
        type: a.phone || a.address || a.signatoryName ? a.type : b.type,
        name: a.name || b.name,
        signatoryName: a.signatoryName || b.signatoryName,
        signatoryRole: a.signatoryRole || b.signatoryRole,
        email,
        phone: a.phone || b.phone,
        address: a.address || b.address,
      };
      byEmail.set(email, { c: merged, at: newer ? sub.created_at : prev.at });
    }
  }
  return [...byEmail.values()].map((v) => v.c).sort((x, y) => x.name.localeCompare(y.name, "en-GB"));
}
