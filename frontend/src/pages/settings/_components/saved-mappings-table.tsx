import { Bookmark } from "lucide-react";
import { formatShortHash } from "@/common/format-date";
import { EmptyState } from "@/components/empty-state/empty-state";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { extractApiError } from "@/config/axios";
import { useListColumnMappingsQuery } from "@/features/column-mappings/list-column-mappings/use-list-column-mappings";

/** Settings table listing remembered Excel column mapping templates by layout hash. */
export function SavedMappingsTable() {
  const mappingsQuery = useListColumnMappingsQuery();

  return (
    <Card>
      <CardHeader>
        <CardTitle>Saved Excel Column Mapping Templates</CardTitle>
        <CardDescription>
          When HR confirms a column mapping on import, future sheets with the same normalized header
          layout reuse it automatically.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {mappingsQuery.isLoading ? (
          <div className="h-28 animate-pulse rounded-lg border border-border bg-secondary/40" />
        ) : mappingsQuery.isError ? (
          <EmptyState
            icon={Bookmark}
            title="Could not load saved mappings"
            description={extractApiError(mappingsQuery.error).message}
          />
        ) : (mappingsQuery.data?.length ?? 0) === 0 ? (
          <EmptyState
            icon={Bookmark}
            title="No saved column mappings yet"
            description="Upload a campus Excel sheet inside any job opening and keep 'Save this mapping' checked."
          />
        ) : (
          <div className="overflow-x-auto rounded-lg border border-border">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-secondary/50 text-muted-foreground">
                  <th className="px-4 py-2.5 font-medium">Template Name</th>
                  <th className="px-4 py-2.5 font-medium">Sheet</th>
                  <th className="px-4 py-2.5 font-medium">Header Row</th>
                  <th className="px-4 py-2.5 font-medium">Field Mappings</th>
                  <th className="px-4 py-2.5 font-medium">Layout Hash</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/70">
                {mappingsQuery.data?.map((tpl) => (
                  <tr key={tpl.id} className="hover:bg-accent/40">
                    <td className="px-4 py-3 font-medium text-foreground">
                      {tpl.name ?? "Unnamed Layout"}
                    </td>
                    <td className="px-4 py-3 font-mono text-muted-foreground">
                      {tpl.sheetName ?? "—"}
                    </td>
                    <td className="px-4 py-3 font-mono text-foreground tabular-nums">
                      #{tpl.headerRowIndex}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1.5">
                        {Object.entries(tpl.mapping).map(([field, header]) => (
                          <Badge key={field} variant="default" className="font-mono text-[11px]">
                            {field} → {header}
                          </Badge>
                        ))}
                      </div>
                    </td>
                    <td
                      className="px-4 py-3 font-mono text-[11px] text-muted-foreground"
                      title={tpl.layoutSignature}
                    >
                      {formatShortHash(tpl.layoutSignature)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
