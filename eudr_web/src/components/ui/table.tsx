"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

/* On phones (below 768px) every table turns into a list of cards: each row
   becomes a card and each cell shows its column name beside the value (CSS in
   globals.css, `.stack-table`). The labels are copied from the header cells
   so no page has to repeat them. */
function useStackLabels(table: React.RefObject<HTMLTableElement>) {
  React.useEffect(() => {
    const el = table.current;
    if (!el) return;
    const label = () => {
      const heads = Array.from(el.querySelectorAll("thead th")).map((th) => (th.textContent || "").trim());
      el.querySelectorAll("tbody tr").forEach((tr) => {
        let col = 0;
        Array.from(tr.children).forEach((td) => {
          const want = (td as HTMLTableCellElement).colSpan > 1 ? "" : heads[col] ?? "";
          if (td.getAttribute("data-label") !== want) td.setAttribute("data-label", want);
          col += (td as HTMLTableCellElement).colSpan || 1;
        });
      });
    };
    label();
    const mo = new MutationObserver(label);
    mo.observe(el, { childList: true, subtree: true, characterData: true });
    return () => mo.disconnect();
  }, [table]);
}

export const Table = React.forwardRef<HTMLTableElement, React.HTMLAttributes<HTMLTableElement>>(({ className, ...props }, ref) => {
  const inner = React.useRef<HTMLTableElement>(null);
  React.useImperativeHandle(ref, () => inner.current as HTMLTableElement);
  useStackLabels(inner);
  return (
    <div className="relative w-full overflow-x-auto">
      <table ref={inner} className={cn("stack-table w-full caption-bottom text-sm", className)} {...props} />
    </div>
  );
});
Table.displayName = "Table";
export const TableHeader = React.forwardRef<HTMLTableSectionElement, React.HTMLAttributes<HTMLTableSectionElement>>(({ className, ...props }, ref) => (
  <thead ref={ref} className={cn("bg-secondary/50 [&_tr]:border-b", className)} {...props} />
));
TableHeader.displayName = "TableHeader";
export const TableBody = React.forwardRef<HTMLTableSectionElement, React.HTMLAttributes<HTMLTableSectionElement>>(({ className, ...props }, ref) => (
  <tbody ref={ref} className={cn("[&_tr:last-child]:border-0", className)} {...props} />
));
TableBody.displayName = "TableBody";
export const TableRow = React.forwardRef<HTMLTableRowElement, React.HTMLAttributes<HTMLTableRowElement>>(({ className, ...props }, ref) => (
  <tr ref={ref} className={cn("border-b transition-colors hover:bg-secondary/40 data-[state=selected]:bg-accent", className)} {...props} />
));
TableRow.displayName = "TableRow";
export const TableHead = React.forwardRef<HTMLTableCellElement, React.ThHTMLAttributes<HTMLTableCellElement>>(({ className, ...props }, ref) => (
  <th
    ref={ref}
    className={cn("h-10 whitespace-nowrap px-4 text-left align-middle text-xs font-medium text-muted-foreground", className)}
    {...props}
  />
));
TableHead.displayName = "TableHead";
export const TableCell = React.forwardRef<HTMLTableCellElement, React.TdHTMLAttributes<HTMLTableCellElement>>(({ className, ...props }, ref) => (
  <td ref={ref} className={cn("whitespace-nowrap px-4 py-3 align-middle", className)} {...props} />
));
TableCell.displayName = "TableCell";
