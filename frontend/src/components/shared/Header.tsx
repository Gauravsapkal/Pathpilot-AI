import { Menu } from "lucide-react";
import * as React from "react";
import { useNavigate } from "react-router-dom";

import { NotificationMenu, ProfileMenu } from "@/components/shared/Menus";
import { SearchBar } from "@/components/shared/SearchBar";
import { Button } from "@/components/ui/button";
import { ThemeToggle } from "@/lib/theme";

interface HeaderProps {
  title: string;
  mode: "student" | "tpo" | "admin";
  onOpenMobileMenu: () => void;
}

export function Header({ title, mode, onOpenMobileMenu }: HeaderProps) {
  const [searchValue, setSearchValue] = React.useState("");
  const navigate = useNavigate();

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = searchValue.trim();
    if (!trimmed) {
      navigate("/careers");
      return;
    }
    navigate(`/careers?q=${encodeURIComponent(trimmed)}`);
  };

  return (
    <header className="glass-nav sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-border/70 px-4 sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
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
        <h1 className="truncate font-display text-lg font-bold text-foreground sm:text-xl">
          {title}
        </h1>
      </div>

      <form onSubmit={handleSearchSubmit} className="hidden max-w-sm flex-1 md:block">
        <SearchBar
          value={searchValue}
          onChange={setSearchValue}
          placeholder="Jump to career (e.g., Data Analyst)..."
          ariaLabel="Search careers"
        />
      </form>

      <div className="flex items-center gap-2">
        <ThemeToggle />
        <NotificationMenu />
        <ProfileMenu mode={mode} />
      </div>
    </header>
  );
}
