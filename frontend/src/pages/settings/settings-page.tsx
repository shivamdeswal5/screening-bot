import { AppShell } from "@/components/app-shell/app-shell";
import { SmoothEntrance } from "@/components/motion-primitives/motion-primitives";
import { RetentionPurgeCard } from "./_components/retention-purge-card";
import { SavedMappingsTable } from "./_components/saved-mappings-table";

/** Workspace settings screen hosting saved column layouts and retention controls. */
export function SettingsPage() {
  return (
    <AppShell
      breadcrumb={<span className="font-semibold text-foreground">Workspace Settings</span>}
    >
      <SmoothEntrance className="mx-auto max-w-5xl space-y-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Column Layouts & Data Retention
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Review remembered campus Excel mappings and manage privacy retention cleanups.
          </p>
        </div>

        <SavedMappingsTable />
        <RetentionPurgeCard />
      </SmoothEntrance>
    </AppShell>
  );
}
