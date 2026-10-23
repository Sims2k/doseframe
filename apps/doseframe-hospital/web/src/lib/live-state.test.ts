import { describe, expect, it } from "vitest";
import { current, empty, fail, previous, receive, start } from "./live-state";

type R = { status: "ok"; request_id: string; n: number };
const reply = (id: string, n: number): R => ({ status: "ok", request_id: id, n });

describe("live state", () => {
  it("does not export an earlier reply while the same inputs are being revalidated", () => {
    let s = receive(start(empty<R>(), "a", "k1"), reply("a", 1));
    s = start(s, "b", "k1");
    expect(current(s, "k1")).toBeNull();
    s = receive(s, reply("b", 2));
    expect(current(s, "k1")?.n).toBe(2);
  });

  it("shows a result only for the inputs it belongs to", () => {
    let s = start(empty<R>(), "a", "k1");
    s = receive(s, reply("a", 1));
    expect(current(s, "k1")?.n).toBe(1);
    expect(current(s, "k2")).toBeNull();
    expect(previous(s, "k2")?.n).toBe(1);
  });

  it("ignores a stale reply that arrives after a newer request despite cancellation (AT-29)", () => {
    let s = start(empty<R>(), "a", "k1");
    s = start(s, "b", "k2");
    s = receive(s, reply("b", 2));
    s = receive(s, reply("a", 1));
    expect(current(s, "k2")?.n).toBe(2);
  });

  it("treats a reply without the expected id as an error, not as current (AT-29)", () => {
    let s = start(empty<R>(), "a", "k1");
    s = receive(s, { status: "ok", n: 9 });
    expect(current(s, "k1")).toBeNull();
    expect(s.error).toBe("malformed_reply");
  });

  it("drops the current result on invalid input and on failure (AT-30)", () => {
    let s = receive(start(empty<R>(), "a", "k1"), reply("a", 1));
    expect(current(s, null)).toBeNull();
    s = fail(start(s, "b", "k1"), "b", "network");
    expect(current(s, "k1")).toBeNull();
    expect(s.error).toBe("network");
  });

  it("a blocked reply is current but carries no numbers", () => {
    let s = start(empty<{ status: "blocked"; request_id: string }>(), "a", "k1");
    s = receive(s, { status: "blocked", request_id: "a" });
    expect(current(s, "k1")?.status).toBe("blocked");
  });

  it("a malformed reply while a newer request is pending does not hide the newer reply (I1)", () => {
    let s = start(empty<R>(), "a", "k1");
    s = start(s, "b", "k2");
    s = receive(s, { status: "ok", n: 9 });
    expect(s.error).toBe("malformed_reply");
    s = receive(s, reply("b", 2));
    expect(current(s, "k2")?.n).toBe(2);
    expect(s.error).toBeNull();
  });

  it("a stale failure does not clear the pending request (I1)", () => {
    let s = start(empty<R>(), "a", "k1");
    s = start(s, "b", "k2");
    s = fail(s, "a", "network");
    expect(s.error).toBeNull();
    s = receive(s, reply("b", 2));
    expect(current(s, "k2")?.n).toBe(2);
  });

  it("a stray malformed reply with nothing pending changes nothing", () => {
    let s = receive(start(empty<R>(), "a", "k1"), reply("a", 1));
    s = receive(s, { status: "ok", n: 9 });
    expect(s.error).toBeNull();
    expect(current(s, "k1")?.n).toBe(1);
  });
});
