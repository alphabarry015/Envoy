import * as Email from "@react-email/components";
import { render } from "@react-email/render";
import React from "react";
import { transform } from "sucrase";

import type { ConsoleTemplate } from "./templates";

export const DEFAULT_REACT_EMAIL_SOURCE = [
  "import {",
  "  Body,",
  "  Container,",
  "  Head,",
  "  Heading,",
  "  Html,",
  "  Preview,",
  "  Text,",
  "} from '@react-email/components';",
  "",
  "export default function EmailTemplate() {",
  "  return (",
  "    <Html>",
  "      <Head />",
  "      <Preview>Preview text</Preview>",
  "      <Body style={{ backgroundColor: '#f6f9fc', fontFamily: 'sans-serif' }}>",
  "        <Container style={{ margin: '0 auto', padding: '24px', maxWidth: '560px' }}>",
  "          <Heading style={{ color: '#111', fontSize: '24px' }}>Hello {'{{name}}'}</Heading>",
  "          <Text style={{ color: '#444', fontSize: '16px', lineHeight: '24px' }}>",
  "            Your transactional message goes here.",
  "          </Text>",
  "        </Container>",
  "      </Body>",
  "    </Html>",
  "  );",
  "}",
  "",
].join("\n");

function escapeForTemplateLiteral(value: string): string {
  return value.replace(/\\/g, "\\\\").replace(/`/g, "\\`").replace(/\$\{/g, "\\${");
}

/** Bridge legacy HTML-only templates into a React Email file the editor can open. */
export function htmlToReactSource(html: string): string {
  const trimmed = html.trim();
  if (!trimmed) return DEFAULT_REACT_EMAIL_SOURCE;
  const bodyMatch = trimmed.match(/<body[^>]*>([\s\S]*)<\/body>/i);
  const inner = (bodyMatch?.[1] ?? trimmed).trim();
  const safeHtml = escapeForTemplateLiteral(inner);
  return [
    "import { Body, Container, Head, Html, Preview, Text } from '@react-email/components';",
    "",
    "export default function EmailTemplate() {",
    "  return (",
    "    <Html>",
    "      <Head />",
    "      <Preview>Preview</Preview>",
    "      <Body style={{ backgroundColor: '#f6f9fc', fontFamily: 'sans-serif' }}>",
    "        <Container style={{ margin: '0 auto', padding: '24px', maxWidth: '560px' }}>",
    `          <div dangerouslySetInnerHTML={{ __html: \`${safeHtml}\` }} />`,
    "        </Container>",
    "      </Body>",
    "    </Html>",
    "  );",
    "}",
    "",
  ].join("\n");
}

export function ensureReactSource(
  template: Pick<ConsoleTemplate, "reactSource" | "html">,
): string {
  const saved = template.reactSource?.trim();
  if (saved) return saved;
  return htmlToReactSource(template.html);
}

function stripModuleSyntax(code: string): string {
  let out = code
    .replace(/^import\s+[\s\S]*?from\s+['"][^'"]+['"];?\s*$/gm, "")
    .replace(/^import\s+['"][^'"]+['"];?\s*$/gm, "")
    .trim();
  out = out.replace(/^export\s+default\s+function\s+\w+/m, "function __EmailTemplate");
  out = out.replace(/^export\s+default\s+async\s+function\b/m, "async function __EmailTemplate");
  out = out.replace(/^export\s+default\s+class\b/m, "class __EmailTemplate");
  out = out.replace(/^export\s+default\s+/m, "const __EmailTemplate = ");
  return out.trim();
}

function injectEmailComponents(code: string): string {
  const used = new Set<string>();
  for (const match of code.matchAll(/React\.createElement\(([A-Z][A-Za-z0-9_]*)/g)) {
    const name = match[1]!;
    if (name in Email) used.add(name);
  }
  if (used.size === 0) return code;
  const decl = [...used].map((name) => `const ${name} = Email.${name};`).join("\n");
  return `${decl}\n${code}`;
}

function loadComponent(source: string): React.ComponentType {
  const { code } = transform(source, {
    transforms: ["typescript", "jsx"],
    jsxRuntime: "classic",
    production: true,
  });
  const body = injectEmailComponents(stripModuleSyntax(code));
  const factory = new Function(
    "React",
    "Email",
    `${body}\n;if (typeof __EmailTemplate !== 'undefined') return __EmailTemplate;`,
  ) as (react: typeof React, email: typeof Email) => React.ComponentType | undefined;
  const Component = factory(React, Email);
  if (typeof Component !== "function") {
    throw new Error("Export a default React Email component.");
  }
  return Component;
}

export async function renderReactEmailSource(
  source: string,
): Promise<{ html: string; text: string }> {
  const Component = loadComponent(source);
  const element = React.createElement(Component);
  const html = await render(element);
  const text = await render(element, { plainText: true });
  return { html, text };
}