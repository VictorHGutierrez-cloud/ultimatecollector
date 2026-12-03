export type FieldKind = "entry" | "textbox" | "choice";

export type Field = {
  key: string;
  label: string;
  kind: FieldKind;
  required: boolean;
  placeholder?: string;
  help?: string;
  step: string;
  choices?: string[];
  choice_labels?: Record<string, string>;
};

export type Step = {
  id: string;
  title: string;
  blurb: string;
};

export type ClientRow = {
  id: string;
  name: string;
  has_briefing: boolean;
};

export type Schema = {
  fields: Field[];
  steps: Step[];
  empty_answers: Record<string, string>;
};

export type SaveResult = {
  ok: boolean;
  client_id?: string;
  saved_at?: string;
  json_path?: string;
  md_path?: string;
  cursor_prompt?: string;
  error?: string;
};
