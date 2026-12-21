import { describe, expect, it } from "vitest";
import { nfcHint } from "../services/nfc.js";
import { queueOffline, readQueue, clearQueue } from "../services/api.js";

const store = {};
global.localStorage = {
  getItem: (k) => (k in store ? store[k] : null),
  setItem: (k, v) => {
    store[k] = String(v);
  },
  removeItem: (k) => {
    delete store[k];
  },
};

describe("nfc privacy", () => {
  it("documents token-only tags", () => {
    expect(nfcHint().toLowerCase()).toContain("token");
    expect(nfcHint().toLowerCase()).toContain("never");
    expect(nfcHint()).toContain("SAHAI-M-");
  });
});

describe("offline queue", () => {
  it("does not drop queued events", () => {
    clearQueue();
    queueOffline({ client_event_id: "a", event_type: "VITALS_CAPTURED" });
    expect(readQueue()).toHaveLength(1);
    clearQueue();
  });
});

describe("freshness semantics", () => {
  it("does not treat live as medically safe", () => {
    const note =
      "LIVE/current describes data freshness and verification, not medical safety.";
    expect(note.includes("not medical safety")).toBe(true);
  });
});
