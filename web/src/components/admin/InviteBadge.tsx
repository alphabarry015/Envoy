export default function InviteBadge({
  kind,
  template,
  templateVersion,
}: {
  kind: string | null | undefined;
  template?: string | null;
  templateVersion?: number | null;
}) {
  return (
    <>
      {kind === "invite" ? (
        <span className="ml-2 inline-flex shrink-0 rounded-sm bg-orange-50 px-1.5 py-0.5 align-middle font-mono text-[10px] tracking-widest text-orange-700 uppercase">
          Invite
        </span>
      ) : null}
      {kind === "template_test" ? (
        <span className="ml-2 inline-flex shrink-0 rounded-sm bg-violet-50 px-1.5 py-0.5 align-middle font-mono text-[10px] tracking-widest text-violet-700 uppercase">
          Test
        </span>
      ) : null}
      {template ? (
        <span className="ml-2 inline-flex shrink-0 rounded-sm bg-[#0A4BD6]/10 px-1.5 py-0.5 align-middle font-mono text-[10px] text-[#0A4BD6]">
          {template}
          {templateVersion ? ` · v${templateVersion}` : ""}
        </span>
      ) : null}
    </>
  );
}
