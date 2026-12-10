import { ArrowLeft } from "lucide-react";
import { Link } from "react-router-dom";

type EnvoyBackLinkProps = {
  to?: string;
  backLabel?: string;
  className?: string;
};

export default function EnvoyBackLink({
  to = "/",
  backLabel = "Retour",
  className = "",
}: EnvoyBackLinkProps) {
  return (
    <Link
      to={to}
      className={`group flex shrink-0 items-center overflow-hidden rounded-sm border border-white/10 px-3 py-2.5 transition-colors hover:border-white/25 hover:bg-white/10 ${className}`}
    >
      <span className="relative flex min-h-5 w-full items-center">
        <span className="flex items-center gap-2.5 transition-all duration-200 group-hover:-translate-y-full group-hover:opacity-0">
          <span className="inline-block size-2 shrink-0 bg-white" aria-hidden="true" />
          <span className="text-sm font-semibold tracking-[0.18em] text-white">ENVOY</span>
        </span>
        <span className="absolute inset-0 flex translate-y-full items-center gap-2 text-sm font-medium text-white opacity-0 transition-all duration-200 group-hover:translate-y-0 group-hover:opacity-100">
          <ArrowLeft className="size-4 shrink-0" strokeWidth={2} aria-hidden="true" />
          {backLabel}
        </span>
      </span>
    </Link>
  );
}