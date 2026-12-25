"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { Bell, Boxes, PackageSearch, Building2, Check, ChevronsUpDown, Handshake, FileCheck2, FileText, Gauge, History, LogOut, Map, Menu, Scale, Search, Ship, Smartphone, Upload, UserRound, Users, UsersRound } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Logo } from "@/components/brand/Logo";
import { useAuth } from "@/lib/auth";
import type { IncomingInvitation, MembershipInvitation, OrganizationChoice } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { ROLE_LABELS } from "@/lib/format";
import { cn } from "@/lib/utils";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "./ui/dropdown-menu";
import { SheetContent } from "./ui/dialog";

export const NAV = [
  { group: "Overview", items: [{ href: "/dashboard", label: "Overview", icon: Gauge }] },
  {
    group: "Supply",
    items: [
      { href: "/farmers", label: "Farmers", icon: UsersRound },
      { href: "/farms", label: "Farms & maps", icon: Map },
      { href: "/collections", label: "Harvests & collections", icon: Scale },
      { href: "/import", label: "Import", icon: Upload },
      { href: "/field", label: "Field kit", icon: Smartphone },
    ],
  },
  {
    group: "Export",
    items: [
      { href: "/batches", label: "Batches", icon: Boxes },
      { href: "/shipments", label: "Shipments", icon: Ship },
      { href: "/documents", label: "Documents", icon: FileText },
      { href: "/statements", label: "Due diligence statements", icon: FileCheck2 },
    ],
  },
  { group: "Buying", items: [{ href: "/buying", label: "Shared with you", icon: PackageSearch }] },
  {
    group: "Organisation",
    items: [
      { href: "/connections", label: "Buyers & suppliers", icon: Handshake },
      { href: "/team", label: "Team", icon: Users },
      { href: "/activity", label: "Activity", icon: History },
    ],
  },
];

