
export const BTN_PRIMARY =
  "inline-flex h-12 items-center justify-center rounded-full bg-gold px-6 text-[15px] font-semibold text-primary transition-colors hover:bg-[#8AB81E]";
export const BTN_OUTLINE =
  "inline-flex h-12 items-center justify-center rounded-full border border-input bg-white px-6 text-[15px] font-semibold text-primary transition-colors hover:bg-secondary";

/** Opening of an inner page: a title, a line of context and room for a photo. */
export function PageIntro({ title, children, aside }: { title: string; children: React.ReactNode; aside?: React.ReactNode }) {
  return (
    <section className="bg-background">
      <div className="mx-auto grid max-w-[1280px] grid-cols-1 items-center gap-12 px-5 pb-16 pt-12 sm:px-10 lg:grid-cols-[1fr_1fr] lg:pb-24 lg:pt-16">
        <div>
          <h1 className="max-w-[16ch] text-[2.6rem] font-medium leading-[1.04] tracking-[-0.035em] text-primary sm:text-[3.6rem]">{title}</h1>
          <div className="mt-6 max-w-[52ch] text-[17px] leading-relaxed text-muted-foreground">{children}</div>
        </div>
        {aside}
      </div>
    </section>
  );
}

