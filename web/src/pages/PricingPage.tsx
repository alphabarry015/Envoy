import { Check, Mail } from "lucide-react";
import { Link } from "react-router-dom";

import SiteFooter from "../components/SiteFooter";
import SiteHeader from "../components/SiteHeader";
import FiberField from "../components/ui/FiberField";
import SplitPillButton from "../components/ui/SplitPillButton";

const CONTACT_EMAIL = "contact@flowenagency.com";
const ENTERPRISE_MAIL = `mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("Envoy — Enterprise")}`;

type PlanId = "free" | "pro" | "enterprise";

const PLANS: Array<{
  id: PlanId;
  name: string;
  priceLabel: string;
  priceDetail: string;
  highlights: string[];
  featured?: boolean;
  comingSoon?: boolean;
  cta: { label: string; to?: string; href?: string };
}> = [
  {
    id: "free",
    name: "Free",
    priceLabel: "$0",
    priceDetail: "per month",
    highlights: [
      "Sandbox and live API keys (low quotas)",
      "One verified domain, console & templates",
      "Up to 300 live emails / month included",
      "Up to 500 sandbox sends / month",
    ],
    cta: { label: "Request access", to: "/request-access" },
  },
  {
    id: "pro",
    name: "Pro",
    priceLabel: "$9",
    priceDetail: "per month",
    comingSoon: true,
    highlights: [
      "Live API keys on verified domains",
      "Up to 10,000 emails / month included",
      "Per-key quotas, webhooks, suppression",
      "Delivery events and searchable logs",
    ],
    cta: { label: "Request access", to: "/request-access" },
  },
  {
    id: "enterprise",
    name: "Enterprise",
    priceLabel: "Contact",
    priceDetail: "Volume & SLA on request",
    highlights: [
      "Custom monthly send limits",
      "Priority onboarding and review",
      "Dedicated operational contact",
      "Terms for procurement teams",
    ],
    cta: { label: "Contact us", href: ENTERPRISE_MAIL },
  },
];

const INCLUDED = [
  "Hosted dashboard and REST API",
  "Verified sending domains",
  "HTML templates and starter gallery",
  "Bounce handling and suppression list",
  "API keys stored as hashes only",
  "Audit-friendly delivery and API logs",
] as const;

function PlanCard({ plan }: { plan: (typeof PLANS)[number] }) {
  const border = plan.comingSoon
    ? "border-white/10 bg-[#062a6e]/50"
    : plan.featured
      ? "border-white/25 bg-[#0839B0]/70 ring-1 ring-white/20"
      : "border-white/10 bg-[#0839B0]/40";

  const muted = plan.comingSoon;

  return (
    <article
      className={`relative flex h-full flex-col rounded-sm border p-5 sm:p-6 md:p-7 ${
        muted ? "opacity-55 saturate-[0.65]" : ""
      } ${border}`}
      aria-disabled={muted || undefined}
    >
      {muted ? (
        <p className="mb-4 inline-flex w-fit items-center rounded-sm border border-white/15 bg-white/10 px-2.5 py-1 font-mono text-[10px] tracking-widest text-white/70 uppercase">
          Coming soon
        </p>
      ) : null}
      <h2
        className={`text-xl font-semibold tracking-tight md:text-2xl ${
          muted ? "text-white/70" : "text-white"
        }`}
      >
        {plan.name}
      </h2>
      <div className="mt-5 border-t border-white/10 pt-5">
        <p
          className={`text-3xl font-semibold tracking-tight md:text-4xl ${
            muted ? "text-white/60" : "text-white"
          }`}
        >
          {plan.priceLabel}
        </p>
        <p className="mt-1 text-sm text-white/60">{plan.priceDetail}</p>
      </div>
      <ul className="mt-6 flex flex-1 flex-col gap-3 text-sm md:text-[0.9375rem]">
        {plan.highlights.map((item) => (
          <li key={item} className="flex gap-2.5">
            <Check
              className={`mt-0.5 size-4 shrink-0 ${muted ? "text-white/35" : "text-[#9ec4ff]"}`}
              strokeWidth={2.5}
              aria-hidden="true"
            />
            <span className={muted ? "text-white/55" : "text-white/80"}>{item}</span>
          </li>
        ))}
      </ul>
      <div className="mt-8">
        {muted ? (
          <p className="w-full rounded-sm border border-dashed border-white/20 bg-white/5 px-4 py-3 text-center text-sm font-medium text-white/60">
            Available soon — we&apos;re finishing checkout for Pro.
          </p>
        ) : (
          <SplitPillButton
            label={plan.cta.label}
            to={plan.cta.to}
            href={plan.cta.href}
            className="w-full [&>span:first-child]:flex-1 [&>span:first-child]:justify-center"
          />
        )}
      </div>
    </article>
  );
}

export default function PricingPage() {
  return (
    <main className="envoy-public-surface relative flex min-h-svh flex-col overflow-hidden bg-[#0A4BD6] text-white">
      <div className="pointer-events-none absolute inset-0" aria-hidden="true">
        <FiberField intensity={0.26} />
      </div>
      <SiteHeader variant="overlay" />

      <div className="relative z-10 mx-auto w-full max-w-[92rem] flex-1 px-4 py-10 sm:px-5 md:px-8 md:py-16 lg:py-20">
        <header className="mb-10 max-w-3xl md:mb-12 lg:mb-14">
          <p className="mb-4 font-mono text-xs tracking-widest text-white/80 uppercase">
            <span aria-hidden="true">■ </span>
            Pricing
          </p>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl md:text-5xl">
            Simple, volume-based pricing.
          </h1>
          <p className="mt-6 max-w-2xl text-base leading-relaxed text-white/80 md:text-lg">
            Start on <strong className="font-medium text-white">Free</strong> with light live and
            sandbox usage. <strong className="font-medium text-white">Pro</strong> at $9/month is
            coming soon for higher volume. For custom limits today, choose{" "}
            <strong className="font-medium text-white">Enterprise</strong>.
          </p>
          <a
            href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("Envoy — pricing question")}`}
            className="mt-6 inline-flex items-center gap-2 text-sm font-medium text-[#9ec4ff] underline-offset-4 hover:underline"
          >
            <Mail className="size-4" aria-hidden="true" />
            {CONTACT_EMAIL}
          </a>
        </header>

        <div className="grid gap-5 md:grid-cols-3 md:gap-6">
          {PLANS.map((plan) => (
            <PlanCard key={plan.id} plan={plan} />
          ))}
        </div>

        <section
          aria-labelledby="included-heading"
          className="mt-16 rounded-sm border border-white/10 bg-white/5 p-5 sm:p-6 md:mt-20 md:p-8"
        >
          <h2
            id="included-heading"
            className="text-lg font-semibold tracking-tight text-white md:text-xl"
          >
            Included on every plan
          </h2>
          <ul className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {INCLUDED.map((item) => (
              <li key={item} className="flex gap-2 text-sm text-white/80 md:text-[0.9375rem]">
                <Check className="size-4 shrink-0 text-[#9ec4ff]" aria-hidden="true" />
                {item}
              </li>
            ))}
          </ul>
          <p className="mt-8 text-sm text-white/60">
            Need details for procurement? See the{" "}
            <Link to="/privacy" className="text-[#9ec4ff] underline-offset-4 hover:underline">
              Privacy Policy
            </Link>{" "}
            and{" "}
            <Link to="/docs" className="text-[#9ec4ff] underline-offset-4 hover:underline">
              API docs
            </Link>
            .
          </p>
        </section>
      </div>

      <SiteFooter />
    </main>
  );
}