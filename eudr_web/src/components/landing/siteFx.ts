/* Behaviour for Wisdom's site design, ported from his script.js.
   Differences from his file: real pages instead of hash routing, the form
   sends to POST /api/leads, and everything is torn down on unmount. */
import { API_URL } from "@/lib/api";
import { track } from "@/lib/analytics";

type Page = "home" | "check" | "inner";

const WARN_PATHS =
  '<path d="M13.9248 21H10.0752C5.44476 21 3.12955 21 2.27636 19.4939C1.42317 17.9879 2.60736 15.9914 4.97574 11.9985L6.90057 8.75333C9.17559 4.91778 10.3131 3 12 3C13.6869 3 14.8244 4.91777 17.0994 8.75332L19.0243 11.9985C21.3926 15.9914 22.5768 17.9879 21.7236 19.4939C20.8704 21 18.5552 21 13.9248 21Z" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"/><path d="M12 9V13" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"/><path d="M12.125 16.75H12M12.25 16.75C12.25 16.8881 12.1381 17 12 17C11.8619 17 11.75 16.8881 11.75 16.75C11.75 16.6119 11.8619 16.5 12 16.5C12.1381 16.5 12.25 16.6119 12.25 16.75Z" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"/>';
const WARN = `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" aria-hidden="true">${WARN_PATHS}</svg>`;
const ERR_ICON = `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" aria-hidden="true" style="color:#B42318;flex:none">${WARN_PATHS}</svg>`;
const OFFLINE_ICON =
  '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" aria-hidden="true" style="color:#8A5A00;flex:none"><path d="M8.5 14.5C9.62137 13.3944 10.9643 12.887 12.5 13.0212" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"/><path d="M18.5 11.5C17.0073 10.1794 15.2848 9.27433 13.5 9.00012" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"/><path d="M5.5 11.4999C6.59299 10.5891 7.778 9.91296 9 9.49989" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"/><path d="M22 8.49989C18.0717 5.18273 13.7362 3.92879 9.5 4.73808" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"/><path d="M2 8.5C3.22409 7.46632 4.5 6.5 5.5 6" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"/><circle cx="12" cy="18" r="1.5" stroke="currentColor" stroke-width="1.5"/><path d="M2 2L22 22" stroke="currentColor" stroke-linecap="round" stroke-width="1.5"/></svg>';

