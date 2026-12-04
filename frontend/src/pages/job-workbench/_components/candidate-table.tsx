import {
  type ColumnDef,
  type SortingState,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
} from "@tanstack/react-table";
import { ArrowUpDown, ChevronRight, ExternalLink } from "lucide-react";
import { useMemo, useState } from "react";
import { cn } from "@/common/cn";
import { ScoreMeter } from "@/components/score-meter/score-meter";
import { StatusBadge } from "@/components/status-badge/status-badge";
import { Badge } from "@/components/ui/badge";
import type { CandidateResult } from "@/features/candidates/candidates.type";

export interface CandidateTableProps {
  results: CandidateResult[];
  selectedCandidateId: string | null;
  onSelectCandidate: (candidate: CandidateResult) => void;
}

/** High-density sortable candidate results grid built with `@tanstack/react-table`. */
export function CandidateTable({
  results,
  selectedCandidateId,
  onSelectCandidate,
}: CandidateTableProps) {
  const [sorting, setSorting] = useState<SortingState>([]);

  const columns = useMemo<ColumnDef<CandidateResult>[]>(
    () => [
      {
        accessorKey: "excelRowNumber",
        header: ({ column }) => (
          <button
            type="button"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
            className="inline-flex items-center gap-1 font-medium hover:text-foreground cursor-pointer"
          >
            Row
            <ArrowUpDown className="h-3 w-3" />
          </button>
        ),
        cell: ({ row }) => (
          <span className="font-mono text-xs text-muted-foreground tabular-nums">
            #{String(row.original.excelRowNumber).padStart(2, "0")}
          </span>
        ),
      },
      {
        id: "candidate",
        accessorFn: (row) => row.name ?? row.email ?? row.resumeUrl,
        header: "Candidate",
        cell: ({ row }) => {
          const item = row.original;
          return (
            <div className="min-w-[180px] space-y-0.5">
              <div className="font-medium text-foreground">{item.name ?? "Unnamed Candidate"}</div>
              <div className="flex flex-wrap items-center gap-1.5 font-mono text-[11px] text-muted-foreground">
                {item.email ? <span>{item.email}</span> : null}
                {item.email && item.phone ? <span>·</span> : null}
                {item.phone ? <span>{item.phone}</span> : null}
                {item.resumeUrl ? (
                  <>
                    {(item.email || item.phone) && <span>·</span>}
                    <a
                      href={item.resumeUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      className="inline-flex items-center gap-1 text-blue-500 hover:underline"
                    >
                      Resume
                      <ExternalLink className="h-2.5 w-2.5" />
                    </a>
                  </>
                ) : null}
              </div>
            </div>
          );
        },
      },
      {
        accessorKey: "status",
        header: "Status",
        cell: ({ row }) => <StatusBadge status={row.original.status} />,
      },
      {
        accessorKey: "score",
        header: ({ column }) => (
          <button
            type="button"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
            className="inline-flex items-center gap-1 font-medium hover:text-foreground cursor-pointer"
          >
            Score
            <ArrowUpDown className="h-3 w-3" />
          </button>
        ),
        cell: ({ row }) => <ScoreMeter score={row.original.score} className="w-32" />,
      },
      {
        id: "missingSkills",
        header: "Missing Skills",
        cell: ({ row }) => {
          const skills = row.original.missingSkills;
          if (skills.length === 0) {
            return <span className="font-mono text-xs text-muted-foreground">—</span>;
          }
          return (
            <div className="flex flex-wrap gap-1 max-w-[200px]">
              {skills.slice(0, 2).map((skill) => (
                <Badge key={skill} variant="rose" className="font-mono text-[11px]">
                  {skill}
                </Badge>
              ))}
              {skills.length > 2 ? (
                <Badge variant="muted" className="font-mono text-[11px]">
                  +{skills.length - 2}
                </Badge>
              ) : null}
            </div>
          );
        },
      },
      {
        id: "reason",
        header: "Reason / Failed Rule",
        cell: ({ row }) => {
          const item = row.original;
          if (item.failedRule && !item.reason) {
            return (
              <span className="font-mono text-xs text-rose-500">Failed: {item.failedRule}</span>
            );
          }
          return (
            <div className="max-w-[260px] space-y-0.5">
              {item.failedRule ? (
                <div className="font-mono text-[11px] text-rose-500">{item.failedRule}</div>
              ) : null}
              <p className="truncate text-xs text-muted-foreground">
                {item.reason ?? "Awaiting screening worker"}
              </p>
            </div>
          );
        },
      },
      {
        id: "action",
        header: "",
        cell: ({ row }) => {
          const selected = row.original.candidateId === selectedCandidateId;
          return (
            <div className="flex justify-end">
              <ChevronRight
                className={cn(
                  "h-4 w-4 transition-transform",
                  selected ? "translate-x-0.5 text-blue-500" : "text-muted-foreground"
                )}
              />
            </div>
          );
        },
      },
    ],
    [selectedCandidateId]
  );

  const table = useReactTable({
    data: results,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left">
        <thead>
          {table.getHeaderGroups().map((headerGroup) => (
            <tr
              key={headerGroup.id}
              className="border-b border-border bg-surface-elevated/40 text-xs font-medium text-muted-foreground"
            >
              {headerGroup.headers.map((header) => (
                <th key={header.id} className="px-4 py-2.5 font-medium">
                  {header.isPlaceholder
                    ? null
                    : flexRender(header.column.columnDef.header, header.getContext())}
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody className="divide-y divide-border/70 text-[13px]">
          {table.getRowModel().rows.map((row) => {
            const isSelected = row.original.candidateId === selectedCandidateId;
            return (
              <tr
                key={row.original.candidateId}
                onClick={() => onSelectCandidate(row.original)}
                className={cn(
                  "cursor-pointer transition-colors",
                  isSelected ? "border-l-2 border-l-blue-500 bg-blue-500/8" : "hover:bg-accent/50"
                )}
              >
                {row.getVisibleCells().map((cell) => (
                  <td key={cell.id} className="px-4 py-3 align-middle">
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
