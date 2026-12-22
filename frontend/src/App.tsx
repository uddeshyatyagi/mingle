import { useEffect, useState } from "react";
import {
  API_BASE_URL,
  patchConversation,
  submitSuggestionFeedback,
  updateSuggestionSelection,
  createMemory,
  deleteMemory,
  getMemories,
  getStyle,
  updateMemory,
  updateStyle,
  renameConversation,
  deleteConversation,
  previewChatImport,
  previewScreenshotImport,
  confirmConversationImport,
  getCurrentUser,
  requestOtp,
  verifyOtp,
  logout,
  getUsage,
  updateProfile,
  createPaymentOrder,
  verifyPayment,
  googleLoginUrl,
  appleLoginUrl,
  type AuthUser,
  type UsageStatus,
  type MemoryItem,
  type StyleProfile,
} from "./api";

type Suggestion = {
  id: string;
  category: string;
  text: string;
  selected: boolean;
  evaluation: Record<string, unknown>;
};

type Pick = {
  category: string;
  text: string;
  reason: string;
};

type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  suggestions: Suggestion[];
  translation: string | null;
  analysis: string | null;
  my_pick: Pick | null;
  runner_up: Pick | null;
  golden_rules: string[] | null;
};

type Conversation = {
  id: string;
  title: string;
  objective: string;
  preferences: Record<string, unknown>;
  messages: Message[];
  progress_status: string;
  progress_confidence: number;
  progress_explanation: string;
  progress_milestone: string;
};