const esc = (s: string) => s.replace(/[&<>"']/g, (ch) => `&#${ch.charCodeAt(0)};`);

export function mountSite(root: HTMLElement, page: Page): () => void {
  const $ = <T extends Element = HTMLElement>(s: string, r: ParentNode = root) => r.querySelector(s) as T | null;
  const $$ = <T extends Element = HTMLElement>(s: string, r: ParentNode = root) => Array.from(r.querySelectorAll(s)) as T[];
  const off: Array<() => void> = [];
  const on = (t: EventTarget, ev: string, fn: EventListener, opt?: AddEventListenerOptions) => {
    t.addEventListener(ev, fn, opt);
    off.push(() => t.removeEventListener(ev, fn, opt));
  };
  const timers: number[] = [];
  const observers: IntersectionObserver[] = [];
  const RM = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const hdr = $("#hdr");
  const sections = ["why", "how", "buyers", "crops"];

  // hero entrance
  $$("#home .hero .wrap > div:first-child > *").forEach((el, i) => {
    if (el.tagName !== "H1") {
      el.classList.add("hf");
      el.style.animationDelay = `${0.25 + i * 0.12}s`;
    }
  });

  // header, scroll-spy, hero parallax, statement words
  let last = 0;
  const onScroll = () => {
    const y = window.scrollY;
    if (hdr) {
      hdr.classList.toggle("solid", page !== "home" || y > window.innerHeight * 0.6);
      hdr.classList.toggle("hide", y > last && y > 900 && !root.classList.contains("mo"));
    }
    last = y;
    if (page === "home") {
      let hi = "top";
      sections.forEach((id) => {
        const e = document.getElementById(id);
        if (e && e.getBoundingClientRect().top < innerHeight * 0.4) hi = id;
      });
      $$(".nl").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#top"));
      const kb = $("#home .kb");
      if (kb && !RM && y < innerHeight && innerWidth > 820) kb.style.translate = `0 ${y * 0.25}px`;
      const st = $("#why .big");
      if (st) {
        const r = st.getBoundingClientRect();
        const p = Math.min(1, Math.max(0, (innerHeight * 0.85 - r.top) / (r.height + innerHeight * 0.35)));
        const ws = $$(".w", st);
        const n = RM ? ws.length : Math.round(p * ws.length);
        ws.forEach((w, i) => w.classList.toggle("on", i < n));
      }
      const sp = $(".spin");
      if (sp && !RM) sp.style.transform = `rotate(${(innerHeight - sp.getBoundingClientRect().top) * 0.08}deg)`;
    }
    const prog = $("#prog");
    if (prog) {
      const h = document.documentElement.scrollHeight - innerHeight;
      prog.style.transform = `scaleX(${h > 0 ? scrollY / h : 0})`;
    }
    const ctaImg = $(".closing section > img");
    if (ctaImg && !RM) {
      const r = (ctaImg.parentNode as HTMLElement).getBoundingClientRect();
      if (r.top < innerHeight && r.bottom > 0) ctaImg.style.transform = `scale(1.12) translateY(${(r.top / innerHeight) * -40}px)`;
    }
  };
  on(window, "scroll", onScroll, { passive: true });
  if (page === "inner") $$(".nl").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === location.pathname));

  // reveal + counters
  const io = new IntersectionObserver(
    (es) =>
      es.forEach((e) => {
        if (e.isIntersecting) {
          e.target.classList.add("in");
          io.unobserve(e.target);
        }
      }),
    { threshold: 0.15 },
  );
  observers.push(io);
  $$(".reveal").forEach((el) => io.observe(el));
  const co = new IntersectionObserver(
    (es) =>
      es.forEach((e) => {
        if (!e.isIntersecting) return;
        co.unobserve(e.target);
        const el = e.target as HTMLElement;
        const to = Number(el.dataset.to);
        if (RM) {
          el.textContent = String(to);
          return;
        }
        let t0: number | null = null;
        const step = (t: number) => {
          if (t0 === null) t0 = t;
          const k = Math.min(1, (t - t0) / 1400);
          el.textContent = String(Math.round(to * (1 - Math.pow(1 - k, 3))));
          if (k < 1) requestAnimationFrame(step);
        };
        requestAnimationFrame(step);
      }),
    { threshold: 0.6 },
  );
  observers.push(co);
  $$(".count").forEach((el) => co.observe(el));

  // floating cards, live dots
  $$('#how .hide-m[style*="position: absolute"], #home [style*="right: 24px; bottom: 24px"]').forEach((el, i) => {
    el.classList.add("float");
    el.style.animationDelay = `${i * 1.4}s`;
  });
  $$('span[style*="width: 8px; height: 8px; border-radius: 50%; background: #98C922"]').forEach((d) => d.classList.add("pulse"));

  // accordions
  $$(".acc-b").forEach((b) =>
    on(b, "click", () => {
      const a = b.parentNode as HTMLElement;
      const open = !a.classList.contains("open");
      if (!open && (a.parentNode as HTMLElement).classList.contains("accl")) return;
      $$(".acc", a.parentNode as ParentNode).forEach((x) => {
        x.classList.remove("open");
        $(".acc-b", x)?.setAttribute("aria-expanded", "false");
      });
      if (open) {
        a.classList.add("open");
        b.setAttribute("aria-expanded", "true");
      }
    }),
  );

  // how-it-works tabs
  const T = [
    { title: "1 · Register", text: "Each farmer is added on a phone with their consent, recorded with its date and method. It works with no signal." },
    { title: "2 · Walk", text: "The agent draws the boundary, then walks it with GPS. WalkProof checks the two match, to six decimal places." },
    { title: "3 · Weigh", text: "Every collection is weighed and tied to its plot. Yield limits flag any plot claiming more than its land can grow." },
    { title: "4 · Declare", text: "A reviewer signs the risk assessment. Declaring freezes the evidence and your buyer opens it by private link." },
  ];
  const tabs = $$(".tab");
  const imgs = $$(".tab-img");
  const cap = $(".cap");
  const tw = $(".tabs");
  let cur = 0;
  let timer = 0;
  const plan = () => {
    window.clearTimeout(timer);
    if (RM) return;
    timer = window.setTimeout(() => {
      if (tw && !tw.classList.contains("paused")) show((cur + 1) % T.length);
      else plan();
    }, 7000);
  };
  const show = (i: number) => {
    cur = i;
    tabs.forEach((t, k) => {
      t.classList.toggle("on", k === i);
      t.classList.toggle("done", k < i);
      t.setAttribute("aria-selected", String(k === i));
      const b = $(".rp", t);
      if (b) {
        b.style.animation = "none";
        b.getBoundingClientRect();
        b.style.animation = "";
      }
    });
    imgs.forEach((m, k) => m.classList.toggle("on", k === i));
    if (cap) {
      cap.classList.add("swap");
      timers.push(
        window.setTimeout(() => {
          const ct = $(".cap-t", cap);
          const cd = $(".cap-d", cap);
          if (ct) ct.textContent = T[i].title;
          if (cd) cd.textContent = T[i].text;
          cap.classList.remove("swap");
        }, 300),
      );
    }
    plan();
  };
  tabs.forEach((t, i) => on(t, "click", () => show(i)));
  if (tw && tabs.length) {
    on(tw, "mouseenter", () => tw.classList.add("paused"));
    on(tw, "mouseleave", () => tw.classList.remove("paused"));
    on(tw, "focusin", () => tw.classList.add("paused"));
    on(tw, "focusout", () => tw.classList.remove("paused"));
    plan();
  }

  // mobile menu
  const burger = $(".burger");
  const mnav = $("#mnav");
  const setMenu = (o: boolean) => {
    root.classList.toggle("mo", o);
    burger?.setAttribute("aria-expanded", String(o));
    burger?.setAttribute("aria-label", o ? "Close menu" : "Open menu");
    mnav?.setAttribute("aria-hidden", String(!o));
    document.documentElement.style.overflow = o ? "hidden" : "";
  };
  if (burger) on(burger, "click", () => setMenu(!root.classList.contains("mo")));
  $$("#mnav a").forEach((a) => on(a, "click", () => setMenu(false)));
  on(document, "keydown", ((e: KeyboardEvent) => {
    if (e.key === "Escape" && root.classList.contains("mo")) setMenu(false);
  }) as EventListener);

  // clip reveals on big photos, evidence-pack rows
  $$(
    '#home [style*="height: 520px; border-radius: 28px; overflow: hidden"], #how [style*="height: 560px; border-radius: 28px; overflow: hidden"], #home article > div[style*="border-radius: 24px; overflow: hidden"], #check aside',
  ).forEach((el) => {
    el.classList.add("clip");
    const o = new IntersectionObserver(
      (es) =>
        es.forEach((e) => {
          if (e.isIntersecting) {
            el.classList.add("in");
            o.disconnect();
          }
        }),
      { threshold: 0.2 },
    );
    observers.push(o);
    o.observe(el);
  });
  const rows = $$(
    '#buyers [style*="grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr) 70px; gap: 10px; padding: 12px 0"], #buyers [style*="padding: 12px; border-radius: 14px"]',
  );
  rows.forEach((r) => r.classList.add("row-in"));
  const bs = $("#buyers");
  if (bs && rows.length) {
    const bo = new IntersectionObserver(
      (es) =>
        es.forEach((e) => {
          if (e.isIntersecting) {
            rows.forEach((r, i) => timers.push(window.setTimeout(() => r.classList.add("in"), 150 + i * 110)));
            bo.disconnect();
          }
        }),
      { threshold: 0.3 },
    );
    observers.push(bo);
    bo.observe(bs);
  }

  // pointer-only flourishes
  if (!RM && window.matchMedia("(hover: hover)").matches) {
    $$("#home article").forEach((c) => {
      c.classList.add("tilt");
      on(c, "mousemove", ((e: MouseEvent) => {
        const r = c.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5;
        const y = (e.clientY - r.top) / r.height - 0.5;
        c.style.transform = `perspective(900px) rotateY(${x * 6}deg) rotateX(${-y * 6}deg) translateY(-4px)`;
      }) as EventListener);
      on(c, "mouseleave", () => (c.style.transform = ""));
    });
    $$("#home .hero .btn, .closing .btn").forEach((b) => {
      b.classList.add("mag");
      on(b, "mousemove", ((e: MouseEvent) => {
        const r = b.getBoundingClientRect();
        b.style.transform = `translate(${(e.clientX - r.left - r.width / 2) * 0.18}px,${(e.clientY - r.top - r.height / 2) * 0.3}px)`;
      }) as EventListener);
      on(b, "mouseleave", () => (b.style.transform = ""));
    });
  }

  // EUDR countdown
  const tg = [
    { t: Date.parse("2026-12-30T00:00:00+01:00"), h: 'Large and medium EU operators must comply from <span style="color:#98C922">30 December 2026.</span>' },
    { t: Date.parse("2027-06-30T00:00:00+02:00"), h: 'Micro and small EU operators must comply from <span style="color:#98C922">30 June 2027.</span>' },
  ];
  const ns: Record<string, HTMLElement> = {};
  $$(".cd-n").forEach((n) => (ns[n.dataset.k || ""] = n));
  const hd = $(".cd-h");
  if (hd) {
    let lastK = -1;
    const p2 = (n: number) => String(n).padStart(2, "0");
    const tick = () => {
      const now = Date.now();
      const k = tg[0].t > now ? 0 : 1;
      const r = Math.max(0, Math.floor((tg[k].t - now) / 1000));
      if (k !== lastK) {
        hd.innerHTML = tg[k].h;
        lastK = k;
      }
      const v: Record<string, string> = { d: p2(Math.floor(r / 86400)), h: p2(Math.floor((r % 86400) / 3600)), m: p2(Math.floor((r % 3600) / 60)), s: p2(r % 60) };
      Object.keys(v).forEach((key) => {
        const n = ns[key];
        if (n && n.textContent !== v[key]) {
          n.textContent = v[key];
          if (!RM) {
            n.classList.remove("flip");
            void n.offsetWidth;
            n.classList.add("flip");
          }
        }
      });
    };
    tick();
    const iv = window.setInterval(tick, 1000);
    off.push(() => window.clearInterval(iv));
  }

  if (page === "check") mountForm(root, $, $$, on);

  onScroll();
  // The browser may jump to a saved position or #section after this runs.
  [150, 600, 1500].forEach((ms) => timers.push(window.setTimeout(onScroll, ms)));
  on(window, "load", onScroll);
  on(window, "hashchange", onScroll);
  return () => {
    off.forEach((f) => f());
    observers.forEach((o) => o.disconnect());
    timers.forEach((t) => window.clearTimeout(t));
    window.clearTimeout(timer);
    document.documentElement.style.overflow = "";
  };
}

