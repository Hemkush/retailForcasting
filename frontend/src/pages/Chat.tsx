import { useEffect, useRef, useState } from "react";
import { Bot, Send, User, Zap, Database, CheckCircle, AlertCircle } from "lucide-react";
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
  get_store_accuracy:    "Store accuracy",
  get_drift_summary:     "Drift alerts",
  get_recent_decisions:  "Agent decisions",
  get_model_status:      "Model registry",
  get_review_queue_status: "Review queue",
  get_kpi_summary:       "Business KPIs",
};

const SUGGESTIONS = [
  "Which stores have the worst forecast accuracy?",
  "Are there any active drift alerts right now?",
  "What has the autonomous agent been doing in the last 30 days?",
  "What is the current champion model's performance?",
  "How many items are pending in the review queue?",
  "Give me a full system health summary.",
];

// ── Sub-components ────────────────────────────────────────────────────────────

function ToolPill({ tool }: { tool: ToolIndicator }) {
  const label = TOOL_LABELS[tool.name] ?? tool.name;
  const colors =
    tool.status === "running"
      ? { bg: "rgba(56,189,248,0.1)", border: "rgba(56,189,248,0.25)", text: "#38BDF8" }
      : tool.status === "done"
      ? { bg: "rgba(52,211,153,0.1)", border: "rgba(52,211,153,0.2)", text: "#34D399" }
      : { bg: "rgba(248,113,113,0.1)", border: "rgba(248,113,113,0.2)", text: "#F87171" };

  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: "5px",
        padding: "2px 8px",
        borderRadius: "20px",
        fontSize: "11px",
        fontWeight: 500,
        fontFamily: "Outfit, sans-serif",
        background: colors.bg,
        border: `1px solid ${colors.border}`,
        color: colors.text,
      }}
    >
      {tool.status === "running" ? (
        <Database size={10} style={{ animation: "pulse 1s ease-in-out infinite" }} />
      ) : tool.status === "done" ? (
        <CheckCircle size={10} />
      ) : (
        <AlertCircle size={10} />
      )}
      {tool.status === "running" ? `Querying ${label}…` : label}
    </span>
  );
}

