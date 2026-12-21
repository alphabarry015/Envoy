import { describe, expect, it } from "vitest";

import { DEFAULT_REACT_EMAIL_SOURCE, renderReactEmailSource } from "./templateReactSource";

describe("renderReactEmailSource", () => {
  it("compiles a default React Email template to HTML", async () => {
    const { html, text } = await renderReactEmailSource(DEFAULT_REACT_EMAIL_SOURCE);
    expect(html.toLowerCase()).toContain("<html");
    expect(html).toContain("{{name}}");
    expect(text.length).toBeGreaterThan(0);
  });
});