function initials(name?: string | null) {
  return (name || "?")
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");
}

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav className="space-y-5">
      {NAV.map((g) => (
        <div key={g.group}>
          <p className="mb-1 px-3 text-xs text-sidebar-muted">{g.group}</p>
          <div className="space-y-0.5">
            {g.items.map(({ href, label, icon: Icon }) => {
              const active = pathname === href || pathname.startsWith(href + "/");
              return (
                <Link
                  key={href}
                  href={href}
                  onClick={onNavigate}
                  className={cn(
                    "group relative flex items-center gap-3 rounded-md px-3 py-1.5 text-sm transition-colors",
                    active ? "bg-sidebar-accent font-medium text-foreground" : "text-sidebar-foreground/75 hover:bg-sidebar-accent/70 hover:text-foreground",
                  )}
                >
                  {active && <span className="absolute inset-y-1.5 left-0 w-0.5 rounded-full bg-primary" />}
                  <Icon className={cn("h-4 w-4 flex-none", active ? "text-primary" : "text-sidebar-muted group-hover:text-sidebar-foreground")} />
                  {label}
                </Link>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );
}

function Brand() {
  return (
    <Link href="/dashboard" className="block px-2">
      <Logo size={28} sub="Farm to export traceability" />
    </Link>
  );
}

function UserMenu() {
  const { user, organization, logout, switchOrganization } = useAuth();
  const { data: orgs } = useApi<OrganizationChoice[]>(user ? "/api/v1/auth/organizations" : null);
  const [switching, setSwitching] = useState<string | null>(null);
  const [switchError, setSwitchError] = useState<string | null>(null);
  const others = (orgs ?? []).filter((o) => !o.is_current);
  const { data: teamInvites } = useApi<MembershipInvitation[]>(user ? "/api/v1/auth/invitations" : null);
  const { data: linkInvites } = useApi<IncomingInvitation[]>(user ? "/api/v1/relationships/incoming" : null);
  const waiting = (teamInvites?.length ?? 0) + (linkInvites?.length ?? 0);

  async function choose(o: OrganizationChoice) {
    setSwitching(o.id);
    setSwitchError(null);
    try {
      await switchOrganization(o.id);
    } catch (e) {
      setSwitchError(e instanceof Error ? e.message : "Couldn't switch organisation. Try again.");
      setSwitching(null);
    }
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger className="flex w-full items-center gap-3 rounded-lg border border-sidebar-border p-2 text-left transition hover:bg-sidebar-accent focus:outline-none focus-visible:ring-2 focus-visible:ring-ring">
        <span className="flex h-8 w-8 flex-none items-center justify-center rounded-md bg-secondary text-xs font-semibold text-foreground">{initials(user?.name)}</span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-medium text-foreground">{organization?.name}</span>
          <span className="block truncate text-xs text-sidebar-muted">{user?.name}</span>
        </span>
        <ChevronsUpDown className="h-4 w-4 text-sidebar-muted" />
      </DropdownMenuTrigger>
      <DropdownMenuContent side="top" align="start" className="w-60">
        <DropdownMenuLabel>
          <span className="block text-sm font-medium text-foreground">{user?.name}</span>
          <span className="block font-normal">{user?.email}</span>
          <span className="block font-normal">{user ? ROLE_LABELS[user.role] : ""}</span>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        {others.length > 0 && (
          <>
            <DropdownMenuLabel>Organisations</DropdownMenuLabel>
            <DropdownMenuItem disabled className="opacity-100">
              <Check /> <span className="truncate">{organization?.name}</span>
            </DropdownMenuItem>
            {others.map((o) => (
              <DropdownMenuItem
                key={o.id}
                disabled={switching !== null}
                onSelect={(e) => {
                  e.preventDefault();
                  void choose(o);
                }}
              >
                <Building2 />
                <span className="min-w-0 flex-1">
                  <span className="block truncate">{o.name}</span>
                  <span className="block truncate text-xs text-sidebar-muted">{switching === o.id ? "Switching…" : o.role_label}</span>
                </span>
              </DropdownMenuItem>
            ))}
            {switchError && <p role="alert" className="px-2 py-1 text-xs text-destructive">{switchError}</p>}
            <DropdownMenuSeparator />
          </>
        )}
        {waiting > 0 && (
          <DropdownMenuItem asChild>
            <Link href="/invitations">
              <Bell /> {waiting === 1 ? "1 invitation" : `${waiting} invitations`}
            </Link>
          </DropdownMenuItem>
        )}
        <DropdownMenuItem asChild>
          <Link href="/account">
            <UserRound /> Your account
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <Link href="/team">
            <Users /> Team
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={logout}>
          <LogOut /> Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function SearchTrigger({ onOpen, className }: { onOpen: () => void; className?: string }) {
  return (
    <button
      onClick={onOpen}
      className={cn(
        "flex w-full items-center gap-2 rounded-lg border border-sidebar-border bg-background px-3 py-1.5 text-sm text-sidebar-muted transition hover:text-sidebar-foreground",
        className,
      )}
    >
      <Search className="h-4 w-4" /> Search…
      <kbd className="ml-auto rounded border border-sidebar-border px-1.5 text-[10px] font-medium">Ctrl K</kbd>
    </button>
  );
}

export default function Sidebar({ onSearch }: { onSearch: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-sidebar-border bg-sidebar px-3 py-4 lg:flex">
        <Brand />
        <div className="mt-5 px-1">
          <SearchTrigger onOpen={onSearch} />
        </div>
        <div className="mt-5 flex-1 overflow-y-auto px-1">
          <NavLinks />
        </div>
        <UserMenu />
      </aside>

      <header className="no-print sticky top-0 z-30 flex items-center justify-between bg-sidebar px-4 py-3 lg:hidden">
        <Brand />
        <div className="flex items-center gap-1">
          <button onClick={onSearch} className="rounded-md p-2 text-sidebar-foreground hover:bg-sidebar-accent" aria-label="Search">
            <Search className="h-5 w-5" />
          </button>
          <button onClick={() => setOpen(true)} className="rounded-md p-2 text-sidebar-foreground hover:bg-sidebar-accent" aria-label="Open menu">
            <Menu className="h-5 w-5" />
          </button>
        </div>
      </header>
      <Dialog.Root open={open} onOpenChange={setOpen}>
        <SheetContent className="flex flex-col bg-sidebar px-3 py-4">
          <Dialog.Title className="sr-only">Menu</Dialog.Title>
          <Dialog.Description className="sr-only">Navigation</Dialog.Description>
          <Brand />
          <div className="mt-5 flex-1 overflow-y-auto px-1">
            <NavLinks onNavigate={() => setOpen(false)} />
          </div>
          <UserMenu />
        </SheetContent>
      </Dialog.Root>
    </>
  );
}

/* Phones: the five places field and export staff go most, one thumb away.
   Everything else stays in the menu. */
const BOTTOM = [
  { href: "/dashboard", label: "Overview", icon: Gauge },
  { href: "/farmers", label: "Farmers", icon: UsersRound },
  { href: "/farms", label: "Farms", icon: Map },
  { href: "/field", label: "Field kit", icon: Smartphone },
  { href: "/shipments", label: "Shipments", icon: Ship },
];

export function BottomNav() {
  const pathname = usePathname();
  return (
    <nav
      aria-label="Main"
      className="no-print fixed inset-x-0 bottom-0 z-30 border-t border-sidebar-border bg-sidebar/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden"
    >
      <ul className="mx-auto grid max-w-lg grid-cols-5">
        {BOTTOM.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(href + "/");
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "relative flex h-16 flex-col items-center justify-center gap-1 text-[11px] font-medium transition-colors",
                  active ? "text-foreground" : "text-sidebar-muted hover:text-sidebar-foreground",
                )}
              >
                {active && <span aria-hidden className="absolute inset-x-5 top-0 h-0.5 rounded-full bg-primary" />}
                <Icon className={cn("h-5 w-5", active && "text-primary")} />
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
