/** Canonical Excel mapping fields defined by `ColumnField` in the backend. */
export enum ColumnField {
  NAME = "name",
  EMAIL = "email",
  PHONE = "phone",
  RESUME_URL = "resume_url",
}

export interface ColumnFieldMeta {
  field: ColumnField;
  label: string;
  required: boolean;
  hint: string;
}

export const COLUMN_FIELD_ORDER: readonly ColumnFieldMeta[] = [
  {
    field: ColumnField.RESUME_URL,
    label: "Resume URL",
    required: true,
    hint: "Public Google Drive file or Google Docs link",
  },
  {
    field: ColumnField.NAME,
    label: "Candidate Name",
    required: false,
    hint: "Used in dashboard display and stripped before LLM scoring",
  },
  {
    field: ColumnField.EMAIL,
    label: "Email Address",
    required: false,
    hint: "Validates ContactRule alongside CV email/phone",
  },
  {
    field: ColumnField.PHONE,
    label: "Phone Number",
    required: false,
    hint: "Validates ContactRule alongside CV email/phone",
  },
] as const;