function MessageBubble({ msg }: { msg: ChatMessage }) {
  const isUser = msg.role === "user";

  // Render basic markdown: **bold**, newlines
  function renderContent(text: string) {
    const lines = text.split("\n");
    return lines.map((line, li) => {
      const parts = line.split(/(\*\*[^*]+\*\*)/g);
      return (
        <span key={li}>
          {parts.map((part, pi) =>
            part.startsWith("**") && part.endsWith("**") ? (
              <strong key={pi} style={{ color: "#EBF4FF", fontWeight: 700 }}>
                {part.slice(2, -2)}
              </strong>
            ) : (
              <span key={pi}>{part}</span>
            )
          )}
          {li < lines.length - 1 && <br />}
        </span>
      );
    });
  }

  if (isUser) {
    return (
      <div style={{ display: "flex", justifyContent: "flex-end", gap: "10px", alignItems: "flex-start" }}>
        <div
          style={{
            maxWidth: "72%",
            padding: "10px 14px",
            borderRadius: "14px 14px 4px 14px",
            background: "linear-gradient(135deg, rgba(2,132,199,0.5), rgba(56,189,248,0.35))",
            border: "1px solid rgba(56,189,248,0.3)",
            color: "#EBF4FF",
            fontSize: "13px",
            lineHeight: 1.6,
            fontFamily: "Outfit, sans-serif",
          }}
        >
          {msg.content}
        </div>
        <div
          style={{
            width: "28px",
            height: "28px",
            borderRadius: "50%",
            background: "linear-gradient(135deg, #0284C7, #38BDF8)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            flexShrink: 0,
            marginTop: "2px",
          }}
        >
          <User size={13} color="white" />
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", gap: "10px", alignItems: "flex-start" }}>
      <div
        style={{
          width: "28px",
          height: "28px",
          borderRadius: "50%",
          background: "linear-gradient(135deg, #192D4A, #213557)",
          border: "1px solid #2C4470",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          flexShrink: 0,
          marginTop: "2px",
        }}
      >
        <Bot size={13} color="#38BDF8" />
      </div>
      <div style={{ maxWidth: "78%", display: "flex", flexDirection: "column", gap: "6px" }}>
        {/* Tool pills */}
        {msg.tools && msg.tools.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: "5px" }}>
            {msg.tools.map((t, i) => (
              <ToolPill key={i} tool={t} />
            ))}
          </div>
        )}
        {/* Message body */}
        {(msg.content || msg.isStreaming) && (
          <div
            style={{
              padding: "10px 14px",
              borderRadius: "4px 14px 14px 14px",
              background: msg.isError ? "rgba(248,113,113,0.08)" : "#0D1828",
              border: `1px solid ${msg.isError ? "rgba(248,113,113,0.2)" : "#192D4A"}`,
              color: msg.isError ? "#F87171" : "#A0B8D8",
              fontSize: "13px",
              lineHeight: 1.65,
              fontFamily: "Outfit, sans-serif",
            }}
          >
            {msg.content ? renderContent(msg.content) : null}
            {msg.isStreaming && (
              <span
                style={{
                  display: "inline-block",
                  width: "6px",
                  height: "13px",
                  background: "#38BDF8",
                  marginLeft: "2px",
                  borderRadius: "1px",
                  animation: "pulse 0.8s ease-in-out infinite",
                  verticalAlign: "text-bottom",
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

export default function Chat() {
  const { token } = useAuthStore();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  function buildHistory() {
    return messages
      .filter((m) => !m.isStreaming)
      .map((m) => ({ role: m.role, content: m.content }));
  }

  async function sendMessage(text: string) {
    if (!text.trim() || isLoading) return;

    const userMsg: ChatMessage = { role: "user", content: text.trim() };
    const history = buildHistory();

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsLoading(true);

    // Placeholder for the streaming assistant reply
    const assistantIdx = messages.length + 1;
    setMessages((prev) => [
      ...prev,
      { role: "assistant", content: "", tools: [], isStreaming: true },
    ]);

    try {
      const response = await fetch("/api/v1/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ message: text.trim(), history }),
      });

      if (!response.ok || !response.body) {
        throw new Error(`HTTP ${response.status}`);
      }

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

          let event: { type: string; name?: string; content?: string; message?: string; result?: string };
          try { event = JSON.parse(raw); } catch { continue; }

          if (event.type === "tool_start") {
            setMessages((prev) => {
              const updated = [...prev];
              const last = { ...updated[updated.length - 1] };
              last.tools = [...(last.tools ?? []), { name: event.name!, status: "running" }];
              updated[updated.length - 1] = last;
              return updated;
            });
          } else if (event.type === "tool_end") {
            setMessages((prev) => {
              const updated = [...prev];
              const last = { ...updated[updated.length - 1] };
              last.tools = (last.tools ?? []).map((t) =>
                t.name === event.name && t.status === "running" ? { ...t, status: "done" } : t
              );
              updated[updated.length - 1] = last;
              return updated;
            });
          } else if (event.type === "token") {
            setMessages((prev) => {
              const updated = [...prev];
              const last = { ...updated[updated.length - 1] };
              last.content = (last.content ?? "") + (event.content ?? "");
              updated[updated.length - 1] = last;
              return updated;
            });
          } else if (event.type === "done") {
            setMessages((prev) => {
              const updated = [...prev];
              const last = { ...updated[updated.length - 1], isStreaming: false };
              updated[updated.length - 1] = last;
              return updated;
            });
          } else if (event.type === "error") {
            setMessages((prev) => {
              const updated = [...prev];
              const last = { ...updated[updated.length - 1], isStreaming: false, isError: true, content: event.message ?? "An error occurred." };
              updated[updated.length - 1] = last;
              return updated;
            });
          }
        }
      }
    } catch (err) {
      setMessages((prev) => {
        const updated = [...prev];
        const last = { ...updated[updated.length - 1], isStreaming: false, isError: true, content: "Connection failed. Check that the backend is running." };
        updated[updated.length - 1] = last;
        return updated;
      });
    } finally {
      setIsLoading(false);
      inputRef.current?.focus();
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage(input);
    }
  }

  const isEmpty = messages.length === 0;

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "calc(100vh - 120px)", gap: "0" }}>

      {/* ── Header ─────────────────────────────────────────────────────────── */}
      <div style={{ marginBottom: "16px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <div
            style={{
              width: "32px", height: "32px", borderRadius: "10px",
              background: "linear-gradient(135deg, #0284C7 0%, #38BDF8 100%)",
              boxShadow: "0 0 16px rgba(56,189,248,0.35)",
              display: "flex", alignItems: "center", justifyContent: "center",
            }}
          >
            <Bot size={16} color="white" />
          </div>
          <div>
            <h1 style={{ color: "#EBF4FF", fontSize: "18px", fontWeight: 700, margin: 0, letterSpacing: "-0.02em" }}>
              AI Analyst
            </h1>
            <p style={{ color: "#3D5888", fontSize: "11px", marginTop: "1px" }}>
              Ask anything about forecasts, drift, models, or system health
            </p>
          </div>
        </div>
      </div>

      {/* ── Message area ───────────────────────────────────────────────────── */}
      <div
        style={{
          flex: 1,
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          gap: "16px",
          paddingBottom: "8px",
        }}
      >
        {isEmpty ? (
          /* Empty state with suggestions */
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", flex: 1, gap: "24px", padding: "40px 20px" }}>
            <div style={{ textAlign: "center" }}>
              <div
                style={{
                  width: "56px", height: "56px", borderRadius: "18px",
                  background: "linear-gradient(135deg, rgba(2,132,199,0.2), rgba(56,189,248,0.12))",
                  border: "1px solid rgba(56,189,248,0.2)",
                  display: "flex", alignItems: "center", justifyContent: "center",
                  margin: "0 auto 16px",
                  boxShadow: "0 0 32px rgba(56,189,248,0.1)",
                }}
              >
                <Bot size={24} color="#38BDF8" />
              </div>
              <p style={{ color: "#7090BC", fontSize: "14px", lineHeight: 1.6, maxWidth: "420px" }}>
                Ask me about forecast accuracy, drift alerts, agent decisions, model performance, or anything about your demand forecasting system.
              </p>
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "8px", justifyContent: "center", maxWidth: "600px" }}>
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => sendMessage(s)}
                  style={{
                    padding: "8px 14px",
                    borderRadius: "20px",
                    border: "1px solid #192D4A",
                    background: "#0A1221",
                    color: "#7090BC",
                    fontSize: "12px",
                    cursor: "pointer",
                    fontFamily: "Outfit, sans-serif",
                    transition: "all 0.15s ease",
                    textAlign: "left",
                  }}
                  onMouseEnter={(e) => {
                    (e.currentTarget as HTMLButtonElement).style.borderColor = "rgba(56,189,248,0.3)";
                    (e.currentTarget as HTMLButtonElement).style.color = "#A0B8D8";
                    (e.currentTarget as HTMLButtonElement).style.background = "rgba(56,189,248,0.05)";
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
          messages.map((msg, i) => <MessageBubble key={i} msg={msg} />)
        )}
        <div ref={bottomRef} />
      </div>

      {/* ── Input bar ──────────────────────────────────────────────────────── */}
      <div
        style={{
          marginTop: "12px",
          padding: "12px",
          borderRadius: "14px",
          background: "#0A1221",
          border: "1px solid #192D4A",
          display: "flex",
          alignItems: "flex-end",
          gap: "10px",
          boxShadow: "0 -1px 0 #0D1828",
        }}
      >
        <textarea
          ref={inputRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask about forecast accuracy, drift alerts, agent decisions…"
          disabled={isLoading}
          rows={1}
          style={{
            flex: 1,
            background: "transparent",
            border: "none",
            outline: "none",
            color: "#CDE0F2",
            fontSize: "13px",
            fontFamily: "Outfit, sans-serif",
            resize: "none",
            lineHeight: 1.6,
            maxHeight: "120px",
            overflowY: "auto",
            padding: "2px 0",
            opacity: isLoading ? 0.5 : 1,
          }}
        />
        <button
          onClick={() => sendMessage(input)}
          disabled={!input.trim() || isLoading}
          style={{
            width: "32px",
            height: "32px",
            borderRadius: "8px",
            border: "none",
            background:
              !input.trim() || isLoading
                ? "#192D4A"
                : "linear-gradient(135deg, #0284C7, #38BDF8)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            cursor: !input.trim() || isLoading ? "not-allowed" : "pointer",
            flexShrink: 0,
            transition: "all 0.15s ease",
            boxShadow:
              !input.trim() || isLoading
                ? "none"
                : "0 0 12px rgba(56,189,248,0.4)",
          }}
        >
          {isLoading ? (
            <Zap size={14} color="#3D5888" style={{ animation: "pulse 1s ease-in-out infinite" }} />
          ) : (
            <Send size={14} color={!input.trim() ? "#3D5888" : "white"} />
          )}
        </button>
      </div>
      <p style={{ color: "#3D5888", fontSize: "10px", textAlign: "center", marginTop: "6px" }}>
        Press Enter to send · Shift+Enter for new line · Queries run against live database
      </p>
    </div>
  );
}
