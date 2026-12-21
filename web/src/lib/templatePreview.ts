import type { ConsoleTemplate } from "./templates";
import { renderReactEmailSource } from "./templateReactSource";

/** HTML d'aperçu : pour les templates React, ne jamais passer par TipTap (getEmailHTML). */
export async function templatePreviewHtml(
  template: Pick<ConsoleTemplate, "html" | "reactSource">,
  options: {
    showCode?: boolean;
    codeDraft?: string;
    /** TipTap export — ignoré dès qu'un reactSource existe (souvent sans les fonds email). */
    visualEditorHtml?: string | null;
  } = {},
): Promise<string> {
  const savedSource = template.reactSource?.trim();
  if (savedSource || options.showCode) {
    const source = options.showCode ? (options.codeDraft ?? savedSource ?? "") : savedSource;
    if (!source.trim()) return template.html;
    try {
      return (await renderReactEmailSource(source)).html;
    } catch {
      return template.html;
    }
  }
  if (options.visualEditorHtml != null && options.visualEditorHtml !== "") {
    return options.visualEditorHtml;
  }
  return template.html;
}