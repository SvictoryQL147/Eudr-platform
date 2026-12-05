"use client";

import { ArrowLeft, CircleCheck, CloudOff, Footprints, LocateFixed, MapPinned, RefreshCw, Trash2, UserPlus, Wifi } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Logo } from "@/components/brand/Logo";
import { Button, Field, Input, Select } from "@/components/kit";
import { api, ApiError } from "@/lib/api";
import { CONSENT_METHODS, CONSENT_SCRIPT } from "@/lib/consent";
import { type CachedFarm, type CachedFarmer, type GpsPoint, type QueueItem, get, newRef, set } from "@/lib/fieldStore";
import { NIGERIAN_STATES, when } from "@/lib/format";
import type { Farm, Farmer, Session } from "@/lib/types";
import { cn } from "@/lib/utils";

/* The field kit: a phone-first page for field agents that works without
   signal. Everything is saved on the phone first, then sent to Ala Trace
   when there's a connection (POST /api/v1/sync). Installable from the
   browser menu ("Add to home screen"). */

type Screen = "home" | "farmer" | "farm" | "walk";
type Cached = { user: { name: string; organization: string; canWrite: boolean } | null; farmers: CachedFarmer[]; farms: CachedFarm[]; syncedAt: string | null };

// ---- geometry helpers ---------------------------------------------------------

function hectares(ring: [number, number][]) {
  if (ring.length < 3) return 0;
  const lat0 = (ring.reduce((s, p) => s + p[1], 0) / ring.length) * (Math.PI / 180);
  const mx = 111320 * Math.cos(lat0);
  let a = 0;
  for (let i = 0; i < ring.length; i++) {
    const [x1, y1] = ring[i];
    const [x2, y2] = ring[(i + 1) % ring.length];
    a += x1 * mx * (y2 * 111320) - x2 * mx * (y1 * 111320);
  }
  return Math.abs(a) / 2 / 10_000;
}

function metres(a: GpsPoint, b: GpsPoint) {
  const r = 6371000;
  const dLat = ((b.lat - a.lat) * Math.PI) / 180;
  const dLon = ((b.lon - a.lon) * Math.PI) / 180;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos((a.lat * Math.PI) / 180) * Math.cos((b.lat * Math.PI) / 180) * Math.sin(dLon / 2) ** 2;
  return 2 * r * Math.asin(Math.sqrt(h));
}

function Sketch({ ring, track, live }: { ring?: [number, number][]; track?: GpsPoint[]; live?: GpsPoint | null }) {
  const pts: [number, number][] = [...(ring || []), ...(track || []).map((p) => [p.lon, p.lat] as [number, number]), ...(live ? [[live.lon, live.lat] as [number, number]] : [])];
  if (pts.length === 0)
    return <div className="flex h-56 items-center justify-center rounded-lg border border-dashed border-input text-sm text-muted-foreground">The shape appears here as you go</div>;
  const xs = pts.map((p) => p[0]);
  const ys = pts.map((p) => p[1]);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const span = Math.max(maxX - minX, maxY - minY, 0.0003);
  const W = 320;
  const pad = 24;
  const sx = (x: number) => pad + ((x - minX) / span) * (W - 2 * pad);
  const sy = (y: number) => W - pad - ((y - minY) / span) * (W - 2 * pad);
  const path = (arr: [number, number][], close: boolean) => arr.map((p, i) => `${i ? "L" : "M"}${sx(p[0]).toFixed(1)} ${sy(p[1]).toFixed(1)}`).join(" ") + (close ? " Z" : "");
  return (
    <svg viewBox={`0 0 ${W} ${W}`} className="h-56 w-full rounded-lg border border-border bg-[#0A1611]" role="img" aria-label="Sketch of the farm boundary and walk">
      {ring && ring.length > 1 && <path d={path(ring, ring.length > 2)} fill="rgba(233,239,235,0.06)" stroke="rgba(233,239,235,0.85)" strokeWidth="1.6" strokeDasharray="5 4" />}
      {ring?.map((p, i) => <circle key={i} cx={sx(p[0])} cy={sy(p[1])} r="4" fill="#E3B04B" />)}
      {track && track.length > 1 && <path d={path(track.map((p) => [p.lon, p.lat]), false)} fill="none" stroke="#E3B04B" strokeWidth="2.2" strokeLinejoin="round" />}
      {live && <circle cx={sx(live.lon)} cy={sy(live.lat)} r="6" fill="#7CC49A" stroke="#0D1A15" strokeWidth="2" />}
    </svg>
  );
}

