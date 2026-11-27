import { cn } from "@/lib/utils";

/**
 * Ala Trace mark: an "A" drawn as a mapped farm plot. The three corners are
 * GPS vertices, the dashed crossbar is the traced path from farm to port,
 * and the bright apex is the shipment that passes. ("Ala" is the Igbo word
 * for land.)
 */
export function LogoMark({ size = 32, className }: { size?: number; className?: string }) {
  return (
    <svg viewBox="0 0 32 32" width={size} height={size} className={cn("flex-none", className)} aria-hidden>
      <rect width="32" height="32" rx="6" fill="#1e4a3a" />
      <path d="M8 24 16 7.5 24 24" fill="none" stroke="#f5f5f1" strokeWidth="2.4" strokeLinejoin="round" strokeLinecap="round" />
      <path d="M11.2 18.2h9.6" stroke="#f5f5f1" strokeOpacity=".7" strokeWidth="1.8" strokeLinecap="round" strokeDasharray="2 2.4" />
      <circle cx="8" cy="24" r="1.9" fill="#f5f5f1" />
      <circle cx="24" cy="24" r="1.9" fill="#f5f5f1" />
      <circle cx="16" cy="7.5" r="1.9" fill="#f5f5f1" />
    </svg>
  );
}

export function Logo({
  size = 32,
  tone = "dark",
  sub,
  className,
}: {
  size?: number;
  tone?: "dark" | "light";
  sub?: string;
  className?: string;
}) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <LogoMark size={size} />
      <span className="leading-none">
        <span
          className={cn(
            "block font-display font-semibold",
            tone === "light" ? "text-white" : "text-foreground",
          )}
          style={{ fontSize: size * 0.6 }}
        >
          Ala Trace
        </span>
        {sub && (
          <span className={cn("mt-1 block text-[11px] font-medium", tone === "light" ? "text-white/55" : "text-muted-foreground")}>{sub}</span>
        )}
      </span>
    </span>
  );
}
