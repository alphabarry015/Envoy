const DEFAULT_CONTACT = "contact@flowenagency.com";

/** Public contact for legal notices (optional build-time override). */
export function siteContactEmail(): string {
  const fromEnv = import.meta.env.VITE_SITE_CONTACT_EMAIL;
  if (typeof fromEnv === "string" && fromEnv.trim()) return fromEnv.trim();
  return DEFAULT_CONTACT;
}