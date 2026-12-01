/* The field kit's offline storage: a tiny key-value store in IndexedDB.
   Holds the queue of records waiting to sync and a copy of the farmers and
   farms the agent may need while offline. Survives closing the browser. */

const DB = "ala-field";
const STORE = "kv";

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function get<T>(key: string, fallback: T): Promise<T> {
  const db = await open();
  return new Promise((resolve, reject) => {
    const req = db.transaction(STORE, "readonly").objectStore(STORE).get(key);
    req.onsuccess = () => resolve((req.result as T) ?? fallback);
    req.onerror = () => reject(req.error);
  });
}

export async function set<T>(key: string, value: T): Promise<void> {
  const db = await open();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).put(value, key);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export function newRef(): string {
  const a = new Uint8Array(16);
  crypto.getRandomValues(a);
  return Array.from(a, (b) => b.toString(16).padStart(2, "0")).join("");
}

export type GpsPoint = { lat: number; lon: number; t: string; accuracy_m: number | null };

export type QueueItem =
  | {
      kind: "farmer";
      client_ref: string;
      full_name: string;
      phone_number: string | null;
      national_id_number: string | null;
      community: string | null;
      state: string | null;
      consent_method: string | null;
      consent_given_at: string | null;
      saved_at: string;
      error?: string;
    }
  | {
      kind: "farm";
      client_ref: string;
      name: string | null;
      farmer_id: string | null;
      farmer_client_ref: string | null;
      farmer_label: string;
      polygon_ring: [number, number][];
      area_hectares: number;
      saved_at: string;
      error?: string;
    }
  | {
      kind: "walk";
      client_ref: string;
      farm_id: string | null;
      farm_client_ref: string | null;
      farm_label: string;
      points: GpsPoint[];
      saved_at: string;
      error?: string;
    };

export type CachedFarmer = { id: string; full_name: string; community: string | null };
export type CachedFarm = { id: string; name: string | null; farmer_name: string | null; ring: [number, number][] };
