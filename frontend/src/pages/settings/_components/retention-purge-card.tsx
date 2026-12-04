import { ShieldAlert, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { formatTimestamp } from "@/common/format-date";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
import { extractApiError } from "@/config/axios";
import {
  type RetentionPurgeResult,
  usePurgeRetentionMutation,
} from "@/features/retention/purge-retention/use-purge-retention";

/** Privacy retention control allowing manual cleanup of expired jobs and workbooks. */
export function RetentionPurgeCard() {
  const purgeMutation = usePurgeRetentionMutation();

  const [retentionDays, setRetentionDays] = useState("90");
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [lastPurge, setLastPurge] = useState<RetentionPurgeResult | null>(null);

  const parsedDays = Number(retentionDays);
  const validDays = Number.isInteger(parsedDays) && parsedDays >= 1;

  const handleConfirmPurge = async () => {
    if (!validDays) {
      return;
    }
    try {
      const result = await purgeMutation.mutateAsync(parsedDays);
      setLastPurge(result);
      setConfirmOpen(false);
      toast.success(`Retention purge removed ${result.deletedJobsCount} expired job(s)`);
    } catch (err) {
      toast.error(extractApiError(err).message);
    }
  };

  return (
    <Card id="retention">
      <CardHeader>
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-amber-500" />
          <CardTitle>Candidate Data Retention & Cleanup</CardTitle>
        </div>
        <CardDescription>
          Purge job templates, candidate records, parsed extracts, override logs, and stored Excel
          workbooks older than the specified retention window.
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-4">
        <div className="flex flex-wrap items-end gap-4">
          <div className="w-48 space-y-1.5">
            <Label htmlFor="retention-days-input">Retention Window (Days)</Label>
            <Input
              id="retention-days-input"
              type="number"
              min={1}
              value={retentionDays}
              onChange={(e) => setRetentionDays(e.target.value)}
            />
          </div>

          <Button
            variant="destructive"
            disabled={!validDays || purgeMutation.isPending}
            onClick={() => setConfirmOpen(true)}
          >
            <Trash2 className="h-3.5 w-3.5" />
            Purge Expired Data
          </Button>
        </div>

        {lastPurge ? (
          <div className="rounded-lg border border-border bg-secondary/40 px-3.5 py-2.5 font-mono text-xs text-muted-foreground">
            Last purge deleted{" "}
            <span className="font-semibold text-foreground">{lastPurge.deletedJobsCount}</span>{" "}
            job(s) created before {formatTimestamp(lastPurge.cutoff)}.
          </div>
        ) : null}
      </CardContent>

      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Confirm Retention Purge</DialogTitle>
            <DialogDescription>
              This will permanently delete all jobs, candidate records, screening results, and
              source Excel workbooks older than{" "}
              <span className="font-mono font-semibold text-foreground">{parsedDays}</span> days.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              disabled={purgeMutation.isPending}
              onClick={() => void handleConfirmPurge()}
            >
              {purgeMutation.isPending ? "Purging..." : "Confirm Purge"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
