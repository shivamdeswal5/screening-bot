import {
  Activity,
  Bookmark,
  Briefcase,
  Command,
  Menu,
  Moon,
  ShieldCheck,
  Sun,
  X,
} from "lucide-react";
import { type ReactNode, useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { cn } from "@/common/cn";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useCheckHealthQuery } from "@/features/health/check-health/use-check-health";
import { useListJobsQuery } from "@/features/jobs/list-jobs/use-list-jobs";
import { useTheme } from "@/hooks/use-theme";

export interface AppShellProps {
  breadcrumb: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}

interface NavItem {
  label: string;
  to: string;
  match: (pathname: string, hash: string) => boolean;
  icon: typeof Briefcase;
}

const NAV_ITEMS: readonly NavItem[] = [
  {
    label: "Jobs Workspace",
    to: "/",
    match: (pathname) => pathname === "/" || pathname.startsWith("/jobs/"),
    icon: Briefcase,
  },
  {
    label: "Saved Mappings",
    to: "/settings",
    match: (pathname, hash) => pathname === "/settings" && hash !== "#retention",
    icon: Bookmark,
  },
  {
    label: "Data Retention",
    to: "/settings#retention",
    match: (pathname, hash) => pathname === "/settings" && hash === "#retention",
    icon: ShieldCheck,
  },
];

