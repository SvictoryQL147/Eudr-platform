import Image from "next/image";
import { cn } from "@/lib/utils";

/**
 * A photo cut to the shape of a farm plot. Each frame is a slightly uneven
 * four-sided field, like a boundary walked with GPS; `walked` draws that
 * boundary in survey gold with its corner points.
 * Photos load straight from /public (unoptimized): the image resizer fails
 * behind this Vercel multi-service setup, and the files are already small.
 */
const SHAPES = [
  [[4, 3], [97, 0], [100, 94], [2, 100]],
  [[3, 4], [98, 0], [96, 100], [0, 95]],
  [[0, 2], [97, 5], [100, 96], [4, 100]],
  [[4, 0], [100, 3], [97, 98], [0, 100]],
  [[2, 5], [96, 0], [100, 97], [3, 100]],
  [[1, 1], [99, 4], [97, 100], [3, 96]],
] as const;

export function PlotPhoto({
  src,
  alt,
  shape = 0,
  walked = false,
  priority = false,
  sizes = "(min-width: 1024px) 50vw, 100vw",
  className,
  muted = false,
}: {
  src: string;
  alt: string;
  shape?: number;
  walked?: boolean;
  priority?: boolean;
  sizes?: string;
  className?: string;
  /** For crops that are not live yet: a quieter, less saturated photo. */
  muted?: boolean;
}) {
  const pts = SHAPES[shape % SHAPES.length];
  const clip = `polygon(${pts.map(([x, y]) => `${x}% ${y}%`).join(", ")})`;
  return (
    <div className={cn("relative", className)}>
      <div className="absolute inset-0 bg-accent" style={{ clipPath: clip }}>
        <Image src={src} alt={alt} fill unoptimized priority={priority} sizes={sizes} className={cn("object-cover", muted && "saturate-[.55]")} />
      </div>
      {walked && (
        <svg aria-hidden viewBox="0 0 100 100" preserveAspectRatio="none" className="pointer-events-none absolute inset-0 h-full w-full overflow-visible">
          <polygon
            points={pts.map(([x, y]) => `${x},${y}`).join(" ")}
            fill="none"
            stroke="hsl(var(--gold))"
            strokeWidth="2.5"
            strokeLinejoin="round"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
      )}
      {walked && (
        <div aria-hidden className="pointer-events-none absolute inset-0">
          {pts.map(([x, y]) => (
            <span
              key={`${x}-${y}`}
              className="absolute h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-gold shadow-sm"
              style={{ left: `${x}%`, top: `${y}%` }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