// ---- GPS -------------------------------------------------------------------------------

function useGps(active: boolean) {
  const [fix, setFix] = useState<GpsPoint | null>(null);
  const [error, setError] = useState<string | null>(null);
  const listeners = useRef<((p: GpsPoint) => void)[]>([]);
  useEffect(() => {
    if (!active) return;
    if (!("geolocation" in navigator)) {
      setError("This phone's browser can't read GPS.");
      return;
    }
    const id = navigator.geolocation.watchPosition(
      (pos) => {
        const p = { lat: pos.coords.latitude, lon: pos.coords.longitude, t: new Date(pos.timestamp).toISOString(), accuracy_m: pos.coords.accuracy ?? null };
        setFix(p);
        setError(null);
        listeners.current.forEach((l) => l(p));
      },
      (err) =>
        setError(err.code === err.PERMISSION_DENIED ? "Location is blocked. Allow location for this site in the browser settings." : "Waiting for GPS. Move into the open if you can."),
      { enableHighAccuracy: true, maximumAge: 0, timeout: 20000 },
    );
    return () => navigator.geolocation.clearWatch(id);
  }, [active]);
  return { fix, error, listeners };
}

function Accuracy({ fix, error }: { fix: GpsPoint | null; error: string | null }) {
  if (error) return <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">{error}</p>;
  if (!fix) return <p className="text-sm text-muted-foreground">Finding your position…</p>;
  const acc = fix.accuracy_m ?? 999;
  const tone = acc <= 10 ? "text-emerald-700" : acc <= 20 ? "text-amber-700" : "text-red-700";
  return (
    <p className={cn("flex items-center gap-2 text-sm", tone)}>
      <LocateFixed className="h-4 w-4" /> GPS accurate to about {Math.round(acc)} m{acc > 20 ? ". Wait for it to improve, or move out from under trees." : ""}
    </p>
  );
}

function useWakeLock(on: boolean) {
  useEffect(() => {
    if (!on || !("wakeLock" in navigator)) return;
    let lock: { release: () => Promise<void> } | null = null;
    (navigator as unknown as { wakeLock: { request: (t: string) => Promise<{ release: () => Promise<void> }> } }).wakeLock
      .request("screen")
      .then((l) => (lock = l))
      .catch(() => undefined);
    return () => {
      lock?.release().catch(() => undefined);
    };
  }, [on]);
}

// ---- screens -----------------------------------------------------------------------------

function Header({ title, onBack }: { title: string; onBack: () => void }) {
  return (
    <div className="mb-5 flex items-center gap-3">
      <button onClick={onBack} className="flex h-11 w-11 items-center justify-center rounded-md border border-input" aria-label="Back">
        <ArrowLeft className="h-5 w-5" />
      </button>
      <h1 className="font-display text-2xl font-semibold">{title}</h1>
    </div>
  );
}

