"use client";

import { useState, useEffect, useRef } from "react";
import { Navbar } from "@/components/layout/navbar";
import { apiFetch } from "@/lib/api";

type Message = {
  id: string;
  role: string;
  content: string;
};

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isTyping, setIsTyping] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [userRole, setUserRole] = useState<string>("user");
  const [provider, setProvider] = useState<string>("ollama");
  const [model, setModel] = useState<string>("llama3.1");
  const [sessions, setSessions] = useState<any[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const initSession = async (selectedProvider: string, selectedModel: string) => {
    try {
      const res = await apiFetch("/chat/sessions", {
        method: "POST",
        body: JSON.stringify({ title: "Document Chat", provider: selectedProvider, model: selectedModel }),
      });
      if (res.ok) {
        const data = await res.json();
        setSessionId(data.id);
        setMessages([]); // clear old messages when switching session
        await refreshSessions();
      }
    } catch (error) {
      console.error("Failed to init session", error);
    }
  };

  const refreshSessions = async () => {
    try {
      const res = await apiFetch("/chat/sessions");
      if (res.ok) {
        const data = await res.json();
        setSessions(data);
        return data;
      }
    } catch (e) {
      console.error("Failed to refresh sessions", e);
    }
    return [];
  };

  const handleCreateNewChat = async () => {
    await initSession(provider, model);
  };

  const handleSelectSession = async (id: string) => {
    const s = sessions.find((x) => x.id === id);
    if (!s) return;
    setSessionId(s.id);
    if (s.provider) setProvider(s.provider);
    if (s.model) setModel(s.model);
    try {
      const msgsRes = await apiFetch(`/chat/sessions/${s.id}/messages`);
      if (msgsRes.ok) {
        const msgs = await msgsRes.json();
        setMessages(msgs);
      }
    } catch (e) {
      console.error("Failed to fetch session messages", e);
    }
  };

  const handleDeleteSession = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      const res = await apiFetch(`/chat/sessions/${id}`, { method: "DELETE" });
      if (res.ok) {
        const updated = await refreshSessions();
        if (sessionId === id) {
          if (updated.length > 0) {
            handleSelectSession(updated[updated.length - 1].id);
          } else {
            setSessionId(null);
            setMessages([]);
          }
        }
      }
    } catch (err) {
      console.error("Failed to delete session", err);
    }
  };

  useEffect(() => {
    if (!localStorage.getItem("access_token")) {
      window.location.href = "/login";
      return;
    }

    const loadProfileAndSession = async () => {
      try {
        const meRes = await apiFetch("/auth/me");
        if (meRes.ok) {
          const meData = await meRes.json();
          setUserRole(meData.role);
        }
      } catch (err) {}

      try {
        const sessionsRes = await apiFetch("/chat/sessions");
        if (sessionsRes.ok) {
          const sessionsData = await sessionsRes.json();
          setSessions(sessionsData);
          if (sessionsData && sessionsData.length > 0) {
            // Sort or choose the last session (most recent)
            const activeSession = sessionsData[sessionsData.length - 1];
            setSessionId(activeSession.id);
            if (activeSession.provider) setProvider(activeSession.provider);
            if (activeSession.model) setModel(activeSession.model);
            
            // Load messages for this session
            const msgsRes = await apiFetch(`/chat/sessions/${activeSession.id}/messages`);
            if (msgsRes.ok) {
              const msgs = await msgsRes.json();
              setMessages(msgs);
            }
            return;
          }
        }
      } catch (err) {
        console.error("Failed to load existing sessions", err);
      }

      // No sessions found, create a new one
      await initSession(provider, model);
    };
    loadProfileAndSession();
  }, []);

  const handleModelChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const val = e.target.value;
    let newProvider = "ollama";
    let newModel = "llama3.1";
    if (val === "gemini") {
      newProvider = "gemini";
      newModel = "gemini-2.5-flash";
    } else if (val === "groq") {
      newProvider = "groq";
      newModel = "llama-3.1-8b-instant";
    }
    setProvider(newProvider);
    setModel(newModel);
  };

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isTyping]);

  const handleSend = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!input.trim() || !sessionId) return;

    const userMessage: Message = { id: Date.now().toString(), role: "user", content: input };
    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setIsTyping(true);

    try {
      await apiFetch(`/chat/sessions/${sessionId}/messages`, {
        method: "POST",
        body: JSON.stringify({ content: userMessage.content }),
      });

      const token = localStorage.getItem("access_token");
      const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
      const response = await fetch(`${API_BASE_URL}/chat/sessions/${sessionId}/stream?provider=${provider}&model=${model}`, {
        headers: {
          "Authorization": `Bearer ${token}`
        }
      });
      
      if (!response.body) throw new Error("No response body");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      
      let assistantMessage = { id: (Date.now() + 1).toString(), role: "assistant", content: "" };
      setMessages((prev) => [...prev, assistantMessage]);

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        
        const chunk = decoder.decode(value, { stream: true });
        const lines = chunk.split("\n");
        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const dataStr = line.replace("data: ", "");
            if (!dataStr) continue;
            try {
              const data = JSON.parse(dataStr);
              if (data.type === "token" || data.type === "done") {
                assistantMessage.content += data.content;
                setMessages((prev) => {
                  const newMessages = [...prev];
                  newMessages[newMessages.length - 1] = { ...assistantMessage };
                  return newMessages;
                });
              }
            } catch (err) {}
          }
        }
      }
    } catch (error) {
      console.error("Chat error:", error);
    } finally {
      setIsTyping(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    const formData = new FormData();
    formData.append("file", file);

    try {
      const token = localStorage.getItem("access_token");
      const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
      const res = await fetch(`${API_BASE_URL}/documents/upload`, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`
        },
        body: formData,
      });
      if (res.ok) {
        setMessages((prev) => [
          ...prev, 
          { id: Date.now().toString(), role: "system", content: `Document '${file.name}' uploaded and indexed successfully.` }
        ]);
      } else {
        throw new Error("Upload failed");
      }
    } catch (error) {
      console.error("Upload error:", error);
      alert("Failed to upload document.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-900 text-gray-100 flex flex-col font-sans selection:bg-blue-500/30">
      <Navbar />
      <div className="flex flex-1 overflow-hidden">
        {/* Chat History Sidebar */}
        <aside className="w-64 bg-gray-950/40 backdrop-blur-xl border-r border-gray-800/50 flex flex-col shrink-0 hidden md:flex">
          <div className="p-4 border-b border-gray-800/40">
            <button
              onClick={handleCreateNewChat}
              className="w-full flex items-center justify-center gap-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium py-3 px-4 transition-all shadow-lg active:scale-[0.98]"
            >
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M12 4v16m8-8H4" />
              </svg>
              New Chat
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-3 space-y-1.5">
            {sessions.map((s) => (
              <div
                key={s.id}
                onClick={() => handleSelectSession(s.id)}
                className={`group flex items-center justify-between rounded-xl p-3 cursor-pointer transition-all ${
                  sessionId === s.id
                    ? "bg-gray-800/80 text-white font-semibold ring-1 ring-white/10 shadow-inner"
                    : "hover:bg-gray-800/30 text-gray-400 hover:text-gray-200"
                }`}
              >
                <div className="flex items-center gap-2.5 min-w-0 flex-1">
                  <svg className="w-4 h-4 shrink-0 text-gray-500 group-hover:text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
                  </svg>
                  <span className="truncate text-sm">{s.title || "Document Chat"}</span>
                </div>
                <button
                  onClick={(e) => handleDeleteSession(s.id, e)}
                  className="opacity-0 group-hover:opacity-100 hover:text-red-400 p-1.5 rounded-lg hover:bg-gray-700/50 transition-all shrink-0"
                >
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                  </svg>
                </button>
              </div>
            ))}
          </div>
        </aside>

        {/* Main Chat Panel */}
        <main className="flex-1 flex flex-col min-w-0 relative overflow-hidden">
          <div className="max-w-4xl w-full mx-auto p-4 md:p-8 flex-1 flex flex-col overflow-hidden">
            <header className="mb-6 flex items-center justify-between shrink-0">
              <div>
                <h1 className="text-3xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-indigo-500">
                  RAG Intelligence
                </h1>
                <p className="text-sm text-gray-400 mt-1">Upload knowledge and chat with your agent.</p>
              </div>
              <div className="flex items-center gap-4">
                <select 
                  value={provider === "ollama" ? "ollama" : provider === "gemini" ? "gemini" : "groq"} 
                  onChange={handleModelChange}
                  className="bg-gray-800 border border-gray-700 text-white text-sm rounded-xl focus:ring-blue-500 focus:border-blue-500 block w-full p-2.5 outline-none"
                >
                  <option value="ollama">Ollama (llama3.1) - Local</option>
                  <option value="gemini">Gemini (2.5-flash) - Cloud</option>
                  <option value="groq">Groq (llama-3.1-8b) - Cloud</option>
                </select>
                {userRole === "admin" && (
                  <label className="cursor-pointer relative overflow-hidden inline-flex items-center justify-center rounded-xl bg-blue-600/10 px-5 py-2.5 text-sm font-semibold text-blue-400 transition hover:bg-blue-600/20 ring-1 ring-blue-500/30 backdrop-blur-md">
                    {uploading ? (
                      <span className="flex items-center gap-2">
                        <div className="w-3 h-3 rounded-full bg-blue-400 animate-pulse" /> Uploading...
                      </span>
                    ) : (
                      <span className="flex items-center gap-2 whitespace-nowrap">
                        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                        </svg>
                        Add Document
                      </span>
                    )}
                    <input type="file" className="hidden" accept=".pdf,.txt,.docx" onChange={handleFileUpload} disabled={uploading} />
                  </label>
                )}
              </div>
            </header>

            <div className="flex-1 bg-gray-800/50 backdrop-blur-xl border border-gray-700/50 rounded-3xl overflow-hidden flex flex-col shadow-2xl">
              <div className="flex-1 overflow-y-auto p-6 space-y-6">
                {messages.length === 0 && (
                  <div className="flex flex-col items-center justify-center h-full text-center space-y-4 opacity-50">
                    <div className="w-16 h-16 rounded-2xl bg-gray-700/50 flex items-center justify-center ring-1 ring-white/10">
                      <svg className="w-8 h-8" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
                      </svg>
                    </div>
                    <p>No messages yet.<br/>Upload a document and start chatting.</p>
                  </div>
                )}
                
                {messages.map((message) => (
                  <div 
                    key={message.id} 
                    className={`flex w-full ${message.role === "user" ? "justify-end" : "justify-start"}`}
                  >
                    <div 
                      className={`max-w-[80%] rounded-2xl px-5 py-3.5 shadow-sm leading-relaxed ${
                        message.role === "user" 
                          ? "bg-blue-600/90 text-white rounded-br-none ring-1 ring-blue-500/50" 
                          : message.role === "system"
                          ? "bg-indigo-900/40 text-indigo-200 border border-indigo-500/30 text-sm mx-auto flex items-center gap-2 rounded-xl"
                          : "bg-gray-700/60 text-gray-100 rounded-bl-none ring-1 ring-white/10 whitespace-pre-wrap"
                      }`}
                    >
                      {message.role === "system" && (
                        <svg className="w-4 h-4 text-indigo-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                      )}
                      {message.content}
                    </div>
                  </div>
                ))}
                {isTyping && (
                  <div className="flex justify-start">
                    <div className="bg-gray-700/60 rounded-2xl rounded-bl-none px-5 py-4 ring-1 ring-white/10 flex items-center gap-1.5">
                      <div className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce [animation-delay:-0.3s]"></div>
                      <div className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce [animation-delay:-0.15s]"></div>
                      <div className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce"></div>
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>

              <div className="p-4 bg-gray-800/80 border-t border-gray-700/50 backdrop-blur-xl">
                <form onSubmit={handleSend} className="relative flex items-center max-w-4xl mx-auto">
                  <input
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder="Ask something about your documents..."
                    className="w-full bg-gray-900/50 border border-gray-600/50 rounded-2xl py-4 pl-5 pr-14 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-transparent transition-all shadow-inner"
                    disabled={!sessionId || isTyping}
                  />
                  <button
                    type="submit"
                    disabled={!input.trim() || !sessionId || isTyping}
                    className="absolute right-2 p-2 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 disabled:hover:bg-blue-600 text-white transition-colors"
                  >
                    <svg className="w-5 h-5 translate-x-[1px] translate-y-[1px]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                    </svg>
                  </button>
                </form>
              </div>
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
