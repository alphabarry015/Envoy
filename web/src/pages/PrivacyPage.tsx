import type { ReactNode } from "react";
import { Building2, Globe, Mail, Users } from "lucide-react";

import SiteFooter from "../components/SiteFooter";
import SiteHeader from "../components/SiteHeader";
import FiberField from "../components/ui/FiberField";

const CONTACT_EMAIL = "contact@flowenagency.com";
const WEBSITE_URL = "https://envoy.flowenagency.com";
const UPDATED = "December 9, 2026";

type AudienceId = "all" | "customers" | "visitors" | "partners" | "recipients";

const AUDIENCE: Record<
  AudienceId,
  { label: string; short: string; icon: typeof Users }
> = {
  all: { label: "Everyone", short: "All readers", icon: Globe },
  customers: { label: "Customers", short: "Account holders", icon: Users },
  visitors: { label: "Visitors", short: "Website & access requests", icon: Globe },
  partners: { label: "Partners", short: "Vendors & integrations", icon: Building2 },
  recipients: { label: "Recipients", short: "People emailed by customers", icon: Mail },
};

function AudienceTag({ id }: { id: AudienceId }) {
  const { label } = AUDIENCE[id];
  return (
    <span className="inline-flex shrink-0 items-center rounded-sm border border-white/15 bg-white/10 px-2 py-0.5 font-mono text-[10px] tracking-wide text-white/80 uppercase">
      {label}
    </span>
  );
}

function Section({
  id,
  title,
  audiences,
  children,
}: {
  id: string;
  title: string;
  audiences?: AudienceId[];
  children: ReactNode;
}) {
  return (
    <section id={id} className="scroll-mt-28 rounded-sm border border-white/10 bg-[#0839B0]/40 p-5 sm:p-6 md:p-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 className="text-lg font-semibold tracking-tight text-white md:text-xl">{title}</h2>
        {audiences?.length ? (
          <div className="flex flex-wrap gap-1.5">
            {audiences.map((audience) => (
              <AudienceTag key={audience} id={audience} />
            ))}
          </div>
        ) : null}
      </div>
      <div className="mt-4 space-y-4 text-base leading-relaxed text-white/75 md:text-[1.0625rem] md:leading-[1.65]">
        {children}
      </div>
    </section>
  );
}

function Callout({ children }: { children: ReactNode }) {
  return (
    <div className="rounded-sm border border-white/15 bg-white/5 px-4 py-3 text-white/85">
      {children}
    </div>
  );
}