export function App() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [active, setActive] = useState<Conversation | null>(null);
  const [message, setMessage] = useState("");
  const [objective, setObjective] = useState("Build rapport");
  const [style, setStyle] = useState("Warm and concise");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [styleProfile, setStyleProfile] = useState<StyleProfile | null>(null);
  const [memoryDraft, setMemoryDraft] = useState("");
  const [importOpen, setImportOpen] = useState(false);
  const [importText, setImportText] = useState("");
  const [importPreview, setImportPreview] = useState<Array<{ role: "user" | "person"; content: string }>>([]);
  const [conversationMenuId, setConversationMenuId] = useState<string | null>(null);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameDraft, setRenameDraft] = useState("");
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [usage, setUsage] = useState<UsageStatus | null>(null);
  const [otpChannel, setOtpChannel] = useState<"email" | "phone">("email");
  const [otpRecipient, setOtpRecipient] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [otpRequested, setOtpRequested] = useState(false);

  async function loadConversations() {
    const response = await fetch(`${API_BASE_URL}/conversations`, { credentials: "include" });
    if (!response.ok) throw new Error("Could not load conversations");
    const items = (await response.json()) as Conversation[];
    setConversations(items);
    if (!active && items.length) setActive(items[0]);
  }

  useEffect(() => {
    getCurrentUser()
      .then(async (user) => {
        setAuthUser(user);
        if (user) {
          const usageStatus = await getUsage();
          setUsage(usageStatus);
        }
      })
      .catch((exc) => setError(exc instanceof Error ? exc.message : "Could not load authentication"))
      .finally(() => setAuthLoading(false));
  }, []);

  useEffect(() => {
    if (!authUser) return;
    loadConversations().catch((exc) => setError(String(exc)));
  }, [authUser]);

  useEffect(() => {
    if (!active) return;
    Promise.all([getMemories(active.id), getStyle(active.id)])
      .then(([personMemories, personStyle]) => {
        setMemories(personMemories);
        setStyleProfile(personStyle);
      })
      .catch((exc) => setError(exc instanceof Error ? exc.message : "Could not load personalization"));
  }, [active?.id]);

  async function createConversation() {
    setError("");
    const response = await fetch(`${API_BASE_URL}/conversations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        objective,
        preferences: { style },
      }),
    });
    if (!response.ok) {
      setError("Could not create conversation");
      return;
    }
    const conversation = (await response.json()) as Conversation;
    setConversations((items) => [conversation, ...items]);
    setActive(conversation);
  }

  async function openConversation(id: string) {
    const response = await fetch(`${API_BASE_URL}/conversations/${id}`, { credentials: "include" });
    if (!response.ok) return;
    const conversation = (await response.json()) as Conversation;
    setActive(conversation);
    setObjective(conversation.objective);
  }

  function beginRename(conversation: Conversation) {
    setConversationMenuId(null);
    setRenamingId(conversation.id);
    setRenameDraft(conversation.title);
  }

  async function saveRename(conversationId: string) {
    const title = renameDraft.trim();
    if (!title) {
      setError("Conversation name cannot be empty");
      return;
    }
    try {
      await renameConversation(conversationId, title);
      setConversations((items) => items.map((item) =>
        item.id === conversationId ? { ...item, title } : item
      ));
      setActive((current) => current?.id === conversationId ? { ...current, title } : current);
      setRenamingId(null);
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not rename conversation");
    }
  }

  async function removeConversation(conversationId: string) {
    const conversation = conversations.find((item) => item.id === conversationId);
    if (!window.confirm(`Delete "${conversation?.title ?? "this conversation"}"? This removes its messages and memories.`)) {
      return;
    }
    try {
      await deleteConversation(conversationId);
      setConversationMenuId(null);
      setConversations((items) => {
        const remaining = items.filter((item) => item.id !== conversationId);
        if (active?.id === conversationId) {
          setActive(remaining[0] ?? null);
          if (remaining[0]) setObjective(remaining[0].objective);
        }
        return remaining;
      });
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not delete conversation");
    }
  }

  async function updateSettings(): Promise<boolean> {
    if (!active) return false;
    try {
      await patchConversation(active.id, { objective, preferences: { style } });
      return true;
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not save preferences");
      return false;
    }
  }

  async function generate() {
    if (!active || !message.trim()) return;
    setLoading(true);
    setError("");
    const settingsSaved = await updateSettings();
    if (!settingsSaved) {
      setLoading(false);
      return;
    }
    const response = await fetch(`${API_BASE_URL}/conversations/${active.id}/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ content: message.trim() }),
    });
    if (!response.ok) {
      const detail = await response.json();
      setError(detail.detail || "Generation failed");
      setLoading(false);
      return;
    }
    const result = await response.json();
    setActive((current) => current ? {
      ...current,
      objective,
      preferences: { style },
      messages: [
        ...current.messages,
        {
          ...result.message,
          suggestions: result.suggestions,
        },
      ],
    } : current);
    setMessage("");
    setLoading(false);
    try {
      setUsage(await getUsage());
    } catch {
      // Usage UI refresh is best-effort; generation state remains authoritative from API.
    }
  }

  async function toggleSelection(suggestion: Suggestion) {
    if (!active) return;
    try {
      await updateSuggestionSelection(suggestion.id, !suggestion.selected);
      setError("");
      setActive({
        ...active,
        messages: active.messages.map((item) => ({
          ...item,
          suggestions: item.suggestions.map((candidate) =>
            candidate.id === suggestion.id
              ? { ...candidate, selected: !candidate.selected }
              : candidate
          ),
        })),
      });
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not update selection");
    }
  }

  async function copySuggestion(text: string) {
    await navigator.clipboard.writeText(text);
  }

  async function feedback(suggestion: Suggestion, rating: number) {
    try {
      await submitSuggestionFeedback(suggestion.id, rating);
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not submit feedback");
    }
  }

  async function addMemory() {
    if (!active || !memoryDraft.trim()) return;
    try {
      const memory = await createMemory(active.id, memoryDraft.trim());
      setMemories((items) => [memory, ...items]);
      setMemoryDraft("");
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not save memory");
    }
  }

  async function editMemory(memory: MemoryItem) {
    const content = window.prompt("Edit memory", memory.content);
    if (!active || content === null || !content.trim()) return;
    try {
      const updated = await updateMemory(active.id, memory.id, content.trim());
      setMemories((items) => items.map((item) => item.id === memory.id ? updated : item));
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not edit memory");
    }
  }

  async function removeMemory(memory: MemoryItem) {
    if (!active) return;
    try {
      await deleteMemory(active.id, memory.id);
      setMemories((items) => items.filter((item) => item.id !== memory.id));
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not delete memory");
    }
  }

  async function saveStyle() {
    if (!active || !styleProfile) return;
    try {
      const saved = await updateStyle(active.id, styleProfile);
      setStyleProfile(saved);
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not save style");
    }
  }

  async function previewChat() {
    if (!active || !importText.trim()) return;
    try {
      const preview = await previewChatImport(active.id, importText);
      setImportPreview(preview.messages);
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not parse chat");
    }
  }

  async function importScreenshots(files: FileList | null) {
    if (!active || !files?.length) return;
    try {
      const screenshots = await Promise.all(
        Array.from(files).map((file) => new Promise<string>((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(String(reader.result));
          reader.onerror = () => reject(reader.error);
          reader.readAsDataURL(file);
        })),
      );
      const preview = await previewScreenshotImport(active.id, screenshots);
      setImportPreview(preview.messages);
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not extract screenshots");
    }
  }

  async function confirmImport() {
    if (!active || !importPreview.length) return;
    try {
      await confirmConversationImport(active.id, importPreview);
      const conversation = await fetch(`${API_BASE_URL}/conversations/${active.id}`, { credentials: "include" }).then((response) => response.json());
      setActive(conversation);
      setImportOpen(false);
      setImportPreview([]);
      setImportText("");
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not import conversation");
    }
  }

  async function handleOtpRequest() {
    try {
      await requestOtp(otpChannel, otpRecipient);
      setOtpRequested(true);
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not send verification code");
    }
  }

  async function handleOtpVerify() {
    try {
      const user = await verifyOtp(otpChannel, otpRecipient, otpCode);
      setAuthUser(user);
      setUsage(await getUsage());
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not verify code");
    }
  }

  async function handleLogout() {
    try {
      await logout();
      setAuthUser(null);
      setUsage(null);
      setConversations([]);
      setActive(null);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not logout");
    }
  }

  async function handleProfileEdit() {
    const name = window.prompt("Profile name", authUser?.name || "");
    if (!name?.trim()) return;
    try {
      const updated = await updateProfile({ name: name.trim() });
      setAuthUser(updated);
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not update profile");
    }
  }

  async function handleSubscription() {
    try {
      const order = await createPaymentOrder();
      if (!(window as any).Razorpay) {
        setError("Razorpay hosted checkout is not loaded. Configure the key and add the gateway script.");
        return;
      }
      const checkout = new (window as any).Razorpay({
        key: order.key_id,
        amount: order.amount_paise,
        currency: order.currency,
        name: "Mingle AI",
        description: "Mingle AI 30-day subscription",
        order_id: order.order_id,
        handler: async (payment: any) => {
          try {
            await verifyPayment({
              razorpay_order_id: payment.razorpay_order_id,
              razorpay_payment_id: payment.razorpay_payment_id,
              razorpay_signature: payment.razorpay_signature,
            });
            setUsage(await getUsage());
            setError("");
          } catch (exc) {
            setError(exc instanceof Error ? exc.message : "Payment verification failed");
          }
        },
      });
      checkout.open();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not start subscription payment");
    }
  }

  if (authLoading) {
    return <main className="auth-screen"><div className="auth-card">Loading Mingle AI...</div></main>;
  }

  if (!authUser) {
    return (
      <main className="auth-screen">
        <div className="auth-card">
          <h1>Mingle AI</h1>
          <p>Passwordless sign-in</p>
          {error && <div className="auth-error">{error}</div>}
          <div className="auth-tabs">
            <button className={otpChannel === "email" ? "active" : ""} onClick={() => { setOtpChannel("email"); setOtpRequested(false); }}>Email OTP</button>
            <button className={otpChannel === "phone" ? "active" : ""} onClick={() => { setOtpChannel("phone"); setOtpRequested(false); }}>Phone OTP</button>
          </div>
          <input
            value={otpRecipient}
            onChange={(event) => setOtpRecipient(event.target.value)}
            placeholder={otpChannel === "email" ? "Email address" : "+91 phone number"}
          />
          {!otpRequested ? (
            <button className="auth-primary" onClick={handleOtpRequest} disabled={!otpRecipient.trim()}>
              Send verification code
            </button>
          ) : (
            <>
              <input
                value={otpCode}
                onChange={(event) => setOtpCode(event.target.value)}
                placeholder="6-digit code"
                maxLength={6}
              />
              <button className="auth-primary" onClick={handleOtpVerify} disabled={otpCode.length !== 6}>
                Verify and continue
              </button>
              <button className="auth-secondary" onClick={handleOtpRequest}>Resend code</button>
            </>
          )}
          <div className="auth-divider">or continue with</div>
          <button className="auth-provider" onClick={() => { window.location.href = googleLoginUrl(); }}>Continue with Google</button>
          <button className="auth-provider apple" onClick={() => { window.location.href = appleLoginUrl(); }}>Continue with Apple</button>
        </div>
      </main>
    );
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">Mingle AI</div>
        {usage && (
          <div className="usage-card">
            {usage.subscription_status === "active" ? (
              <>
                <strong>Subscription active</strong>
                <small>{usage.subscription_active_until ? new Date(usage.subscription_active_until).toLocaleDateString() : ""}</small>
              </>
            ) : (
              <>
                <strong>{usage.free_words_remaining} free words left</strong>
                <div className="usage-bar"><span style={{ width: `${Math.max(0, usage.free_words_remaining)}%` }} /></div>
                {!usage.generation_allowed && (
                  <button onClick={handleSubscription}>Subscribe ₹{usage.price_inr}</button>
                )}
              </>
            )}
          </div>
        )}
        {authUser && (
          <div className="profile-card">
            <strong>{authUser.name}</strong>
            <small>{authUser.email || authUser.phone || authUser.auth_provider}</small>
            <button onClick={handleProfileEdit}>Edit profile</button>
            <button onClick={handleLogout}>Logout</button>
          </div>
        )}
        <button className="new-button" onClick={createConversation}>+ New conversation</button>
        <div className="conversation-list">
          {conversations.map((conversation) => (
            <div className="conversation-row" key={conversation.id}>
              {renamingId === conversation.id ? (
                <div className="sidebar-rename">
                  <input
                    value={renameDraft}
                    onChange={(event) => setRenameDraft(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") saveRename(conversation.id);
                      if (event.key === "Escape") setRenamingId(null);
                    }}
                    autoFocus
                  />
                  <button onClick={() => saveRename(conversation.id)}>Save</button>
                </div>
              ) : (
                <>
                  <button
                    className={active?.id === conversation.id ? "conversation active" : "conversation"}
                    onClick={() => openConversation(conversation.id)}
                  >
                    {conversation.title}
                  </button>
                  <button
                    className="conversation-menu-button"
                    aria-label={`Conversation menu for ${conversation.title}`}
                    onClick={() => setConversationMenuId((current) => current === conversation.id ? null : conversation.id)}
                  >
                    ⋮
                  </button>
                  {conversationMenuId === conversation.id && (
                    <div className="conversation-menu">
                      <button onClick={() => beginRename(conversation)}>Rename</button>
                      <button className="delete" onClick={() => removeConversation(conversation.id)}>Delete</button>
                    </div>
                  )}
                </>
              )}
            </div>
          ))}
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div>
            <div className="eyebrow">Conversation</div>
            {active && renamingId === active.id ? (
              <div className="header-rename">
                <input
                  value={renameDraft}
                  onChange={(event) => setRenameDraft(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") saveRename(active.id);
                    if (event.key === "Escape") setRenamingId(null);
                  }}
                  autoFocus
                />
                <button onClick={() => saveRename(active.id)}>Save</button>
              </div>
            ) : (
              <div className="header-title">
                <h1>{active?.title || "Start a conversation"}</h1>
                {active && <button onClick={() => beginRename(active)} aria-label="Rename conversation">Rename</button>}
              </div>
            )}
          </div>
          <label>
            Objective
            <select value={objective} onChange={(event) => setObjective(event.target.value)}>
              <option>Build rapport</option>
              <option>Get a date</option>
              <option>Move to texting</option>
              <option>Reconnect naturally</option>
              <option>Keep the conversation going</option>
            </select>
          </label>
          {active && (
            <div className={`progress-card ${active.progress_status.toLowerCase()}`}>
              <div className="progress-heading">
                <strong>{active.progress_status}</strong>
                <span>{active.progress_confidence}%</span>
              </div>
              <div className="progress-bar">
                <span style={{ width: `${active.progress_confidence}%` }} />
              </div>
              <small>{active.progress_milestone}</small>
            </div>
          )}
          <button className="import-button" onClick={() => setImportOpen(true)} disabled={!active}>
            Import chat
          </button>
        </header>

        <div className="content">
          <div className="chat-column">
            <div className="history">
            {!active?.messages.length && (
              <div className="empty">Paste the latest message you received to generate replies.</div>
            )}
            {active?.messages.map((item) => (
              <div className="message-block" key={item.id}>
                <div className="received-message">
                  <span>She said</span>
                  <p>{item.content}</p>
                  {item.translation && (
                    <p className="translation"><strong>Translation:</strong> {item.translation}</p>
                  )}
                </div>
                {item.analysis && (
                  <section className="coach-section">
                    <h2>Analysis</h2>
                    <p>{item.analysis}</p>
                  </section>
                )}
                {item.suggestions.length > 0 && (
                  <section className="coach-section">
                    <h2>Options</h2>
                    <div className="options-table" role="table" aria-label="Reply options">
                      {item.suggestions.map((suggestion) => (
                        <div
                          className={suggestion.selected ? "option-row selected" : "option-row"}
                          role="row"
                          key={suggestion.id}
                        >
                          <div className="option-category" role="cell">{suggestion.category}</div>
                          <div className="option-text" role="cell">{suggestion.text}</div>
                          <div className="option-actions" role="cell">
                            <button onClick={() => copySuggestion(suggestion.text)}>Copy</button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </section>
                )}
                {(item.my_pick || item.runner_up || (item.golden_rules ?? []).length > 0) && (
                  <section className="recommendations">
                    {item.my_pick && (
                      <div className="coach-section pick">
                        <h2>My pick</h2>
                        <p><strong>{item.my_pick.category}</strong> — {item.my_pick.text}</p>
                        <p className="reason">{item.my_pick.reason}</p>
                      </div>
                    )}
                    {item.runner_up && (
                      <div className="coach-section runner-up">
                        <h2>Runner-up</h2>
                        <p><strong>{item.runner_up.category}</strong> — {item.runner_up.text}</p>
                        <p className="reason">{item.runner_up.reason}</p>
                      </div>
                    )}
                    {(item.golden_rules ?? []).length > 0 && (
                      <div className="coach-section golden-rule">
                        <h2>Golden Rule</h2>
                        <ul>
                          {(item.golden_rules ?? []).map((rule, index) => (
                            <li key={`${item.id}-${index}`}>{rule}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </section>
                )}
              </div>
            ))}
          </div>
            <div className="composer">
              {error && <div className="error">{error}</div>}
              <textarea
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                placeholder="Paste their latest message..."
                disabled={!active}
              />
              <button onClick={generate} disabled={!active || loading || !message.trim()}>
                {loading ? "Generating..." : "Generate replies"}
              </button>
            </div>
          </div>

          <aside className="preferences">
            <h2>Personalization</h2>
            <label>
              Communication style
              <textarea value={style} onChange={(event) => setStyle(event.target.value)} />
            </label>
            <button onClick={updateSettings} disabled={!active}>Save preferences</button>
            {styleProfile && (
              <div className="style-editor">
                <h3>Reply style</h3>
                <label>Language
                  <select value={styleProfile.language} onChange={(event) => setStyleProfile({ ...styleProfile, language: event.target.value })}>
                    <option>English</option><option>Hindi</option><option>Hinglish</option><option>Mixed</option>
                  </select>
                </label>
                <label>Sentence length
                  <select value={styleProfile.sentence_length} onChange={(event) => setStyleProfile({ ...styleProfile, sentence_length: event.target.value })}>
                    <option>Short</option><option>Medium</option><option>Long</option>
                  </select>
                </label>
                <label>Emoji usage
                  <select value={styleProfile.emoji_usage} onChange={(event) => setStyleProfile({ ...styleProfile, emoji_usage: event.target.value })}>
                    <option>None</option><option>Occasional</option><option>Frequent</option>
                  </select>
                </label>
                <label>Humour
                  <input value={styleProfile.humor_style} onChange={(event) => setStyleProfile({ ...styleProfile, humor_style: event.target.value })} />
                </label>
                <label>Flirting
                  <input value={styleProfile.flirting_style} onChange={(event) => setStyleProfile({ ...styleProfile, flirting_style: event.target.value })} />
                </label>
                <button onClick={saveStyle} disabled={!active}>Save reply style</button>
              </div>
            )}
            <div className="memory-editor">
              <h3>Person memories</h3>
              <input
                value={memoryDraft}
                onChange={(event) => setMemoryDraft(event.target.value)}
                placeholder="Add an important detail"
              />
              <button onClick={addMemory} disabled={!memoryDraft.trim()}>Add memory</button>
              {memories.map((memory) => (
                <div className="memory-row" key={memory.id}>
                  <span><strong>{memory.category}</strong> · {memory.content}</span>
                  <div>
                    <button onClick={() => editMemory(memory)}>Edit</button>
                    <button onClick={() => removeMemory(memory)}>Delete</button>
                  </div>
                </div>
              ))}
            </div>
          </aside>
        </div>

      </section>
      {importOpen && (
        <div className="import-overlay" role="dialog" aria-modal="true">
          <div className="import-modal">
            <div className="import-heading">
              <h2>Import conversation</h2>
              <button onClick={() => setImportOpen(false)}>Close</button>
            </div>
            <div className="import-columns">
              <div>
                <h3>Copy-paste chat</h3>
                <textarea
                  value={importText}
                  onChange={(event) => setImportText(event.target.value)}
                  placeholder={"Me: Hi\nPerson: Hey, how was your day?"}
                />
                <button onClick={previewChat} disabled={!importText.trim()}>Review chat</button>
              </div>
              <div>
                <h3>Upload screenshots</h3>
                <input type="file" accept="image/*" multiple onChange={(event) => importScreenshots(event.target.files)} />
                <small>OCR is processed locally with Tesseract.</small>
              </div>
            </div>
            {importPreview.length > 0 && (
              <div className="import-preview">
                <h3>Review extracted messages</h3>
                {importPreview.map((item, index) => (
                  <div className="import-row" key={index}>
                    <select
                      value={item.role}
                      onChange={(event) => setImportPreview((items) => items.map((row, rowIndex) =>
                        rowIndex === index ? { ...row, role: event.target.value as "user" | "person" } : row
                      ))}
                    >
                      <option value="user">Me</option>
                      <option value="person">Person</option>
                    </select>
                    <input
                      value={item.content}
                      onChange={(event) => setImportPreview((items) => items.map((row, rowIndex) =>
                        rowIndex === index ? { ...row, content: event.target.value } : row
                      ))}
                    />
                  </div>
                ))}
                <button className="confirm-import" onClick={confirmImport}>Confirm and import</button>
              </div>
            )}
          </div>
        </div>
      )}
    </main>
  );
}
