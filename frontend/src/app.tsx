import { QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "framer-motion";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Toaster } from "sonner";
import { queryClient } from "@/config/query-client";
import { JobWorkbenchPage } from "@/pages/job-workbench/job-workbench-page";
import { JobsPage } from "@/pages/jobs/jobs-page";
import { SettingsPage } from "@/pages/settings/settings-page";

/** Root application providers and client routes. */
export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <MotionConfig reducedMotion="user">
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<JobsPage />} />
            <Route path="/jobs/:jobId" element={<JobWorkbenchPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
        <Toaster
          position="bottom-right"
          toastOptions={{
            className: "!border !border-border !bg-card !text-foreground !text-xs",
          }}
        />
      </MotionConfig>
    </QueryClientProvider>
  );
}
