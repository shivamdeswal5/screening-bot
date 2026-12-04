import { CheckCircle2, FileSpreadsheet, Sparkles, Upload } from "lucide-react";
import { type ChangeEvent, useEffect, useState } from "react";
import { toast } from "sonner";
import { COLUMN_FIELD_ORDER, ColumnField } from "@/common/column-field.enum";
import { formatShortHash } from "@/common/format-date";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { extractApiError } from "@/config/axios";
import { useImportCandidatesMutation } from "@/features/jobs/import-candidates/use-import-candidates";
import type { MappingPreview } from "@/features/jobs/jobs.type";
import { usePreviewMappingMutation } from "@/features/jobs/preview-mapping/use-preview-mapping";

const UNMAPPED_SENTINEL = "__unmapped__";

export interface ImportMappingModalProps {
  open: boolean;
  jobId: string;
  jobTitle: string;
  onClose: () => void;
  onImported: (importedCount: number) => void;
}

/** Two-step Excel upload, sheet switching, and column-mapping confirmation modal. */
export function ImportMappingModal({
  open,
  jobId,
  jobTitle,
  onClose,
  onImported,
}: ImportMappingModalProps) {
  const previewMutation = usePreviewMappingMutation();
  const importMutation = useImportCandidatesMutation();

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<MappingPreview | null>(null);
  const [mapping, setMapping] = useState<Partial<Record<ColumnField, string>>>({});
  const [saveMapping, setSaveMapping] = useState(true);
  const [mappingName, setMappingName] = useState("");

  useEffect(() => {
    if (!open) {
      setSelectedFile(null);
      setPreview(null);
      setMapping({});
      setSaveMapping(true);
      setMappingName("");
    }
  }, [open]);

  const runPreview = async (file: File, sheetName?: string) => {
    try {
      const result = await previewMutation.mutateAsync({
        jobId,
        file,
        sheetName,
      });
      setPreview(result);
      setMapping({ ...result.suggestedMapping });
      if (result.savedMappingName && !mappingName) {
        setMappingName(result.savedMappingName);
      }
    } catch (err) {
      toast.error(extractApiError(err).message);
    }
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    setSelectedFile(file);
    void runPreview(file);
  };

  const handleSheetChange = (nextSheet: string) => {
    if (!selectedFile) {
      return;
    }
    void runPreview(selectedFile, nextSheet);
  };

  const updateFieldMapping = (field: ColumnField, header: string) => {
    setMapping((prev) => {
      const next = { ...prev };
      if (header === UNMAPPED_SENTINEL) {
        delete next[field];
      } else {
        next[field] = header;
      }
      return next;
    });
  };

  const resumeUrlMapped = Boolean(mapping[ColumnField.RESUME_URL]);

  const handleConfirmImport = async () => {
    if (!selectedFile || !preview || !resumeUrlMapped) {
      return;
    }
    try {
      const result = await importMutation.mutateAsync({
        jobId,
        file: selectedFile,
        sheetName: preview.selectedSheet,
        headerRowIndex: preview.headerRowIndex,
        confirmedMapping: mapping,
        saveMapping,
        mappingName: saveMapping ? mappingName : undefined,
      });
      toast.success(`Imported ${result.importedCount} candidates`);
      onImported(result.importedCount);
      onClose();
    } catch (err) {
      toast.error(extractApiError(err).message);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(isOpen) => {
        if (!isOpen) onClose();
      }}
    >
      <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Import Candidates from Excel · {jobTitle}</DialogTitle>
          <DialogDescription>
            Auto-detects shifted headers, preserves original columns, and saves column layouts for
            future drives.
          </DialogDescription>
        </DialogHeader>

        {!preview ? (
          <div className="space-y-4 py-2">
            <label
              htmlFor="excel-upload-input"
              className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-border bg-secondary/40 px-6 py-12 text-center transition-colors hover:border-blue-500/60 hover:bg-secondary/70"
            >
              <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-lg border border-border bg-card">
                <Upload className="h-5 w-5 text-blue-500" />
              </div>
              <span className="text-sm font-medium text-foreground">
                {previewMutation.isPending
                  ? "Inspecting workbook headers..."
                  : "Choose a campus .xlsx workbook"}
              </span>
              <span className="mt-1 text-xs text-muted-foreground">
                Hyperlink targets and shifted header rows are detected automatically.
              </span>
              <input
                id="excel-upload-input"
                type="file"
                accept=".xlsx"
                className="sr-only"
                onChange={handleFileChange}
                disabled={previewMutation.isPending}
              />
            </label>
          </div>
        ) : (
          <div className="space-y-5">
            {/* Sheet & Auto-detection Metadata Strip */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-secondary/50 px-3.5 py-2.5 text-xs">
              <div className="flex flex-wrap items-center gap-2.5">
                <div className="flex items-center gap-1.5 font-mono text-foreground">
                  <FileSpreadsheet className="h-3.5 w-3.5 text-blue-500" />
                  <span>{selectedFile?.name}</span>
                </div>
                <Badge variant="muted" className="font-mono">
                  Header Row #{preview.headerRowIndex}
                </Badge>
                <Badge variant="muted" className="font-mono">
                  Layout {formatShortHash(preview.layoutSignature)}
                </Badge>
                {preview.savedMappingApplied ? (
                  <Badge variant="emerald">
                    <Sparkles className="h-3 w-3" />
                    Saved mapping applied
                    {preview.savedMappingName ? `: ${preview.savedMappingName}` : ""}
                  </Badge>
                ) : null}
              </div>

              <div className="flex items-center gap-2">
                <span className="text-muted-foreground">Sheet:</span>
                <div className="w-44">
                  <Select
                    value={preview.selectedSheet}
                    onValueChange={handleSheetChange}
                    disabled={previewMutation.isPending}
                  >
                    <SelectTrigger aria-label="Select worksheet">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {preview.sheetNames.map((sheet) => (
                        <SelectItem key={sheet} value={sheet}>
                          {sheet}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </div>

            {/* Two-column Body */}
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <div className="space-y-3 lg:col-span-5">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Confirm Column Mapping
                </h4>
                <div className="space-y-3 rounded-lg border border-border bg-background p-3.5">
                  {COLUMN_FIELD_ORDER.map((meta) => (
                    <div key={meta.field} className="space-y-1">
                      <div className="flex items-center justify-between">
                        <Label>
                          {meta.label}
                          {meta.required ? <span className="ml-1 text-rose-500">*</span> : null}
                        </Label>
                        {mapping[meta.field] ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                        ) : null}
                      </div>
                      <Select
                        value={mapping[meta.field] ?? UNMAPPED_SENTINEL}
                        onValueChange={(val) => updateFieldMapping(meta.field, val)}
                      >
                        <SelectTrigger aria-label={meta.label}>
                          <SelectValue placeholder="Choose Excel column..." />
                        </SelectTrigger>
                        <SelectContent>
                          {!meta.required ? (
                            <SelectItem value={UNMAPPED_SENTINEL}>— Skip / Not mapped —</SelectItem>
                          ) : null}
                          {preview.headers.map((header) => (
                            <SelectItem key={header} value={header}>
                              {header}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                  ))}
                </div>

                {preview.unmappedHeaders.length > 0 ? (
                  <div className="space-y-1.5">
                    <span className="text-[11px] text-muted-foreground">
                      Preserved extra columns ({preview.unmappedHeaders.length}):
                    </span>
                    <div className="flex flex-wrap gap-1">
                      {preview.unmappedHeaders.slice(0, 6).map((h) => (
                        <Badge key={h} variant="muted" className="text-[11px]">
                          {h}
                        </Badge>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>

              <div className="space-y-3 lg:col-span-7">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Sample Rows Preview ({preview.sampleRows.length})
                </h4>
                <div className="overflow-x-auto rounded-lg border border-border bg-background">
                  <table className="w-full border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-border bg-secondary/50 text-muted-foreground">
                        {COLUMN_FIELD_ORDER.filter((m) => mapping[m.field]).map((m) => (
                          <th key={m.field} className="px-3 py-2 font-medium whitespace-nowrap">
                            {m.label}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border/70">
                      {preview.sampleRows.map((sampleRow, idx) => (
                        <tr key={idx}>
                          {COLUMN_FIELD_ORDER.filter((m) => mapping[m.field]).map((m) => {
                            const headerKey = mapping[m.field]!;
                            return (
                              <td
                                key={m.field}
                                className="max-w-[180px] truncate px-3 py-2 font-mono text-[11px] text-foreground"
                                title={sampleRow[headerKey] ?? ""}
                              >
                                {sampleRow[headerKey] || "—"}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* Save Mapping Option */}
                <div className="rounded-lg border border-border bg-secondary/40 p-3.5 space-y-2.5">
                  <div className="flex items-center gap-2">
                    <Checkbox
                      id="save-mapping-checkbox"
                      checked={saveMapping}
                      onCheckedChange={(checked) => setSaveMapping(checked === true)}
                    />
                    <Label htmlFor="save-mapping-checkbox" className="cursor-pointer">
                      Save this mapping for future spreadsheets with this layout
                    </Label>
                  </div>
                  {saveMapping ? (
                    <Input
                      placeholder="Optional layout template name (e.g. Campus Form 2026)"
                      value={mappingName}
                      onChange={(e) => setMappingName(e.target.value)}
                    />
                  ) : null}
                </div>
              </div>
            </div>
          </div>
        )}

        <DialogFooter className="pt-2">
          {preview ? (
            <Button
              variant="ghost"
              onClick={() => {
                setPreview(null);
                setSelectedFile(null);
              }}
            >
              Choose Different File
            </Button>
          ) : null}
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          {preview ? (
            <Button
              disabled={!resumeUrlMapped || importMutation.isPending}
              onClick={() => void handleConfirmImport()}
            >
              {importMutation.isPending ? "Importing..." : "Confirm & Import Candidates"}
            </Button>
          ) : null}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
