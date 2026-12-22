import { apiBase as apiUrl } from "./apiBase";
import { authHeader } from "./auth";

export type TemplateStatus = "draft" | "published";

export type VariableType = "string" | "number" | "date";

export type TemplateVariable = {
  name: string;
  type: VariableType;
  fallback: string;
};

export type ConsoleTemplate = {
  id: string;
  name: string;
  alias: string;
  subject: string;
  html: string;
  /** React Email TSX edited in code mode. */
  reactSource: string;
  text: string;
  fromName: string;
  fromEmail: string;
  replyTo: string;
  previewText: string;
  status: TemplateStatus;
  publishedVersion: number | null;
  latestVersion: number | null;
  hasUnpublishedChanges: boolean;
  variables: TemplateVariable[];
  /** TipTap document. Null until the visual editor saves one. */
  document: object | null;
  updatedAt: string;
};

const VARIABLE = /\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}/g;

const EMPTY_META = {
  fromName: "",
  fromEmail: "",
  replyTo: "",
  previewText: "",
  status: "draft" as const,
  publishedVersion: null,
  latestVersion: null,
  hasUnpublishedChanges: false,
  variables: [] as TemplateVariable[],
  document: null,
  reactSource: "",
};

export function slugAlias(name: string): string {
  return name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

export function extractVariables(
  template: Pick<ConsoleTemplate, "subject" | "html" | "text" | "reactSource">,
): string[] {
  const found = new Set<string>();
  for (const source of [template.subject, template.html, template.text, template.reactSource]) {
    for (const match of source.matchAll(VARIABLE)) {
      found.add(match[1]!);
    }
  }
  return [...found].sort();
}

export function createTemplate(name: string, alias: string): ConsoleTemplate {
  const label = name.trim();
  return {
    id: crypto.randomUUID(),
    name: label,
    alias: slugAlias(alias || label),
    subject: "",
    html: "",
    text: "",
    ...EMPTY_META,
    updatedAt: new Date().toISOString(),
  };
}

function normalizeVariables(value: unknown): TemplateVariable[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item) => {
    if (!item || typeof item !== "object") return [];
    const record = item as Partial<TemplateVariable>;
    if (typeof record.name !== "string" || !/^[a-zA-Z_][a-zA-Z0-9_]*$/.test(record.name)) {
      return [];
    }
    const type: VariableType =
      record.type === "number" || record.type === "date" ? record.type : "string";
    return [
      {
        name: record.name,
        type,
        fallback: typeof record.fallback === "string" ? record.fallback : "",
      },
    ];
  });
}

type TemplatePayload = {
  id: string;
  name: string;
  alias: string;
  subject: string;
  html: string;
  react_source: string;
  text: string;
  from_name: string;
  from_email: string;
  reply_to: string;
  preview_text: string;
  status: TemplateStatus;
  published_version?: number | null;
  latest_version?: number | null;
  has_unpublished_changes?: boolean;
  variables: TemplateVariable[];
  document: object | null;
  updated_at: string;
};

async function readError(response: Response, fallback: string): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail.trim()) return body.detail;
    if (Array.isArray(body.detail)) {
      const messages = body.detail.flatMap((item) => {
        if (!item || typeof item !== "object") return [];
        const record = item as { loc?: unknown; msg?: unknown };
        if (typeof record.msg !== "string" || !record.msg.trim()) return [];
        const field = Array.isArray(record.loc)
          ? record.loc.filter((part) => part !== "body").join(".")
          : "";
        return [field ? `${field}: ${record.msg}` : record.msg];
      });
      if (messages.length > 0) return messages.join(" ");
    }
  } catch {
    /* réponse non JSON */
  }
  return `${fallback} (HTTP ${response.status})`;
}

function fromPayload(row: TemplatePayload): ConsoleTemplate {
  return normalize({
    id: row.id,
    name: row.name,
    alias: row.alias,
    subject: row.subject,
    html: row.html,
    reactSource: row.react_source ?? "",
    text: row.text,
    fromName: row.from_name,
    fromEmail: row.from_email,
    replyTo: row.reply_to,
    previewText: row.preview_text,
    status: row.status,
    publishedVersion: row.published_version ?? null,
    latestVersion: row.latest_version ?? null,
    hasUnpublishedChanges: Boolean(row.has_unpublished_changes),
    variables: row.variables,
    document: row.document,
    updatedAt: row.updated_at,
  });
}

function toPayload(template: ConsoleTemplate) {
  return {
    name: template.name.trim() || "Untitled Template",
    alias: template.alias,
    subject: template.subject,
    html: template.html,
    react_source: template.reactSource,
    text: template.text,
    from_name: template.fromName,
    from_email: template.fromEmail,
    reply_to: template.replyTo,
    preview_text: template.previewText,
    status: template.status,
    variables: template.variables,
    document: template.document,
  };
}

async function templateRequest(path: string, init: RequestInit): Promise<Response> {
  const baseUrl = apiUrl();
  const headers = new Headers(init.headers);
  new Headers(authHeader()).forEach((value, key) => headers.set(key, value));
  if (init.body) headers.set("Content-Type", "application/json");
  return fetch(`${baseUrl}/api/v1/templates${path}`, { ...init, headers });
}