function MailLink() {
  return (
    <a
      href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("Privacy Envoy")}`}
      className="font-medium text-[#9ec4ff] underline-offset-4 hover:underline"
    >
      {CONTACT_EMAIL}
    </a>
  );
}

const TOC: Array<{ id: string; label: string }> = [
  { id: "who", label: "Who this policy is for" },
  { id: "collect", label: "Information we collect" },
  { id: "use", label: "How we use information" },
  { id: "email-consent", label: "Email & consent" },
  { id: "bounces", label: "Bounces & suppression" },
  { id: "share", label: "How we share information" },
  { id: "retention", label: "Data retention" },
  { id: "security", label: "Security" },
  { id: "rights", label: "Your rights" },
  { id: "cookies", label: "Cookies" },
  { id: "changes", label: "Changes" },
  { id: "contact", label: "Contact" },
];

export default function PrivacyPage() {
  return (
    <main className="envoy-public-surface relative flex min-h-svh flex-col bg-[#0A4BD6] text-white">
      <div className="pointer-events-none absolute inset-0" aria-hidden="true">
        <FiberField intensity={0.22} />
      </div>
      <SiteHeader variant="overlay" showNav={false} />

      <article className="relative z-10 mx-auto w-full max-w-5xl flex-1 px-4 py-10 sm:px-5 md:px-10 md:py-16 lg:max-w-6xl lg:px-12 lg:py-20">
        <p className="mb-4 font-mono text-xs tracking-widest text-white/50 uppercase">
          <span aria-hidden="true">■ </span>
          Legal
        </p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl md:text-5xl">
          Privacy Policy
        </h1>
        <p className="mt-6 text-sm text-white/60">Last updated: {UPDATED}</p>

        <div className="mt-8 rounded-sm border border-white/15 bg-[#0839B0]/55 p-5 md:p-7">
          <p className="text-base leading-relaxed text-white/85 md:text-lg">
            Flowen Agency LLC (&quot;Envoy&quot;, &quot;we&quot;, &quot;us&quot;) operates{" "}
            <strong className="font-medium text-white">Envoy</strong>, a paid, proprietary,
            hosted transactional email platform at{" "}
            <a
              href={WEBSITE_URL}
              className="font-medium text-[#9ec4ff] underline-offset-4 hover:underline"
            >
              envoy.flowenagency.com
            </a>
            . This policy explains how we handle personal information for{" "}
            <strong className="font-medium text-white">customers</strong> who use the dashboard and
            API, <strong className="font-medium text-white">visitors</strong> who browse our site or
            request access, <strong className="font-medium text-white">partners</strong> we work
            with to run the service, and anyone who needs a clear picture of our practices.
          </p>
        </div>

        <nav
          aria-label="On this page"
          className="mt-10 rounded-sm border border-white/10 bg-white/5 p-4 md:p-5"
        >
          <p className="mb-3 font-mono text-[11px] tracking-widest text-white/50 uppercase">
            On this page
          </p>
          <ul className="columns-1 gap-x-8 text-sm text-white/80 sm:columns-2">
            {TOC.map((item) => (
              <li key={item.id} className="mb-2 break-inside-avoid">
                <a href={`#${item.id}`} className="hover:text-white hover:underline underline-offset-4">
                  {item.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="mt-12 space-y-8">
          <Section id="who" title="Who this policy is for" audiences={["all"]}>
            <p>
              The same principles apply across Envoy, but{" "}
              <strong className="font-medium text-white">not every section concerns you</strong>.
              Use the tags on each section below.
            </p>
            <ul className="grid gap-3 sm:grid-cols-2">
              {(
                [
                  ["customers", "You have an Envoy account and send mail through our API or console."],
                  ["visitors", "You browse our marketing site, read the docs, or submit a request access form."],
                  ["partners", "You provide infrastructure, payments, or professional services to Flowen Agency LLC."],
                  ["recipients", "You received an email sent by one of our customers through Envoy, not from us directly."],
                ] as const
              ).map(([id, text]) => {
                const meta = AUDIENCE[id];
                const Icon = meta.icon;
                return (
                  <li
                    key={id}
                    className="flex gap-3 rounded-sm border border-white/10 bg-black/15 p-4"
                  >
                    <Icon className="mt-0.5 size-4 shrink-0 text-[#9ec4ff]" aria-hidden="true" />
                    <div className="min-w-0">
                      <p className="font-medium text-white">{meta.label}</p>
                      <p className="mt-1 text-sm text-white/70">{text}</p>
                    </div>
                  </li>
                );
              })}
            </ul>
            <Callout>
              <strong className="font-medium text-white">Controller.</strong> For account, billing,
              and platform data, Flowen Agency LLC is the data controller. Our customers choose whom
              they email; they are responsible for lawful outreach to their recipients. We process
              send content and delivery events as part of providing the service to those customers.
            </Callout>
          </Section>

          <Section id="collect" title="1. Information we collect" audiences={["customers", "visitors", "partners"]}>
            <p>
              <strong className="font-medium text-white">Account information (customers).</strong>{" "}
              When you create an Envoy account, we collect your name, email address, and account
              credentials. If you subscribe to a paid plan, our payment provider collects your
              payment details; we do not store full card numbers on our servers.
            </p>
            <p>
              <strong className="font-medium text-white">Access requests (visitors).</strong> If you
              submit the request access form, we collect the details you provide (such as name,
              email, organization, volume, and use case) to review your application and contact you.
            </p>
            <p>
              <strong className="font-medium text-white">Sending domains and configuration (customers).</strong>{" "}
              To send email through Envoy, you verify your sending domain. We store your domain names
              and the DNS verification status (DKIM, SPF, MAIL FROM, and DMARC) associated with your
              account.
            </p>
            <p>
              <strong className="font-medium text-white">Email data processed on your behalf (customers; affects recipients).</strong>{" "}
              When you send email through the platform, we process the messages you send, including
              sender and recipient addresses, subject lines, and message content, solely to deliver
              them and to provide the service. We also process delivery events: deliveries, bounces,
              complaints, and rejections.
            </p>
            <p>
              <strong className="font-medium text-white">Partner and vendor data (partners).</strong>{" "}
              If you work with us as a supplier or integration partner, we collect business contact
              details, contractual information, and limited technical logs needed to operate the
              relationship, separate from end customer mailboxes.
            </p>
            <p>
              <strong className="font-medium text-white">Usage and technical data (all site users).</strong>{" "}
              We collect basic technical information when you use the website and dashboard, such as
              IP address, browser type, and pages visited, to operate, secure, and improve the
              service.
            </p>
          </Section>

          <Section id="use" title="2. How we use information" audiences={["all"]}>
            <p>We use the information we collect to:</p>
            <ul className="list-disc space-y-2 pl-5">
              <li>provide and operate the platform, including sending and delivering customer email,</li>
              <li>verify sending domains and authenticate messages,</li>
              <li>show delivery, bounce, and complaint information in the dashboard,</li>
              <li>
                detect and prevent abuse, spam, and violations of our Terms of Service and Acceptable
                Use Policy,
              </li>
              <li>communicate with customers, visitors, and partners about accounts, requests, and the service,</li>
              <li>comply with legal obligations.</li>
            </ul>
            <Callout>
              We <strong className="font-medium text-white">do not sell</strong> your personal
              information. We do not use customer email content or recipient addresses for
              advertising, and we do not build marketing profiles of your recipients.
            </Callout>
          </Section>

          <Section id="email-consent" title="3. Email communications and consent" audiences={["customers", "recipients", "visitors"]}>
            <p>
              Envoy is a platform for transactional email. Our customers send email through Envoy to
              their own recipients.
            </p>
            <p>
              <strong className="font-medium text-white">Messages from Envoy to you (customers & visitors).</strong>{" "}
              We send service email about your account or request, for example confirmations, password
              resets, billing notices, access decisions, and important service updates. These are
              part of the service, not third party ads.
            </p>
            <p>
              Any marketing email <em>from Flowen Agency LLC</em> requires your prior consent and
              includes an unsubscribe link. Unsubscribing takes effect immediately.
            </p>
            <p>
              <strong className="font-medium text-white">Messages from our customers (recipients).</strong>{" "}
              If you received mail because a business uses Envoy, that business, not Flowen Agency
              LLC, decided to contact you. Contact that sender to opt out or exercise your rights
              regarding their mailing. Our Acceptable Use Policy requires customers to honor consent
              and prohibits unsolicited bulk email and purchased or rented lists; we suspend accounts
              that violate it.
            </p>
          </Section>

          <Section id="bounces" title="4. Bounces, complaints, and suppression" audiences={["customers", "recipients"]}>
            <p>
              To protect deliverability for all customers, we process delivery events for every
              message sent through the platform.
            </p>
            <ul className="list-disc space-y-2 pl-5">
              <li>
                When an address hard bounces or a recipient files a spam complaint, that address is
                automatically suppressed for the sending customer and is not emailed again through
                that customer&apos;s account.
              </li>
              <li>
                Customers can view bounces, complaints, and suppressed addresses in the dashboard and
                manage their suppression list.
              </li>
              <li>
                We monitor bounce and complaint rates per account. Abnormal rates may lead to
                throttling, review, or suspension to protect the platform.
              </li>
            </ul>
          </Section>

          <Section id="share" title="5. How we share information" audiences={["customers", "partners", "all"]}>
            <p>We share information only as needed to provide and operate Envoy:</p>
            <p>
              <strong className="font-medium text-white">Infrastructure providers.</strong> We use
              trusted cloud and email delivery vendors to send, deliver, and host the platform. They
              process data on our behalf under contractual and security commitments.
            </p>
            <p>
              <strong className="font-medium text-white">Payment and business partners.</strong>{" "}
              Payment processors and other vendors that support billing, security, or operations
              receive only what they need to perform their role.
            </p>
            <p>
              <strong className="font-medium text-white">Legal requirements.</strong> We may disclose
              information if required by law, or to protect our rights, our users, partners, or the
              public.
            </p>
            <p>We do not sell personal information to third parties.</p>
          </Section>

          <Section id="retention" title="6. Data retention" audiences={["customers", "visitors"]}>
            <p>
              We keep account information while your account is active. Access request data is kept
              for as long as needed to process your application and maintain a record of decisions.
              Email content and event data are kept only as long as needed to operate the service,
              provide delivery history, handle bounces and complaints, and meet legal obligations.
              Suppressed addresses remain on suppression lists so they are not emailed again. When
              you delete your account, we delete or anonymize personal information, except where
              retention is required by law or needed to maintain suppression lists and prevent abuse.
            </p>
          </Section>

          <Section id="security" title="7. Security" audiences={["customers", "partners"]}>
            <p>
              We use technical and organizational measures to protect information, including
              encryption in transit, access controls, and API keys that can be rotated or revoked from
              the dashboard. No system is perfectly secure. Customers and partners should protect
              credentials, API keys, and shared documents.
            </p>
          </Section>

          <Section id="rights" title="8. Your rights and choices" audiences={["customers", "visitors", "recipients"]}>
            <p>
              <strong className="font-medium text-white">Customers and visitors:</strong> access,
              correct, or delete personal information from account settings where available, or by
              contacting us at <MailLink />. Depending on where you live, you may have additional
              rights (copy of data, objection, restriction). We respond within a reasonable time.
            </p>
            <p>
              <strong className="font-medium text-white">Recipients of customer email:</strong>{" "}
              direct privacy requests about why you received a message to the organization that sent
              it. If deliverability or abuse on the platform is involved, you may notify us at{" "}
              <MailLink /> and we will review within our policies and law.
            </p>
          </Section>

          <Section id="cookies" title="9. Cookies" audiences={["visitors", "customers"]}>
            <p>
              We use only the cookies needed to operate the website and keep you signed in. We do not
              use advertising cookies.
            </p>
          </Section>

          <Section id="changes" title="10. Changes to this policy" audiences={["all"]}>
            <p>
              We may update this Privacy Policy from time to time. When we make material changes, we
              will update the date at the top of this page and, where appropriate, notify account
              holders by email.
            </p>
          </Section>

          <Section id="contact" title="11. Contact us" audiences={["all"]}>
            <div className="rounded-sm border border-white/15 bg-white/5 p-5">
              <p className="text-lg font-semibold text-white">Flowen Agency LLC</p>
              <dl className="mt-4 space-y-2 text-sm sm:text-base">
                <div className="flex flex-col gap-0.5 sm:flex-row sm:gap-3">
                  <dt className="shrink-0 font-mono text-xs tracking-wide text-white/50 uppercase">
                    Email
                  </dt>
                  <dd>
                    <MailLink />
                  </dd>
                </div>
                <div className="flex flex-col gap-0.5 sm:flex-row sm:gap-3">
                  <dt className="shrink-0 font-mono text-xs tracking-wide text-white/50 uppercase">
                    Website
                  </dt>
                  <dd>
                    <a
                      href={WEBSITE_URL}
                      className="font-medium text-[#9ec4ff] underline-offset-4 hover:underline"
                    >
                      {WEBSITE_URL}
                    </a>
                  </dd>
                </div>
              </dl>
              <p className="mt-4 text-sm text-white/65">
                Customers, visitors, partners, and recipients may use this contact for privacy
                questions. Please say which category applies so we can route your request quickly.
              </p>
            </div>
          </Section>
        </div>
      </article>

      <SiteFooter />
    </main>
  );
}