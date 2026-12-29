import assert from "node:assert/strict";
import { test } from "node:test";
import { canSign, labelUrl } from "./bench.ts";

test("a stopped bottle can never be signed", () => {
  assert.equal(canSign("stop", "AM", "looked fine to me"), false);
});

test("a hand check needs a note", () => {
  assert.equal(canSign("check", "AM", "  "), false);
  assert.equal(canSign("check", "AM", "read the code off the carton"), true);
});

test("a match needs initials", () => {
  assert.equal(canSign("match", "", ""), false);
  assert.equal(canSign("match", "AM", ""), true);
});

test("label pictures carry the damage", () => {
  assert.equal(labelUrl({ ndc: "1", damage: "torn", name: "", strength: "", form: "" }), "/api/label/1?damage=torn");
});
