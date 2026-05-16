import { useEffect, useRef, useState } from "react";
import { AlertCircle, Bot, CheckCircle, Database, Send, User, X, Zap } from "lucide-react";
import { useAuthStore } from "../store/authStore";

// ── Types ─────────────────────────────────────────────────────────────────────

interface ToolIndicator {
  name: string;
  status: "running" | "done" | "error";
}

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  tools?: ToolIndicator[];
  isStreaming?: boolean;
  isError?: boolean;
}

// ── Constants ─────────────────────────────────────────────────────────────────

const TOOL_LABELS: Record<string, string> = {
  get_store_accuracy:      "Store accuracy",
  get_drift_summary:       "Drift alerts",
  get_recent_decisions:    "Agent decisions",
  get_model_status:        "Model registry",
  get_review_queue_status: "Review queue",
  get_kpi_summary:         "Business KPIs",
};

const SUGGESTIONS = [
  "Which stores have the worst forecast accuracy?",
  "Are there any active drift alerts?",
  "What has the agent been doing recently?",
  "What is the current champion model's MAPE?",
  "How many items are pending review?",
  "Give me a full system health summary.",
];

// ── Tool pill ─────────────────────────────────────────────────────────────────

function ToolPill({ tool }: { tool: ToolIndicator }) {
  const label = TOOL_LABELS[tool.name] ?? tool.name;
  const c =
    tool.status === "running"
      ? { bg: "rgba(56,189,248,0.1)", border: "rgba(56,189,248,0.25)", text: "#38BDF8" }
      : tool.status === "done"
      ? { bg: "rgba(52,211,153,0.08)", border: "rgba(52,211,153,0.2)", text: "#34D399" }
      : { bg: "rgba(248,113,113,0.08)", border: "rgba(248,113,113,0.2)", text: "#F87171" };

  return (
    <span
      style={{
        display: "inline-flex", alignItems: "center", gap: "4px",
        padding: "2px 7px", borderRadius: "20px",
        fontSize: "10px", fontWeight: 500, fontFamily: "Outfit, sans-serif",
        background: c.bg, border: `1px solid ${c.border}`, color: c.text,
      }}
    >
      {tool.status === "running" ? (
        <Database size={9} style={{ animation: "pulse 1s ease-in-out infinite" }} />
      ) : tool.status === "done" ? (
        <CheckCircle size={9} />
      ) : (
        <AlertCircle size={9} />
      )}
      {tool.status === "running" ? `Querying ${label}…` : label}
    </span>
  );
}

// ── Message bubble ────────────────────────────────────────────────────────────

