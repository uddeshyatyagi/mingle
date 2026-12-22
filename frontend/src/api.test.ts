import { afterEach, describe, expect, it, vi } from "vitest";

import {
  getCurrentUser,
  getUsage,
  requestOtp,
  verifyOtp,
  deleteConversation,
  renameConversation,
  submitSuggestionFeedback,
  updateSuggestionSelection,
} from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("suggestion actions", () => {
  it("updates selection only through a successful API response", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: "one", selected: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    ));

    await expect(updateSuggestionSelection("one", true)).resolves.toBeUndefined();
  });

  it("rejects a failed selection response", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Suggestion not found" }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      }),
    ));

    await expect(updateSuggestionSelection("missing", true)).rejects.toThrow(
      "Suggestion not found",
    );
  });

  it("rejects a failed Helpful response", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Could not save feedback" }), {
        status: 500,
        headers: { "Content-Type": "application/json" },
      }),
    ));

    await expect(submitSuggestionFeedback("one", 5)).rejects.toThrow(
      "Could not save feedback",
    );
  });

  it("returns null when the session is unauthenticated", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Authentication required" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      }),
    ));
    await expect(getCurrentUser()).resolves.toBeNull();
  });

  it("requests and verifies email OTP", async () => {
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({
        channel: "email",
        masked_recipient: "te***@example.com",
        expires_in_seconds: 60,
        resend_in_seconds: 30,
      }), { status: 200, headers: { "Content-Type": "application/json" } }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        id: "one",
        name: "Test",
        email: "test@example.com",
        phone: null,
        avatar_url: null,
        auth_provider: "email_otp",
      }), { status: 200, headers: { "Content-Type": "application/json" } })),
    );
    await expect(requestOtp("email", "test@example.com")).resolves.toHaveProperty("expires_in_seconds", 60);
    await expect(verifyOtp("email", "test@example.com", "123456")).resolves.toHaveProperty("email", "test@example.com");
  });

  it("loads usage status", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({
        free_words_remaining: 100,
        subscription_status: "inactive",
        subscription_active_until: null,
        price_inr: 100,
        duration_days: 30,
        generation_allowed: true,
      }), { status: 200, headers: { "Content-Type": "application/json" } }),
    ));
    await expect(getUsage()).resolves.toMatchObject({ free_words_remaining: 100, generation_allowed: true });
  });

  it("renames a conversation through the API", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: "one", title: "Renamed person" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    ));
    await expect(renameConversation("one", "Renamed person")).resolves.toMatchObject({
      id: "one",
      title: "Renamed person",
    });
  });

  it("rejects failed conversation deletion", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Conversation not found" }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      }),
    ));
    await expect(deleteConversation("missing")).rejects.toThrow("Conversation not found");
  });
});