export async function fetchTemplates(): Promise<ConsoleTemplate[]> {
  const response = await templateRequest("", { method: "GET" });
  if (!response.ok) throw new Error(await readError(response, "Could not load templates."));
  return ((await response.json()) as TemplatePayload[]).map(fromPayload);
}

export async function fetchTemplate(id: string): Promise<ConsoleTemplate | null> {
  const response = await templateRequest(`/${id}`, { method: "GET" });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(await readError(response, "Could not load this template."));
  return fromPayload((await response.json()) as TemplatePayload);
}

export async function createRemoteTemplate(template: ConsoleTemplate): Promise<ConsoleTemplate> {
  const response = await templateRequest("", {
    method: "POST",
    body: JSON.stringify(toPayload(template)),
  });
  if (!response.ok) throw new Error(await readError(response, "Could not create this template."));
  return fromPayload((await response.json()) as TemplatePayload);
}

export async function updateRemoteTemplate(template: ConsoleTemplate): Promise<ConsoleTemplate> {
  const response = await templateRequest(`/${template.id}`, {
    method: "PUT",
    body: JSON.stringify(toPayload(template)),
  });
  if (!response.ok) throw new Error(await readError(response, "Could not save this template."));
  return fromPayload((await response.json()) as TemplatePayload);
}

export async function deleteRemoteTemplate(id: string): Promise<void> {
  const response = await templateRequest(`/${id}`, { method: "DELETE" });
  if (!response.ok && response.status !== 204) {
    throw new Error(await readError(response, "Could not delete this template."));
  }
}

function normalize(template: ConsoleTemplate): ConsoleTemplate {
  return {
    ...EMPTY_META,
    ...template,
    fromName: template.fromName || EMPTY_META.fromName,
    fromEmail: template.fromEmail || EMPTY_META.fromEmail,
    replyTo: template.replyTo ?? "",
    previewText: template.previewText ?? "",
    status: template.status === "published" ? "published" : "draft",
    publishedVersion:
      typeof template.publishedVersion === "number" ? template.publishedVersion : null,
    latestVersion:
      typeof template.latestVersion === "number" ? template.latestVersion : null,
    hasUnpublishedChanges: Boolean(template.hasUnpublishedChanges),
    variables: normalizeVariables(template.variables),
    document:
      template.document && typeof template.document === "object"
        ? template.document
        : null,
    reactSource: typeof template.reactSource === "string" ? template.reactSource : "",
  };
}


export type TemplateVersion = {
  id: string;
  templateId: string;
  version: number;
  name: string;
  alias: string;
  subject: string;
  variables: TemplateVariable[];
  isPublished: boolean;
  createdAt: string;
};

type TemplateVersionPayload = {
  id: string;
  template_id: string;
  version: number;
  name: string;
  alias: string;
  subject: string;
  variables: TemplateVariable[];
  is_published: boolean;
  created_at: string;
};

export async function fetchTemplateVersions(id: string): Promise<TemplateVersion[]> {
  const response = await templateRequest(`/${id}/versions`, { method: "GET" });
  if (!response.ok) throw new Error(await readError(response, "Could not load versions."));
  return ((await response.json()) as TemplateVersionPayload[]).map((row) => ({
    id: row.id,
    templateId: row.template_id,
    version: row.version,
    name: row.name,
    alias: row.alias,
    subject: row.subject,
    variables: normalizeVariables(row.variables),
    isPublished: Boolean(row.is_published),
    createdAt: row.created_at,
  }));
}

export async function rollbackTemplate(id: string, version: number): Promise<ConsoleTemplate> {
  const response = await templateRequest(`/${id}/versions/${version}/rollback`, {
    method: "POST",
  });
  if (!response.ok) throw new Error(await readError(response, "Could not roll back this template."));
  return fromPayload((await response.json()) as TemplatePayload);
}

export async function unpublishTemplate(id: string): Promise<ConsoleTemplate> {
  const response = await templateRequest(`/${id}/unpublish`, { method: "POST" });
  if (!response.ok) throw new Error(await readError(response, "Could not unpublish this template."));
  return fromPayload((await response.json()) as TemplatePayload);
}

export type TemplateTestResult = {
  messageId: string;
  status: string;
  template: string | null;
  templateVersion: number | null;
  idempotentReplay: boolean;
};

export async function sendTemplateTest(
  id: string,
  input: {
    to: string;
    variables: Record<string, string | number>;
    source: "draft" | "published";
    version?: number;
    idempotencyKey: string;
  },
): Promise<TemplateTestResult> {
  const response = await templateRequest(`/${id}/test-send`, {
    method: "POST",
    body: JSON.stringify({
      to: input.to,
      variables: input.variables,
      source: input.source,
      version: input.version,
      idempotency_key: input.idempotencyKey,
    }),
  });
  if (!response.ok) throw new Error(await readError(response, "Could not send this test."));
  const row = (await response.json()) as {
    message_id: string;
    status: string;
    template?: string | null;
    template_version?: number | null;
    idempotent_replay?: boolean;
  };
  return {
    messageId: row.message_id,
    status: row.status,
    template: row.template ?? null,
    templateVersion: row.template_version ?? null,
    idempotentReplay: Boolean(row.idempotent_replay),
  };
}