/** Persistent architectural shell with 232px navigation rail, top bar, health pill, and ⌘K palette. */
export function AppShell({ breadcrumb, actions, children }: AppShellProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const { theme, toggleTheme } = useTheme();
  const healthQuery = useCheckHealthQuery();
  const jobsQuery = useListJobsQuery();

  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [commandSearch, setCommandSearch] = useState("");

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommandOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const filteredJobs = useMemo(() => {
    const jobs = jobsQuery.data ?? [];
    const q = commandSearch.trim().toLowerCase();
    if (!q) {
      return jobs;
    }
    return jobs.filter((job) => job.title.toLowerCase().includes(q));
  }, [jobsQuery.data, commandSearch]);

  const isHealthy = healthQuery.data?.status === "ok";

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between px-3 py-4">
      <div className="space-y-6">
        <Link
          to="/"
          onClick={() => setMobileNavOpen(false)}
          className="flex items-center gap-2.5 px-2 py-1 group"
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-border bg-secondary inner-sheen">
            <svg
              fill="none"
              height="16"
              viewBox="0 0 16 16"
              width="16"
              xmlns="http://www.w3.org/2000/svg"
              aria-hidden="true"
            >
              <path
                d="M2.5 3.5H13.5L6.5 12.5H13.5"
                className="stroke-blue-500"
                strokeLinecap="square"
                strokeLinejoin="miter"
                strokeWidth="1.8"
              />
              <circle cx="3" cy="12.5" className="fill-emerald-500" r="1.4" />
            </svg>
          </div>
          <div className="min-w-0">
            <div className="text-sm font-semibold tracking-tight text-foreground leading-none">
              Zemonk
            </div>
            <div className="mt-1 truncate font-mono text-[11px] text-muted-foreground">
              Screening Studio
            </div>
          </div>
        </Link>

        <nav aria-label="Primary Navigation" className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const active = item.match(location.pathname, location.hash);
            const Icon = item.icon;
            return (
              <Link
                key={item.to}
                to={item.to}
                onClick={() => setMobileNavOpen(false)}
                className={cn(
                  "flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] font-medium transition-colors",
                  active
                    ? "border-l-2 border-blue-500 bg-accent/80 text-foreground"
                    : "text-muted-foreground hover:bg-secondary hover:text-foreground"
                )}
              >
                <Icon
                  className={cn(
                    "h-4 w-4 shrink-0",
                    active ? "text-blue-500" : "text-muted-foreground"
                  )}
                />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-border/70 pt-3">
        <div className="flex items-center justify-between rounded-lg border border-border bg-background/80 px-2.5 py-2">
          <div className="flex items-center gap-2">
            <Activity
              className={cn("h-3.5 w-3.5", isHealthy ? "text-emerald-500" : "text-amber-500")}
            />
            <span className="text-xs font-medium text-foreground">
              {healthQuery.isLoading
                ? "Checking API…"
                : isHealthy
                  ? "Engine Online"
                  : "API Offline"}
            </span>
          </div>
          <span
            className={cn("h-2 w-2 rounded-full", isHealthy ? "bg-emerald-500" : "bg-amber-500")}
          />
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen w-full bg-surface-canvas text-foreground">
      {/* Desktop Left Rail */}
      <aside className="hidden w-[232px] shrink-0 border-r border-border bg-surface-rail lg:block sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Navigation Drawer */}
      {mobileNavOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70" onClick={() => setMobileNavOpen(false)} />
          <aside className="relative z-10 h-full w-[240px] border-r border-border bg-surface-rail">
            <button
              type="button"
              onClick={() => setMobileNavOpen(false)}
              className="absolute right-3 top-3 rounded-md p-1 text-muted-foreground hover:bg-secondary"
              aria-label="Close navigation"
            >
              <X className="h-4 w-4" />
            </button>
            {sidebarContent}
          </aside>
        </div>
      ) : null}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border bg-background/85 px-4 backdrop-blur-md lg:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <Button
              variant="ghost"
              size="icon"
              className="lg:hidden"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </Button>
            <div className="min-w-0 truncate text-sm font-medium">{breadcrumb}</div>
            <button
              type="button"
              onClick={() => setCommandOpen(true)}
              className="hidden items-center gap-2 rounded-md border border-border bg-card px-2.5 py-1 text-xs text-muted-foreground transition-colors hover:border-zinc-500/50 hover:text-foreground md:flex cursor-pointer"
            >
              <Command className="h-3 w-3" />
              <span>Quick jump</span>
              <kbd className="rounded border border-border bg-secondary px-1.5 py-0.5 font-mono text-[10px]">
                ⌘K
              </kbd>
            </button>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {actions}
            <Button
              variant="ghost"
              size="icon"
              onClick={toggleTheme}
              title={theme === "dark" ? "Switch to Studio Light" : "Switch to Obsidian Dark"}
              aria-label="Toggle color theme"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 lg:px-6">{children}</main>
      </div>

      {/* Quick Jump Palette */}
      <Dialog open={commandOpen} onOpenChange={setCommandOpen}>
        <DialogContent className="max-w-lg p-4">
          <DialogHeader>
            <DialogTitle>Jump to Job Workbench or Page</DialogTitle>
            <DialogDescription>Filter hiring openings or open settings views.</DialogDescription>
          </DialogHeader>
          <Input
            placeholder="Search job title..."
            value={commandSearch}
            onChange={(e) => setCommandSearch(e.target.value)}
            autoFocus
          />
          <div className="max-h-64 space-y-1 overflow-y-auto pt-1">
            {filteredJobs.map((job) => (
              <button
                key={job.id}
                type="button"
                onClick={() => {
                  setCommandOpen(false);
                  setCommandSearch("");
                  void navigate(`/jobs/${job.id}`);
                }}
                className="flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-xs transition-colors hover:bg-accent cursor-pointer"
              >
                <span className="font-medium text-foreground">{job.title}</span>
                <span className="font-mono text-[11px] text-muted-foreground">
                  {job.sourceFilename ?? "No Excel"}
                </span>
              </button>
            ))}
            <button
              type="button"
              onClick={() => {
                setCommandOpen(false);
                void navigate("/settings");
              }}
              className="flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-xs text-muted-foreground transition-colors hover:bg-accent hover:text-foreground cursor-pointer"
            >
              <span>Workspace Settings · Saved Mappings & Retention</span>
              <span className="font-mono text-[11px]">/settings</span>
            </button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