function Bubble({ msg }: { msg: ChatMessage }) {
  function renderContent(text: string) {
    return text.split("\n").map((line, li, arr) => {
      const parts = line.split(/(\*\*[^*]+\*\*)/g);
      return (
        <span key={li}>
          {parts.map((p, pi) =>
            p.startsWith("**") && p.endsWith("**") ? (
              <strong key={pi} style={{ color: "#EBF4FF", fontWeight: 700 }}>{p.slice(2, -2)}</strong>
            ) : (
              <span key={pi}>{p}</span>
            )
          )}
          {li < arr.length - 1 && <br />}
        </span>
      );
    });
  }

  if (msg.role === "user") {
    return (
      <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", alignItems: "flex-start" }}>
        <div
          style={{
            maxWidth: "80%", padding: "8px 12px",
            borderRadius: "12px 12px 3px 12px",
            background: "linear-gradient(135deg, rgba(2,132,199,0.45), rgba(56,189,248,0.3))",
            border: "1px solid rgba(56,189,248,0.25)",
            color: "#EBF4FF", fontSize: "12px", lineHeight: 1.6, fontFamily: "Outfit, sans-serif",
          }}
        >
          {msg.content}
        </div>
        <div
          style={{
            width: "24px", height: "24px", borderRadius: "50%", flexShrink: 0, marginTop: "2px",
            background: "linear-gradient(135deg, #0284C7, #38BDF8)",
            display: "flex", alignItems: "center", justifyContent: "center",
          }}
        >
          <User size={11} color="white" />
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", gap: "8px", alignItems: "flex-start" }}>
      <div
        style={{
          width: "24px", height: "24px", borderRadius: "50%", flexShrink: 0, marginTop: "2px",
          background: "linear-gradient(135deg, #192D4A, #213557)",
          border: "1px solid #2C4470",
          display: "flex", alignItems: "center", justifyContent: "center",
        }}
      >
        <Bot size={11} color="#38BDF8" />
      </div>
      <div style={{ maxWidth: "84%", display: "flex", flexDirection: "column", gap: "5px" }}>
        {msg.tools && msg.tools.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: "4px" }}>
            {msg.tools.map((t, i) => <ToolPill key={i} tool={t} />)}
          </div>
        )}
        {(msg.content || msg.isStreaming) && (
          <div
            style={{
              padding: "8px 12px", borderRadius: "3px 12px 12px 12px",
              background: msg.isError ? "rgba(248,113,113,0.07)" : "#0D1828",
              border: `1px solid ${msg.isError ? "rgba(248,113,113,0.2)" : "#192D4A"}`,
              color: msg.isError ? "#F87171" : "#A0B8D8",
              fontSize: "12px", lineHeight: 1.65, fontFamily: "Outfit, sans-serif",
            }}
          >
            {msg.content ? renderContent(msg.content) : null}
            {msg.isStreaming && (
              <span
                style={{
                  display: "inline-block", width: "5px", height: "12px",
                  background: "#38BDF8", marginLeft: "2px", borderRadius: "1px",
                  animation: "pulse 0.8s ease-in-out infinite", verticalAlign: "text-bottom",
                }}
              />
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export default function FloatingChat() {
  const { token } = useAuthStore();
  const [isOpen, setIsOpen]       = useState(false);
  const [messages, setMessages]   = useState<ChatMessage[]>([]);
  const [input, setInput]         = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const bottomRef  = useRef<HTMLDivElement>(null);
  const inputRef   = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (isOpen) bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isOpen]);

  useEffect(() => {
    if (isOpen) setTimeout(() => inputRef.current?.focus(), 300);
  }, [isOpen]);

  function buildHistory() {
    return messages
      .filter((m) => !m.isStreaming)
      .map((m) => ({ role: m.role, content: m.content }));
  }

  async function sendMessage(text: string) {
    if (!text.trim() || isLoading) return;

    const history = buildHistory();
    setMessages((prev) => [...prev, { role: "user", content: text.trim() }]);
    setInput("");
    setIsLoading(true);
    setMessages((prev) => [...prev, { role: "assistant", content: "", tools: [], isStreaming: true }]);

    try {
      const response = await fetch("/api/v1/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ message: text.trim(), history }),
      });

      if (!response.ok || !response.body) throw new Error(`HTTP ${response.status}`);

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          const raw = line.slice(6).trim();
          if (!raw) continue;

          let event: { type: string; name?: string; content?: string; message?: string };
          try { event = JSON.parse(raw); } catch { continue; }

          setMessages((prev) => {
            const updated = [...prev];
            const last = { ...updated[updated.length - 1] };

            if (event.type === "tool_start") {
              last.tools = [...(last.tools ?? []), { name: event.name!, status: "running" }];
            } else if (event.type === "tool_end") {
              last.tools = (last.tools ?? []).map((t) =>
                t.name === event.name && t.status === "running" ? { ...t, status: "done" } : t
              );
            } else if (event.type === "token") {
              last.content = (last.content ?? "") + (event.content ?? "");
            } else if (event.type === "done") {
              last.isStreaming = false;
            } else if (event.type === "error") {
              last.isStreaming = false;
              last.isError = true;
              last.content = event.message ?? "An error occurred.";
            }

            updated[updated.length - 1] = last;
            return updated;
          });
        }
      }
    } catch {
      setMessages((prev) => {
        const updated = [...prev];
        updated[updated.length - 1] = {
          ...updated[updated.length - 1],
          isStreaming: false, isError: true,
          content: "Connection failed — check that the backend is running.",
        };
        return updated;
      });
    } finally {
      setIsLoading(false);
      if (isOpen) setTimeout(() => inputRef.current?.focus(), 50);
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(input); }
  }

  const isEmpty = messages.length === 0;

  return (
    <>

      {/* ── Chat panel ───────────────────────────────────────────────────── */}
      <div
        style={{
          position: "fixed", right: 0, top: 0, bottom: 0,
          width: "380px", zIndex: 150,
          display: "flex", flexDirection: "column",
          background: "linear-gradient(180deg, #080F1C 0%, #060B17 100%)",
          borderLeft: "1px solid #192D4A",
          boxShadow: "-8px 0 32px rgba(0,0,0,0.5)",
          transform: isOpen ? "translateX(0)" : "translateX(100%)",
          transition: "transform 0.3s cubic-bezier(0.4, 0, 0.2, 1)",
        }}
      >
        {/* Panel header */}
        <div
          style={{
            padding: "14px 16px", display: "flex", alignItems: "center", gap: "10px",
            borderBottom: "1px solid #101E33",
            background: "linear-gradient(90deg, rgba(2,132,199,0.06), transparent)",
          }}
        >
          <div
            style={{
              width: "30px", height: "30px", borderRadius: "9px", flexShrink: 0,
              background: "linear-gradient(135deg, #0284C7, #38BDF8)",
              boxShadow: "0 0 14px rgba(56,189,248,0.35)",
              display: "flex", alignItems: "center", justifyContent: "center",
            }}
          >
            <Bot size={15} color="white" />
          </div>
          <div style={{ flex: 1 }}>
            <p style={{ color: "#EBF4FF", fontWeight: 700, fontSize: "13px", margin: 0, letterSpacing: "-0.01em" }}>
              AI Analyst
            </p>
            <p style={{ color: "#3D5888", fontSize: "10px", margin: 0 }}>
              Live database access · gpt-4o-mini
            </p>
          </div>
          {messages.length > 0 && (
            <button
              onClick={() => setMessages([])}
              title="Clear conversation"
              style={{
                background: "transparent", border: "none", cursor: "pointer",
                color: "#3D5888", fontSize: "10px", padding: "4px 8px",
                borderRadius: "6px", fontFamily: "Outfit, sans-serif",
              }}
              onMouseEnter={(e) => ((e.currentTarget as HTMLButtonElement).style.color = "#7090BC")}
              onMouseLeave={(e) => ((e.currentTarget as HTMLButtonElement).style.color = "#3D5888")}
            >
              Clear
            </button>
          )}
          <button
            onClick={() => setIsOpen(false)}
            style={{
              width: "28px", height: "28px", borderRadius: "7px",
              background: "transparent", border: "1px solid #192D4A",
              cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "center",
              transition: "all 0.15s ease",
            }}
            onMouseEnter={(e) => {
              (e.currentTarget as HTMLButtonElement).style.background = "#0D1828";
              (e.currentTarget as HTMLButtonElement).style.borderColor = "#2C4470";
            }}
            onMouseLeave={(e) => {
              (e.currentTarget as HTMLButtonElement).style.background = "transparent";
              (e.currentTarget as HTMLButtonElement).style.borderColor = "#192D4A";
            }}
          >
            <X size={13} color="#5470A0" />
          </button>
        </div>

        {/* Messages */}
        <div
          style={{
            flex: 1, overflowY: "auto", padding: "16px",
            display: "flex", flexDirection: "column", gap: "14px",
          }}
        >
          {isEmpty ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "20px", paddingTop: "20px" }}>
              <p style={{ color: "#5470A0", fontSize: "12px", lineHeight: 1.65, textAlign: "center" }}>
                Ask me anything about your demand forecasting system — accuracy, drift, agent decisions, model performance.
              </p>
              <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    onClick={() => sendMessage(s)}
                    style={{
                      padding: "8px 12px", borderRadius: "8px", textAlign: "left",
                      border: "1px solid #192D4A", background: "#0A1221",
                      color: "#7090BC", fontSize: "11px", cursor: "pointer",
                      fontFamily: "Outfit, sans-serif", lineHeight: 1.4,
                      transition: "all 0.15s ease",
                    }}
                    onMouseEnter={(e) => {
                      (e.currentTarget as HTMLButtonElement).style.borderColor = "rgba(56,189,248,0.25)";
                      (e.currentTarget as HTMLButtonElement).style.color = "#A0B8D8";
                      (e.currentTarget as HTMLButtonElement).style.background = "rgba(56,189,248,0.04)";
                    }}
                    onMouseLeave={(e) => {
                      (e.currentTarget as HTMLButtonElement).style.borderColor = "#192D4A";
                      (e.currentTarget as HTMLButtonElement).style.color = "#7090BC";
                      (e.currentTarget as HTMLButtonElement).style.background = "#0A1221";
                    }}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg, i) => <Bubble key={i} msg={msg} />)
          )}
          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <div
          style={{
            padding: "10px 12px",
            borderTop: "1px solid #101E33",
            background: "rgba(13,24,40,0.6)",
          }}
        >
          <div
            style={{
              display: "flex", alignItems: "flex-end", gap: "8px",
              padding: "8px 10px", borderRadius: "10px",
              background: "#0A1221", border: "1px solid #192D4A",
            }}
          >
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about accuracy, drift, agent decisions…"
              disabled={isLoading}
              rows={1}
              style={{
                flex: 1, background: "transparent", border: "none", outline: "none",
                color: "#CDE0F2", fontSize: "12px", fontFamily: "Outfit, sans-serif",
                resize: "none", lineHeight: 1.6, maxHeight: "100px", overflowY: "auto",
                padding: 0, opacity: isLoading ? 0.5 : 1,
              }}
            />
            <button
              onClick={() => sendMessage(input)}
              disabled={!input.trim() || isLoading}
              style={{
                width: "28px", height: "28px", borderRadius: "7px", border: "none", flexShrink: 0,
                background: !input.trim() || isLoading ? "#192D4A" : "linear-gradient(135deg, #0284C7, #38BDF8)",
                cursor: !input.trim() || isLoading ? "not-allowed" : "pointer",
                display: "flex", alignItems: "center", justifyContent: "center",
                transition: "all 0.15s ease",
                boxShadow: !input.trim() || isLoading ? "none" : "0 0 10px rgba(56,189,248,0.4)",
              }}
            >
              {isLoading
                ? <Zap size={12} color="#3D5888" style={{ animation: "pulse 1s ease-in-out infinite" }} />
                : <Send size={12} color={!input.trim() ? "#3D5888" : "white"} />
              }
            </button>
          </div>
          <p style={{ color: "#3D5888", fontSize: "9px", textAlign: "center", marginTop: "6px" }}>
            Enter to send · Shift+Enter for new line
          </p>
        </div>
      </div>

      {/* ── Floating trigger button ───────────────────────────────────────── */}
      <button
        onClick={() => setIsOpen((o) => !o)}
        title={isOpen ? "Close AI Analyst" : "Open AI Analyst"}
        style={{
          position: "fixed", bottom: "24px", right: "24px", zIndex: 200,
          width: "52px", height: "52px", borderRadius: "50%", border: "none",
          cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "center",
          background: isOpen
            ? "linear-gradient(135deg, #192D4A, #213557)"
            : "linear-gradient(135deg, #0284C7, #38BDF8)",
          boxShadow: isOpen
            ? "0 2px 12px rgba(0,0,0,0.4)"
            : "0 0 0 0 rgba(56,189,248,0.4), 0 4px 16px rgba(0,0,0,0.4)",
          transition: "all 0.25s cubic-bezier(0.4, 0, 0.2, 1)",
          transform: "scale(1)",
          animation: !isOpen && !isLoading ? "chat-pulse 3s ease-in-out infinite" : "none",
        }}
        onMouseEnter={(e) => ((e.currentTarget as HTMLButtonElement).style.transform = "scale(1.08)")}
        onMouseLeave={(e) => ((e.currentTarget as HTMLButtonElement).style.transform = "scale(1)")}
      >
        {/* Loading ring */}
        {isLoading && (
          <span
            style={{
              position: "absolute", inset: "-4px", borderRadius: "50%",
              border: "2px solid transparent",
              borderTopColor: "#38BDF8",
              animation: "spin 0.8s linear infinite",
            }}
          />
        )}
        <div style={{ transition: "transform 0.2s ease", transform: isOpen ? "rotate(90deg)" : "rotate(0deg)" }}>
          {isOpen
            ? <X size={20} color="#7090BC" />
            : <Bot size={22} color="white" />
          }
        </div>
      </button>

      {/* ── Keyframes ────────────────────────────────────────────────────── */}
      <style>{`
        @keyframes chat-pulse {
          0%, 100% { box-shadow: 0 0 0 0 rgba(56,189,248,0.4), 0 4px 16px rgba(0,0,0,0.4); }
          50%       { box-shadow: 0 0 0 8px rgba(56,189,248,0), 0 4px 16px rgba(0,0,0,0.4); }
        }
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
      `}</style>
    </>
  );
}