/* The free shipment check form. */
function mountForm(
  root: HTMLElement,
  $: <T extends Element = HTMLElement>(s: string, r?: ParentNode) => T | null,
  $$: <T extends Element = HTMLElement>(s: string, r?: ParentNode) => T[],
  on: (t: EventTarget, ev: string, fn: EventListener, opt?: AddEventListenerOptions) => void,
) {
  const f = $<HTMLFormElement>("#cf");
  const ban = $("#f-banner");
  const sb = $<HTMLButtonElement>("#sb");
  const file = $<HTMLInputElement>("#file");
  const drop = $("#drop");
  if (!f || !ban || !sb || !file || !drop) return;
  let picked: File | null = null;
  let busy = false;

  $$<HTMLInputElement>(".chip input").forEach((r) =>
    on(r, "change", () => $$(".chip").forEach((c) => c.classList.toggle("on", !!$<HTMLInputElement>("input", c)?.checked))),
  );
  const setFile = (fl?: File | null) => {
    if (!fl) return;
    picked = fl;
    const fname = $("#fname");
    if (fname) fname.innerHTML = `${esc(fl.name)}<small>${Math.max(1, Math.round(fl.size / 1024))} KB</small>`;
    const box = $("#filebox");
    if (box) box.hidden = false;
    drop.style.display = "none";
  };
  on(file, "change", () => setFile(file.files?.[0]));
  ["dragenter", "dragover"].forEach((ev) =>
    on(drop, ev, (e) => {
      e.preventDefault();
      drop.classList.add("over");
    }),
  );
  ["dragleave", "drop"].forEach((ev) =>
    on(drop, ev, (e) => {
      e.preventDefault();
      drop.classList.remove("over");
    }),
  );
  on(drop, "drop", ((e: DragEvent) => setFile(e.dataTransfer?.files?.[0])) as EventListener);
  const frm = $("#frm");
  if (frm)
    on(frm, "click", () => {
      file.value = "";
      picked = null;
      const box = $("#filebox");
      if (box) box.hidden = true;
      drop.style.display = "";
    });

  const ERR: Record<string, string> = {
    fn: "Enter your full name",
    em: "Enter a full work email, like you@company.com",
    co: "Enter your company or cooperative name",
    cs: "Tick this so we can contact you about your check",
  };
  const bad = (id: string, isBad: boolean, msg?: string) => {
    const w = $(`[data-f="${id}"]`);
    if (!w) return;
    w.classList.remove("bad");
    void w.offsetWidth;
    if (isBad) {
      w.classList.add("bad");
      const e = $(`#${id}-e`);
      if (e) e.innerHTML = WARN + esc(msg || ERR[id]);
    }
    const i = $(`#${id}`);
    if (i) {
      i.setAttribute("aria-invalid", String(isBad));
      if (isBad) i.setAttribute("aria-describedby", `${id}-e`);
    }
  };
  const val = (id: string) => ($<HTMLInputElement>(`#${id}`)?.value || "").trim();
  const check = (id: string) => {
    const v = val(id);
    const ok = id === "em" ? /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v) : v.length > 1;
    bad(id, !ok);
    return ok;
  };
  ["fn", "em", "co"].forEach((id) => {
    const i = $(`#${id}`);
    if (i) on(i, "input", () => $(`[data-f="${id}"]`)?.classList.contains("bad") && check(id));
  });
  const cs = $<HTMLInputElement>("#cs");
  if (cs) on(cs, "change", () => cs.checked && bad("cs", false));

  const banner = (kind: "e" | "w", title: string, text: string, btn?: string) => {
    ban.innerHTML = `<div class="bn ${kind}" role="alert">${kind === "e" ? ERR_ICON : OFFLINE_ICON}<div style="flex:1"><b>${esc(title)}</b><p>${esc(text)}</p></div>${
      btn ? `<button type="button" id="retry">${esc(btn)}</button>` : ""
    }</div>`;
    const retry = $("#retry");
    if (retry) retry.addEventListener("click", () => void submit());
  };
  const names: Record<string, string> = { fn: "your name", em: "your email", co: "your company name", cs: "the consent box", file: "the plot file" };
  const listErrs = (errs: string[]) => {
    banner(
      "e",
      `${errs.length} ${errs.length === 1 ? "thing needs" : "things need"} fixing`,
      `Check ${errs
        .map((e) => names[e] || e)
        .join(", ")
        .replace(/, ([^,]*)$/, " and $1")}.`,
    );
    $<HTMLElement>(`#${errs[0]}`)?.focus();
    $("#check")?.scrollIntoView({ behavior: "smooth" });
  };
  const setBusy = (b: boolean) => {
    busy = b;
    sb.classList.toggle("busy", b);
    sb.disabled = b;
    const t = $(".sb-t", sb);
    if (t) t.textContent = b ? "Sending" : "Request my free check";
  };

  const submit = async () => {
    if (busy) return;
    const errs: string[] = [];
    ["fn", "em", "co"].forEach((id) => !check(id) && errs.push(id));
    const consent = !!cs?.checked;
    bad("cs", !consent);
    if (!consent) errs.push("cs");
    if (errs.length) return listErrs(errs);

    ban.innerHTML = "";
    setBusy(true);
    const crop = ($<HTMLInputElement>('input[name="crop"]:checked')?.value || "Cocoa").toLowerCase();
    const fd = new FormData();
    fd.append("name", val("fn"));
    fd.append("email", val("em"));
    fd.append("company", val("co"));
    fd.append("consent", "true");
    fd.append("crop", crop);
    fd.append("kg", val("kg"));
    fd.append("phone", val("ph"));
    fd.append("website", ($<HTMLInputElement>('input[name="website"]')?.value || "").trim());
    if (picked) fd.append("file", picked);

    let res: Response | null = null;
    try {
      res = await fetch(`${API_URL}/api/leads`, { method: "POST", body: fd });
    } catch {
      res = null;
    }
    setBusy(false);
    if (!res) {
      banner("w", "We could not send your request", "Your connection dropped. Your answers and file are still on this page.", "Try again");
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    if (res.status === 422) {
      const body = await res.json().catch(() => ({}));
      const fields: Record<string, string> = body?.detail?.fields || {};
      const map: Record<string, string> = { name: "fn", email: "em", company: "co", consent: "cs" };
      const ids = Object.keys(fields).map((k) => map[k] || k);
      Object.entries(fields).forEach(([k, msg]) => map[k] && bad(map[k], true, msg));
      if (fields.file) banner("e", "Your plot file needs changing", fields.file);
      else if (ids.length) listErrs(ids);
      return;
    }
    if (res.status === 413) {
      banner("e", "Your plot file is too large", "Send a file under 4 MB, or leave it out and we will ask for it by email.");
      return;
    }
    if (res.status === 429) {
      banner("w", "Too many requests from this connection", "Wait an hour and send it again, or email info@alatrace.app.");
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    if (!res.ok) {
      banner("w", "We could not send your request just now", "Your answers and file are still on this page. Try again, or email info@alatrace.app.", "Try again");
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }

    track("generate_lead", { form: "free_check", crop });
    const ok = $("#f-ok");
    const tpl = $<HTMLTemplateElement>("#okt");
    if (!ok || !tpl) return;
    ok.innerHTML = tpl.innerHTML;
    $$(".v-fn", ok).forEach((e) => (e.textContent = val("fn").split(" ")[0]));
    $$(".v-co", ok).forEach((e) => (e.textContent = val("co")));
    $$(".v-em", ok).forEach((e) => (e.textContent = val("em")));
    const wrap = $("#f-wrap");
    if (wrap) wrap.hidden = true;
    ban.innerHTML = "";
    ok.hidden = false;
    window.scrollTo({ top: 0, behavior: "smooth" });
    $<HTMLElement>("h1", ok)?.focus?.();
  };
  on(f, "submit", (e) => {
    e.preventDefault();
    void submit();
  });
  void root;
}
