import { Menu, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import * as React from "react";
import { useNavigate } from "react-router-dom";

import { NotificationMenu, ProfileMenu } from "@/components/shared/Menus";
import { SearchBar } from "@/components/shared/SearchBar";
import { Button } from "@/components/ui/button";
import { ThemeToggle } from "@/lib/theme";

interface HeaderProps {
  title: string;
  mode: "student" | "tpo" | "admin";
  sidebarHidden?: boolean;
  onToggleSidebar?: () => void;
  onOpenMobileMenu: () => void;
}

export function Header({
  title,
  mode,
  sidebarHidden = false,
  onToggleSidebar,
  onOpenMobileMenu,
}: HeaderProps) {
  const [searchValue, setSearchValue] = React.useState("");
  const navigate = useNavigate();

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = searchValue.trim();
    if (mode === "tpo") {
      navigate(trimmed ? `/jobs?q=${encodeURIComponent(trimmed)}` : "/jobs");
      return;
    }
    if (!trimmed) {
      navigate("/careers");
      return;
    }
    navigate(`/careers?q=${encodeURIComponent(trimmed)}`);
  };

  return (
    <header className="glass-nav sticky top-0 z-30 flex h-14 shrink-0 items-center justify-between gap-2 border-b border-border/70 px-3 min-[360px]:px-4 sm:h-16 sm:gap-3 sm:px-6">
      <div className="flex min-w-0 items-center gap-2 sm:gap-2.5">
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="lg:hidden"
          aria-label="Open navigation menu"
          onClick={onOpenMobileMenu}
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </Button>

        {onToggleSidebar ? (
          <Button
            type="button"
            variant={sidebarHidden ? "outline" : "ghost"}
            size="icon"
            className="hidden h-9 w-9 shrink-0 rounded-xl border-border/70 lg:inline-flex"
            aria-label={sidebarHidden ? "Show navigation sidebar" : "Hide navigation sidebar"}
            aria-expanded={!sidebarHidden}
            title={sidebarHidden ? "Show sidebar (Ctrl+B)" : "Hide sidebar (Ctrl+B)"}
            onClick={onToggleSidebar}
          >
            {sidebarHidden ? (
              <PanelLeftOpen className="h-4 w-4 text-primary" aria-hidden="true" />
            ) : (
              <PanelLeftClose className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
            )}
          </Button>
        ) : null}

        <h1 className="truncate font-display text-base font-bold text-foreground min-[360px]:text-lg sm:text-xl">
          {title}
        </h1>
      </div>

      <form onSubmit={handleSearchSubmit} className="hidden max-w-sm flex-1 md:block">
        <SearchBar
          value={searchValue}
          onChange={setSearchValue}
          placeholder={
            mode === "tpo"
              ? "Search published drives or jobs..."
              : "Jump to career (e.g., Data Analyst)..."
          }
          ariaLabel={mode === "tpo" ? "Search jobs" : "Search careers"}
        />
      </form>

      <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
        <ThemeToggle />
        <NotificationMenu />
        <ProfileMenu mode={mode} />
      </div>
    </header>
  );
}
