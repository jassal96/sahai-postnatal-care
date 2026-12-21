import { it, expect, vi, afterEach } from "vitest";
import { api, onUnauthorized } from "../services/api.js";

afterEach(() => vi.unstubAllGlobals());

it("keeps the worker session separate from the NFC request body", async () => {
  const send = vi.fn().mockResolvedValue(new Response("{}"));
  vi.stubGlobal("fetch", send);
  await api("/api/nfc/resolve", { method: "POST", token: "fixture", body: { token: "tag" } });
  const [, request] = send.mock.calls[0];
  expect(request.headers.Authorization).toBe("Bearer fixture");
  expect(JSON.parse(request.body)).toEqual({token: "tag"});
});

it("expires only the session associated with a 401", async () => {
  const expire = vi.fn();
  const stop = onUnauthorized("current", expire);
  vi.stubGlobal("fetch", vi.fn()
    .mockResolvedValueOnce(new Response("expired", { status: 401 }))
    .mockResolvedValueOnce(new Response("forbidden", { status: 403 }))
    .mockResolvedValueOnce(new Response("expired", { status: 401 })));
  await expect(api("/", { token: "previous" })).rejects.toThrow();
  await expect(api("/", { token: "current" })).rejects.toThrow();
  expect(expire).not.toHaveBeenCalled();
  await expect(api("/", { token: "current" })).rejects.toThrow();
  expect(expire).toHaveBeenCalledOnce();
  stop();
});