function FarmerScreen({ onSave, onBack }: { onSave: (i: QueueItem) => void; onBack: () => void }) {
  const [f, setF] = useState({ full_name: "", phone_number: "", national_id_number: "", community: "", state: "Ondo" });
  const [consent, setConsent] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const up = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (f.full_name.trim().length < 2) return setErr("Enter the farmer's full name");
        if (consent && !agreed) return setErr("Tick the box to confirm the farmer agreed");
        const now = new Date().toISOString();
        onSave({
          kind: "farmer",
          client_ref: newRef(),
          full_name: f.full_name.trim(),
          phone_number: f.phone_number.trim() || null,
          national_id_number: f.national_id_number.trim() || null,
          community: f.community.trim() || null,
          state: f.state || null,
          consent_method: consent || null,
          consent_given_at: consent ? now : null,
          saved_at: now,
        });
      }}
    >
      <Header title="Register farmer" onBack={onBack} />
      {err && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900">{err}</p>}
      <Field label="Full name" required>
        <Input className="h-12 text-base" value={f.full_name} onChange={up("full_name")} autoComplete="off" />
      </Field>
      <Field label="Phone number">
        <Input className="h-12 text-base" inputMode="tel" value={f.phone_number} onChange={up("phone_number")} />
      </Field>
      <Field label="NIN or other ID number">
        <Input className="h-12 text-base" value={f.national_id_number} onChange={up("national_id_number")} autoComplete="off" />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Community">
          <Input className="h-12 text-base" value={f.community} onChange={up("community")} />
        </Field>
        <Field label="State">
          <Select className="h-12 text-base" value={f.state} onChange={up("state")}>
            {NIGERIAN_STATES.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </Select>
        </Field>
      </div>
      <fieldset className="space-y-3 rounded-lg border border-border p-4">
        <legend className="px-1 text-sm font-medium">Consent</legend>
        <p className="text-sm leading-relaxed">{CONSENT_SCRIPT}</p>
        <Field label="How they agreed">
          <Select className="h-12 text-base" value={consent} onChange={(e) => setConsent(e.target.value)}>
            <option value="">Not recorded yet</option>
            {CONSENT_METHODS.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </Select>
        </Field>
        {consent && (
          <label className="flex min-h-11 items-start gap-3 text-sm">
            <input type="checkbox" className="mt-1 h-5 w-5 accent-[#E3B04B]" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
            I read this to the farmer in a language they understand, and they agreed.
          </label>
        )}
      </fieldset>
      <Button type="submit" className="h-12 w-full text-base">
        Save farmer
      </Button>
    </form>
  );
}

function FarmerPicker({ farmers, value, onChange }: { farmers: { key: string; label: string }[]; value: string; onChange: (v: string) => void }) {
  return (
    <Field label="Farmer" required>
      <Select className="h-12 text-base" value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose the farmer</option>
        {farmers.map((f) => (
          <option key={f.key} value={f.key}>
            {f.label}
          </option>
        ))}
      </Select>
    </Field>
  );
}

function FarmScreen({ farmers, onSave, onBack }: { farmers: { key: string; label: string }[]; onSave: (i: QueueItem) => void; onBack: () => void }) {
  const { fix, error } = useGps(true);
  const [who, setWho] = useState("");
  const [name, setName] = useState("");
  const [corners, setCorners] = useState<[number, number][]>([]);
  const [err, setErr] = useState<string | null>(null);
  useWakeLock(true);
  const area = hectares(corners);
  return (
    <div className="space-y-4">
      <Header title="Map a farm" onBack={onBack} />
      {err && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900">{err}</p>}
      <FarmerPicker farmers={farmers} value={who} onChange={setWho} />
      <Field label="Farm name">
        <Input className="h-12 text-base" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. River plot" />
      </Field>
      <p className="text-sm text-muted-foreground">Stand on each corner of the farm in turn and tap Add corner. Go round in order, not across.</p>
      <Accuracy fix={fix} error={error} />
      <Sketch ring={corners} live={fix} />
      <div className="flex items-center justify-between text-sm">
        <span>
          {corners.length} corner{corners.length === 1 ? "" : "s"}
        </span>
        {corners.length >= 3 && <span className="tabular-nums">{area.toFixed(2)} ha</span>}
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Button
          className="h-12 text-base"
          disabled={!fix}
          onClick={() => {
            if (!fix) return;
            if ((fix.accuracy_m ?? 999) > 30 && !window.confirm(`GPS is only accurate to ${Math.round(fix.accuracy_m ?? 999)} m. Add this corner anyway?`)) return;
            setCorners([...corners, [Number(fix.lon.toFixed(7)), Number(fix.lat.toFixed(7))]]);
          }}
        >
          Add corner
        </Button>
        <Button variant="secondary" className="h-12 text-base" disabled={!corners.length} onClick={() => setCorners(corners.slice(0, -1))}>
          Undo last
        </Button>
      </div>
      <Button
        className="h-12 w-full text-base"
        variant="secondary"
        onClick={() => {
          if (!who) return setErr("Choose the farmer");
          if (corners.length < 3) return setErr("Add at least 3 corners");
          if (area < 0.01) return setErr("The farm is under 100 m². Check the corners");
          const farmer = farmers.find((f) => f.key === who)!;
          const isLocal = who.startsWith("local:");
          onSave({
            kind: "farm",
            client_ref: newRef(),
            name: name.trim() || null,
            farmer_id: isLocal ? null : who,
            farmer_client_ref: isLocal ? who.slice(6) : null,
            farmer_label: farmer.label,
            polygon_ring: [...corners, corners[0]],
            area_hectares: Number(area.toFixed(4)),
            saved_at: new Date().toISOString(),
          });
        }}
      >
        Save farm
      </Button>
    </div>
  );
}

function WalkScreen({
  farms,
  initial,
  onSave,
  onBack,
}: {
  farms: { key: string; label: string; ring: [number, number][] }[];
  initial?: string;
  onSave: (i: QueueItem) => void;
  onBack: () => void;
}) {
  const [which, setWhich] = useState(initial || "");
  const [walking, setWalking] = useState(false);
  const [track, setTrack] = useState<GpsPoint[]>([]);
  const [started, setStarted] = useState<number | null>(null);
  const [now, setNow] = useState(Date.now());
  const [err, setErr] = useState<string | null>(null);
  const { fix, error, listeners } = useGps(true);
  useWakeLock(walking);
  const farm = farms.find((f) => f.key === which);

  useEffect(() => {
    if (!walking) return;
    const add = (p: GpsPoint) =>
      setTrack((t) => {
        if ((p.accuracy_m ?? 999) > 50) return t; // ignore wild fixes
        const last = t[t.length - 1];
        if (last && metres(last, p) < 2) return t; // standing still
        return [...t, p];
      });
    listeners.current.push(add);
    const tick = setInterval(() => setNow(Date.now()), 1000);
    return () => {
      listeners.current = listeners.current.filter((l) => l !== add);
      clearInterval(tick);
    };
  }, [walking, listeners]);

  const dist = track.reduce((s, p, i) => (i ? s + metres(track[i - 1], p) : s), 0);
  const mins = started ? Math.floor((now - started) / 60000) : 0;
  const secs = started ? Math.floor(((now - started) / 1000) % 60) : 0;
  return (
    <div className="space-y-4">
      <Header title="Walk a boundary" onBack={onBack} />
      {err && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900">{err}</p>}
      <Field label="Farm" required>
        <Select className="h-12 text-base" value={which} disabled={walking} onChange={(e) => setWhich(e.target.value)}>
          <option value="">Choose the farm</option>
          {farms.map((f) => (
            <option key={f.key} value={f.key}>
              {f.label}
            </option>
          ))}
        </Select>
      </Field>
      {farms.length === 0 && <p className="text-sm text-muted-foreground">No mapped farms on this phone yet. Map a farm first, or sync while online to load your team&apos;s farms.</p>}
      <p className="text-sm text-muted-foreground">Start at a corner and walk all the way round the edge, back to where you started. Keep the phone in your hand, screen on.</p>
      <Accuracy fix={fix} error={error} />
      <Sketch ring={farm?.ring} track={track} live={walking ? fix : null} />
      <div className="grid grid-cols-3 gap-2 text-center text-sm">
        <div className="rounded-lg border border-border p-2">
          <p className="font-display text-xl font-semibold tabular-nums">{Math.round(dist)} m</p>
          <p className="text-muted-foreground">walked</p>
        </div>
        <div className="rounded-lg border border-border p-2">
          <p className="font-display text-xl font-semibold tabular-nums">
            {mins}:{String(secs).padStart(2, "0")}
          </p>
          <p className="text-muted-foreground">time</p>
        </div>
        <div className="rounded-lg border border-border p-2">
          <p className="font-display text-xl font-semibold tabular-nums">{track.length}</p>
          <p className="text-muted-foreground">GPS points</p>
        </div>
      </div>
      {!walking ? (
        <Button
          className="h-14 w-full text-base"
          disabled={!farm || !fix}
          icon={<Footprints className="h-5 w-5" />}
          onClick={() => {
            setErr(null);
            setTrack(fix ? [fix] : []);
            setStarted(Date.now());
            setWalking(true);
          }}
        >
          Start walking
        </Button>
      ) : (
        <div className="grid grid-cols-2 gap-3">
          <Button
            variant="secondary"
            className="h-14 text-base"
            onClick={() => {
              if (!window.confirm("Throw this walk away?")) return;
              setWalking(false);
              setTrack([]);
              setStarted(null);
            }}
          >
            Cancel
          </Button>
          <Button
            className="h-14 text-base"
            onClick={() => {
              if (track.length < 20) return setErr(`Only ${track.length} GPS points so far. Keep walking the whole boundary.`);
              setWalking(false);
              const isLocal = which.startsWith("local:");
              onSave({
                kind: "walk",
                client_ref: newRef(),
                farm_id: isLocal ? null : which,
                farm_client_ref: isLocal ? which.slice(6) : null,
                farm_label: farm!.label,
                points: track,
                saved_at: new Date().toISOString(),
              });
            }}
          >
            Finish walk
          </Button>
        </div>
      )}
    </div>
  );
}

// ---- the page ---------------------------------------------------------------------------

/** What the API's /sync takes for each queued item (no labels or notes). */
function toPayload(it: QueueItem) {
  if (it.kind === "farmer") {
    const { full_name, phone_number, national_id_number, community, state, consent_method, consent_given_at } = it;
    return { kind: it.kind, client_ref: it.client_ref, full_name, phone_number, national_id_number, community, state, consent_method, consent_given_at };
  }
  if (it.kind === "farm") {
    return { kind: it.kind, client_ref: it.client_ref, name: it.name, farmer_id: it.farmer_id, farmer_client_ref: it.farmer_client_ref, polygon_ring: it.polygon_ring };
  }
  return { kind: it.kind, client_ref: it.client_ref, farm_id: it.farm_id, farm_client_ref: it.farm_client_ref, points: it.points };
}

export default function FieldKit() {
  const [screen, setScreen] = useState<Screen>("home");
  const [online, setOnline] = useState(true);
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [cache, setCache] = useState<Cached>({ user: null, farmers: [], farms: [], syncedAt: null });
  const [syncing, setSyncing] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const [needsSignIn, setNeedsSignIn] = useState(false);
  const [ready, setReady] = useState(false);
  // Opened from a farm page's "Walk it now" button: /field?walk=<farm id>
  const [walkFarm, setWalkFarm] = useState<string | undefined>(undefined);

  useEffect(() => {
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    setOnline(navigator.onLine);
    const target = new URLSearchParams(window.location.search).get("walk");
    if (target) {
      setWalkFarm(target);
      setScreen("walk");
    }
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    Promise.all([get<QueueItem[]>("queue", []), get<Cached>("cache", { user: null, farmers: [], farms: [], syncedAt: null })]).then(([q, c]) => {
      setQueue(q);
      setCache(c);
      setReady(true);
    });
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);

  const saveQueue = useCallback(async (q: QueueItem[]) => {
    setQueue(q);
    await set("queue", q);
  }, []);

  const refresh = useCallback(async () => {
    const session = await api<Session>("/api/v1/auth/me");
    const [farmers, farms] = await Promise.all([api<Farmer[]>("/api/v1/farmers"), api<Farm[]>("/api/v1/farms?mapped=true")]);
    const next: Cached = {
      user: { name: session.user.name, organization: session.organization.name, canWrite: session.permissions.includes("records.write") },
      farmers: farmers.filter((f) => !f.anonymised_at).map((f) => ({ id: f.id, full_name: f.full_name, community: f.community })),
      farms: farms
        .filter((f) => f.polygon_ring)
        .map((f) => ({ id: f.id, name: f.name, farmer_name: f.farmer_name ?? null, ring: f.polygon_ring as [number, number][] })),
      syncedAt: new Date().toISOString(),
    };
    setCache(next);
    await set("cache", next);
  }, []);

  const sync = useCallback(async () => {
    if (syncing) return;
    setSyncing(true);
    setNote(null);
    try {
      let q = await get<QueueItem[]>("queue", []);
      const tried = new Set<string>();
      for (;;) {
        // oldest first, so a farm is sent after the farmer it belongs to
        const chunk = q.filter((it) => !tried.has(it.client_ref)).slice(0, 50);
        if (!chunk.length) break;
        chunk.forEach((c) => tried.add(c.client_ref));
        const res = await api<{ client_ref: string; status: string; detail?: string }[]>("/api/v1/sync", { body: { items: chunk.map(toPayload) } });
        const byRef = new Map(res.map((r) => [r.client_ref, r]));
        q = q.flatMap((it) => {
          const r = byRef.get(it.client_ref);
          if (!r) return [it];
          if (r.status === "error") return [{ ...it, error: r.detail || "Couldn't save" }];
          return [];
        });
        await saveQueue(q); // keep progress if the signal drops mid-way
      }
      await saveQueue(q);
      await refresh();
      setNeedsSignIn(false);
      setNote(q.length ? `${q.length} item${q.length === 1 ? "" : "s"} couldn't be saved. See below.` : "Everything is saved to Ala Trace.");
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setNeedsSignIn(true);
      else if (e instanceof ApiError && e.status === 403) setNote("Your role can't add farm records. Ask your admin.");
      else setNote("Couldn't reach Ala Trace. Your records are safe on this phone; try again when you have signal.");
    } finally {
      setSyncing(false);
    }
  }, [syncing, refresh, saveQueue]);

  // a farm mapped since this phone last synced: fetch it so it can be walked
  useEffect(() => {
    if (ready && online && walkFarm && cache.syncedAt && !cache.farms.some((f) => f.id === walkFarm)) refresh().catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, online, walkFarm]);

  // send automatically when signal comes back
  useEffect(() => {
    if (ready && online && (queue.length > 0 || !cache.syncedAt)) sync();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, online]);

  const add = async (item: QueueItem) => {
    const q = [...queue, item];
    await saveQueue(q);
    setScreen("home");
    setNote(online ? "Saved. Sending to Ala Trace…" : "Saved on this phone. It will be sent when you have signal.");
    if (online) setTimeout(sync, 50);
  };

  const farmerOptions = useMemo(
    () => [
      ...queue.filter((q) => q.kind === "farmer").map((q) => ({ key: `local:${q.client_ref}`, label: `${(q as { full_name: string }).full_name} (new, not sent yet)` })),
      ...cache.farmers.map((f) => ({ key: f.id, label: f.community ? `${f.full_name}, ${f.community}` : f.full_name })),
    ],
    [queue, cache.farmers],
  );
  const farmOptions = useMemo(
    () => [
      ...queue
        .filter((q): q is Extract<QueueItem, { kind: "farm" }> => q.kind === "farm")
        .map((q) => ({ key: `local:${q.client_ref}`, label: `${q.name || "Farm"} of ${q.farmer_label} (new)`, ring: q.polygon_ring })),
      ...cache.farms.map((f) => ({ key: f.id, label: [f.name || "Farm", f.farmer_name].filter(Boolean).join(" of "), ring: f.ring })),
    ],
    [queue, cache.farms],
  );

  if (!ready) return null;

  return (
    <main className="mx-auto min-h-screen max-w-md px-4 pb-16 pt-4">
      {screen === "home" && (
        <>
          <div className="mb-6 flex items-center justify-between">
            <Logo size={26} />
            <span role="status" aria-live="polite" className={cn("inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs", online ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-amber-200 bg-amber-50 text-amber-900")}>
              {online ? <Wifi className="h-3.5 w-3.5" /> : <CloudOff className="h-3.5 w-3.5" />}
              {online ? "Online" : "Offline"}
            </span>
          </div>
          <h1 className="font-display text-3xl font-semibold">Field kit</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {cache.user ? `${cache.user.name}, ${cache.user.organization}` : "Works without signal. Records are kept on this phone until they're sent."}
          </p>

          {needsSignIn || (!cache.user && online && !syncing) ? (
            <div className="mt-5 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
              Sign in once while you have signal, then this page works offline.{" "}
              <Link href="/login?next=/field" className="font-medium underline">
                Sign in
              </Link>
            </div>
          ) : null}
          {cache.user && !cache.user.canWrite && <p className="mt-5 text-sm text-red-700">Your role can view records but not add them. Ask your admin.</p>}

          <div className="mt-6 grid gap-3">
            {[
              { s: "farmer" as Screen, icon: UserPlus, t: "Register a farmer", b: "Name, ID and consent" },
              { s: "farm" as Screen, icon: MapPinned, t: "Map a farm", b: "Stand on each corner and tap" },
              { s: "walk" as Screen, icon: Footprints, t: "Walk a boundary", b: "Walk the edge with GPS, no signal needed" },
            ].map(({ s, icon: Icon, t, b }) => (
              <button
                key={s}
                type="button"
                onClick={() => setScreen(s)}
                className="flex min-h-[84px] items-center gap-4 rounded-xl border border-border bg-card px-4 text-left transition-colors hover:border-primary/40 hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring active:bg-accent"
              >
                <span className="flex h-12 w-12 flex-none items-center justify-center rounded-lg bg-primary/15 text-primary">
                  <Icon className="h-6 w-6" aria-hidden />
                </span>
                <span className="min-w-0">
                  <span className="block text-[17px] font-medium">{t}</span>
                  <span className="block text-sm text-muted-foreground">{b}</span>
                </span>
              </button>
            ))}
          </div>

          <section className="mt-8">
            <div className="flex items-center justify-between">
              <h2 className="font-medium">Waiting to send ({queue.length})</h2>
              <Button size="sm" variant="secondary" loading={syncing} disabled={!online} icon={<RefreshCw className="h-4 w-4" />} onClick={sync}>
                Send now
              </Button>
            </div>
            {note && <p className="mt-2 text-sm text-muted-foreground">{note}</p>}
            {queue.length === 0 ? (
              <p className="mt-3 flex items-center gap-2 text-sm text-muted-foreground">
                <CircleCheck className="h-4 w-4 text-emerald-600" /> Nothing waiting.
                {cache.syncedAt ? ` Last sent ${when(cache.syncedAt)}.` : ""}
              </p>
            ) : (
              <ul className="mt-3 divide-y divide-border rounded-lg border border-border">
                {queue.map((q) => (
                  <li key={q.client_ref} className="flex items-start gap-3 px-3 py-3 text-sm">
                    <div className="flex-1">
                      <p className="font-medium">
                        {q.kind === "farmer" ? `Farmer: ${q.full_name}` : q.kind === "farm" ? `Farm: ${q.name || "Farm"} of ${q.farmer_label}, ${q.area_hectares.toFixed(2)} ha` : `Walk: ${q.farm_label}, ${q.points.length} points`}
                      </p>
                      <p className="text-muted-foreground">Saved {when(q.saved_at)}</p>
                      {q.error && <p className="mt-1 text-red-700">{q.error}</p>}
                    </div>
                    {q.error && (
                      <button
                        aria-label="Remove"
                        className="flex h-10 w-10 items-center justify-center rounded-md border border-input"
                        onClick={() => window.confirm("Remove this item from the phone? It hasn't been saved to Ala Trace.") && saveQueue(queue.filter((x) => x.client_ref !== q.client_ref))}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
          <p className="mt-8 text-xs text-muted-foreground">
            Tip: use your browser menu and choose Add to home screen, so the field kit opens like an app.{" "}
            <Link href="/dashboard" className="underline">
              Back to the dashboard
            </Link>
          </p>
        </>
      )}
      {screen === "farmer" && <FarmerScreen onSave={add} onBack={() => setScreen("home")} />}
      {screen === "farm" && <FarmScreen farmers={farmerOptions} onSave={add} onBack={() => setScreen("home")} />}
      {screen === "walk" && <WalkScreen farms={farmOptions} initial={walkFarm} onSave={add} onBack={() => setScreen("home")} />}
    </main>
  );
}
