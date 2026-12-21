import { describe, expect, it } from "vitest";

import { AZENCE_LIKE_REACT_SOURCE } from "./templateReactSource.fixtures";
import { renderReactEmailSource } from "./templateReactSource";
import { templatePreviewHtml } from "./templatePreview";

function expectEmailBackgrounds(html: string) {
  const lower = html.toLowerCase();
  expect(lower).toMatch(/#fff7ed/);
  expect(lower).toMatch(/#111827/);
}

describe("renderReactEmailSource backgrounds", () => {
  it("conserve les fonds Body et tableaux AZENCE dans le HTML compilé", async () => {
    const { html } = await renderReactEmailSource(AZENCE_LIKE_REACT_SOURCE);
    expectEmailBackgrounds(html);
    expect(html).toContain("AZENCE");
  });
});

describe("templatePreviewHtml", () => {
  it("ignore un export TipTap dégradé quand reactSource est défini", async () => {
    const { html: compiled } = await renderReactEmailSource(AZENCE_LIKE_REACT_SOURCE);
    const strippedTipTap =
      "<p>AZENCE</p><p style=\"color:#F97316\">code</p>";

    const preview = await templatePreviewHtml(
      { html: strippedTipTap, reactSource: AZENCE_LIKE_REACT_SOURCE },
      { visualEditorHtml: strippedTipTap },
    );

    expectEmailBackgrounds(preview);
    expect(preview).not.toBe(strippedTipTap);
    expect(compiled.toLowerCase()).toMatch(/#fff7ed/);
  });

  it("recompile depuis reactSource après chargement (simulation rechargement)", async () => {
    const { html: sendHtml, text } = await renderReactEmailSource(AZENCE_LIKE_REACT_SOURCE);
    const preview = await templatePreviewHtml({
      html: sendHtml,
      reactSource: AZENCE_LIKE_REACT_SOURCE,
    });

    expectEmailBackgrounds(preview);
    expectEmailBackgrounds(sendHtml);
    expect(text.length).toBeGreaterThan(0);
  });
});