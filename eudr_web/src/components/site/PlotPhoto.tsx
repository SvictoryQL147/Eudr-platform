import Image from "next/image";
import { cn } from "@/lib/utils";

/**
 * A photo in the brand frame: generous rounded corners, as in Wisdom's site.
 * `walked` adds the lime proof dot with a small "Plot walked" label.
 * Photos load straight from /public (unoptimized): the image resizer fails
 * behind this Vercel multi-service setup, and the files are already sized.
 */
export function PlotPhoto({
  src,
  alt,
  walked = false,
  priority = false,
  sizes = "(min-width: 1024px) 50vw, 100vw",
  className,
  muted = false,
}: {
  src: string;
  alt: string;
  /** Kept for older callers; the brand frame has one shape. */
  shape?: number;
  walked?: boolean;
  priority?: boolean;
  sizes?: string;
  className?: string;
  /** For crops that are not live yet: a quieter, less saturated photo. */
  muted?: boolean;
}) {
  return (
    <div className={cn("relative overflow-hidden rounded-[24px] bg-accent sm:rounded-[28px]", className)}>
      <Image src={src} alt={alt} fill unoptimized priority={priority} sizes={sizes} className={cn("object-cover", muted && "saturate-[.55]")} />
      {walked && (
        <span className="absolute bottom-4 left-4 inline-flex items-center gap-2 rounded-full bg-white/95 px-3.5 py-2 text-[13px] font-medium text-primary shadow-sm">
          <span aria-hidden className="h-2 w-2 rounded-full bg-gold" />
          Plot walked and screened
        </span>
      )}
    </div>
  );
}
