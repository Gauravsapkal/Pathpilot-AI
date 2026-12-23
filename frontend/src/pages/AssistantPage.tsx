import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  Bot,
  Check,
  Copy,
  Lock,
  MessageSquarePlus,
  PanelLeft,
  Send,
  ShieldAlert,
  Sparkles,
  Trash2,
} from "lucide-react";
import * as React from "react";
import { Link } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { MarkdownMessage } from "@/components/shared/MarkdownMessage";
import { ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/select";
import { ApiError, apiRequest, fetchWithAuth } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { type CareerSummary } from "@/pages/CareersPage";

interface AIMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  provider_used: string;
  is_fallback: boolean;
  tokens_used: number | null;
  created_at: string;
}

interface AIConversationSummary {
  id: string;
  title: string;
  career_id: string | null;
  career_title: string | null;
  used_profile_context: boolean;
  is_archived: boolean;
  active_provider_mode: string;
  created_at: string;
  updated_at: string;
}

interface AIConversationDetail extends AIConversationSummary {
  messages: AIMessage[];
}

interface AIRuntimeStatus {
  configured_provider: string;
  active_provider_mode: string;
  gemini_configured: boolean;
  model: string;
  ai_data_consent: boolean;
  enabled_capabilities: string[];
}

const QUICK_PROMPTS = [
  "How should I close my missing skills over the next 4 weeks?",
  "Give me 3 strong resume bullet tips for student projects.",
  "What skills & projects increase fresher salary for AI/ML roles?",
  "Help me prepare a 60-second self-introduction and STAR interview story.",
];

export function AssistantPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [newTitle, setNewTitle] = React.useState("");
  const [careerSlug, setCareerSlug] = React.useState("data-analyst");
  const [selectedConvId, setSelectedConvId] = React.useState<string | null>(null);
  const [prompt, setPrompt] = React.useState("");
  const [streamingContent, setStreamingContent] = React.useState("");
  const [streamingPendingUser, setStreamingPendingUser] = React.useState<string | null>(null);
  const [copiedId, setCopiedId] = React.useState<string | null>(null);
  const [showMobileThreads, setShowMobileThreads] = React.useState(false);
  const [threadTab, setThreadTab] = React.useState<"active" | "archived">("active");
  const [confirmDeleteConv, setConfirmDeleteConv] = React.useState<AIConversationSummary | null>(
    null
  );

  const messagesEndRef = React.useRef<HTMLDivElement | null>(null);
  const composerRef = React.useRef<HTMLTextAreaElement | null>(null);

  const careersQuery = useQuery({
    queryKey: ["careers-catalog"],
    queryFn: () => apiRequest<CareerSummary[]>("/careers?page_size=50", { skipAuthRefresh: true }),
  });

  const conversationsQuery = useQuery({
    queryKey: ["ai-conversations"],
    queryFn: () => apiRequest<AIConversationSummary[]>("/ai/conversations"),
  });

  const aiStatusQuery = useQuery({
    queryKey: ["ai-status"],
    queryFn: () => apiRequest<AIRuntimeStatus>("/ai/status"),
    staleTime: 60_000,
  });
  const aiStatus = aiStatusQuery.data?.data;

  const conversations = React.useMemo(
    () => conversationsQuery.data?.data ?? [],
    [conversationsQuery.data?.data]
  );
  const activeThreads = React.useMemo(
    () => conversations.filter((c) => !c.is_archived),
    [conversations]
  );
  const archivedThreads = React.useMemo(
    () => conversations.filter((c) => c.is_archived),
    [conversations]
  );
  const visibleThreads = threadTab === "archived" ? archivedThreads : activeThreads;
  const activeId =
    selectedConvId && visibleThreads.some((c) => c.id === selectedConvId)
      ? selectedConvId
      : (visibleThreads[0]?.id ?? null);

  const detailQuery = useQuery({
    queryKey: ["ai-conversation", activeId],
    queryFn: () => apiRequest<AIConversationDetail>(`/ai/conversations/${activeId}/messages`),
    enabled: Boolean(activeId),
  });

  const careers = React.useMemo(() => careersQuery.data?.data ?? [], [careersQuery.data?.data]);
  const activeDetail = detailQuery.data?.data;

  React.useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeDetail?.messages.length, streamingContent, streamingPendingUser]);

  const buildThreadTitle = React.useCallback(
    (fallbackPrompt?: string) => {
      if (newTitle.trim()) return newTitle.trim();
      if (fallbackPrompt) {
        const cleaned = fallbackPrompt.trim().replace(/\s+/g, " ");
        return cleaned.length > 48 ? `${cleaned.slice(0, 45)}...` : cleaned;
      }
      const matched = careers.find((c) => c.slug === careerSlug);
      return matched ? `${matched.title} Guidance` : "Career Guidance Chat";
    },
    [careers, careerSlug, newTitle]
  );

  const createConvMutation = useMutation({
    mutationFn: (customTitle?: string) =>
      apiRequest<AIConversationSummary>("/ai/conversations", {
        method: "POST",
        body: JSON.stringify({
          title: customTitle || buildThreadTitle(),
          career_id: careerSlug || null,
        }),
      }),
    onSuccess: (res) => {
      setThreadTab("active");
      setSelectedConvId(res.data.id);
      setNewTitle("");
      setShowMobileThreads(false);
      void queryClient.invalidateQueries({ queryKey: ["ai-conversations"] });
    },
  });

  const archiveConvMutation = useMutation({
    mutationFn: ({ convId, isArchived }: { convId: string; isArchived: boolean }) =>
      apiRequest<AIConversationSummary>(`/ai/conversations/${convId}`, {
        method: "PATCH",
        body: JSON.stringify({ is_archived: isArchived }),
      }),
    onSuccess: (_res, vars) => {
      if (selectedConvId === vars.convId) {
        setSelectedConvId(null);
      }
      void queryClient.invalidateQueries({ queryKey: ["ai-conversations"] });
      void queryClient.invalidateQueries({ queryKey: ["ai-conversation", vars.convId] });
    },
  });

  const deleteConvMutation = useMutation({
    mutationFn: (convId: string) =>
      apiRequest<void>(`/ai/conversations/${convId}`, { method: "DELETE" }),
    onSuccess: (_res, convId) => {
      if (selectedConvId === convId) {
        setSelectedConvId(null);
      }
      setConfirmDeleteConv(null);
      void queryClient.invalidateQueries({ queryKey: ["ai-conversations"] });
      queryClient.removeQueries({ queryKey: ["ai-conversation", convId] });
    },
  });

  const sendMessageMutation = useMutation({
    mutationFn: async ({ convId, content }: { convId: string; content: string }) => {
      setStreamingPendingUser(content);
      setStreamingContent("");
      const resp = await fetchWithAuth(`/ai/conversations/${convId}/messages/stream`, {
        method: "POST",
        accept: "text/event-stream",
        body: JSON.stringify({ content }),
      });
      if (!resp.ok || !resp.body) {
        return apiRequest(`/ai/conversations/${convId}/messages`, {
          method: "POST",
          body: JSON.stringify({ content }),
        });
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finished = false;
      while (!finished) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop() ?? "";
        for (const evt of events) {
          const line = evt.split("\n").find((l) => l.startsWith("data:"));
          if (!line) continue;
          const jsonText = line.slice(5).trim();
          if (!jsonText) continue;
          try {
            const parsed = JSON.parse(jsonText) as {
              type?: string;
              delta?: string;
            };
            if (parsed.type === "chunk" && parsed.delta) {
              setStreamingContent((prev) => prev + parsed.delta);
            } else if (parsed.type === "done") {
              finished = true;
            }
          } catch {
            // Skip malformed SSE line
          }
        }
      }
      return null;
    },
    onSuccess: (_res, vars) => {
      setPrompt("");
      setStreamingContent("");
      setStreamingPendingUser(null);
      if (composerRef.current) {
        composerRef.current.style.height = "auto";
      }
      void queryClient.invalidateQueries({ queryKey: ["ai-conversation", vars.convId] });
      void queryClient.invalidateQueries({ queryKey: ["ai-conversations"] });
    },
    onError: () => {
      setStreamingContent("");
      setStreamingPendingUser(null);
    },
  });

  const handleSendText = async (rawText: string) => {
    const trimmed = rawText.trim();
    if (!trimmed || sendMessageMutation.isPending || createConvMutation.isPending) return;
    if (activeId) {
      sendMessageMutation.mutate({ convId: activeId, content: trimmed });
      return;
    }
    const created = await createConvMutation.mutateAsync(buildThreadTitle(trimmed));
    sendMessageMutation.mutate({ convId: created.data.id, content: trimmed });
  };

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      window.setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // Ignore clipboard failures
    }
  };

  const isGeminiLive = Boolean(user?.ai_data_consent && aiStatus?.active_provider_mode === "gemini");

  return (
    <AppShell title="AI Career Assistant" mode="student">
      <div className="flex min-h-[calc(100dvh-6.5rem)] flex-col gap-3 lg:h-[calc(100dvh-8.25rem)] lg:min-h-[560px]">
        {/* Compact Status & Privacy Strip */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border/70 bg-card/75 px-4 py-2.5 text-sm backdrop-blur-md">
          <div className="flex min-w-0 items-center gap-2.5">
            <span
              className={cn(
                "flex h-7 w-7 shrink-0 items-center justify-center rounded-lg",
                isGeminiLive
                  ? "bg-indigo-500/15 text-indigo-600 dark:text-cyan-300"
                  : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
              )}
            >
              {user?.ai_data_consent ? (
                <Sparkles className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Lock className="h-4 w-4" aria-hidden="true" />
              )}
            </span>
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-foreground sm:text-sm">
                {user?.ai_data_consent
                  ? isGeminiLive
                    ? `AI Data Consent Enabled · Google Gemini Live (${aiStatus?.model})`
                    : aiStatus && !aiStatus.gemini_configured
                      ? "AI Data Consent Enabled · Server Running in Rules Demo Mode"
                      : "AI Data Consent Enabled · PII-Minimized Context"
                  : "Privacy Mode Active — Rules-Based Local Guidance"}
              </p>
              <p className="hidden truncate text-[11px] text-muted-foreground sm:block">
                {user?.ai_data_consent
                  ? "Only skills, education tier, and target career metadata are shared; personal identity is stripped."
                  : "Enable AI & Data Consent in Settings to unlock personalized Google Gemini responses."}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="lg:hidden"
              onClick={() => setShowMobileThreads((prev) => !prev)}
            >
              <PanelLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Threads ({conversations.length})
            </Button>
            <Button asChild size="sm" variant="outline">
              <Link to="/settings">Manage Consent</Link>
            </Button>
          </div>
        </div>

        {/* Main ChatGPT / Gemini Split Workspace */}
        <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-12">
          {/* Left Thread History Rail */}
          <aside
            className={cn(
              "glass-surface flex min-h-0 flex-col overflow-hidden rounded-2xl border border-border/70 lg:col-span-4 xl:col-span-3",
              showMobileThreads ? "flex max-h-72 lg:max-h-none" : "hidden lg:flex"
            )}
          >
            <div className="space-y-2.5 border-b border-border/70 p-3.5">
              <div className="space-y-1.5">
                <Label htmlFor="ai-thread-career" className="text-[11px] uppercase tracking-wider text-muted-foreground">
                  Target career context
                </Label>
                <Select
                  id="ai-thread-career"
                  value={careerSlug}
                  onChange={(e) => setCareerSlug(e.target.value)}
                  className="h-9 text-xs"
                >
                  <option value="">General Career Guidance</option>
                  {careers.map((c) => (
                    <option key={c.slug} value={c.slug}>
                      {c.title}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="flex gap-2">
                <Label htmlFor="ai-thread-title" className="sr-only">
                  Thread title
                </Label>
                <Input
                  id="ai-thread-title"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="Optional topic title..."
                  className="h-9 text-xs"
                />
                <Button
                  type="button"
                  variant="accent"
                  size="sm"
                  aria-label="New Chat Thread"
                  className="shrink-0"
                  disabled={createConvMutation.isPending}
                  onClick={() => createConvMutation.mutate(undefined)}
                >
                  <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
                  <span className="sr-only sm:not-sr-only">
                    {createConvMutation.isPending ? "..." : "New"}
                  </span>
                </Button>
              </div>
            </div>

            <div className="sidebar-scroll flex-1 space-y-1.5 overflow-y-auto p-2.5">
              <div className="grid grid-cols-2 gap-1 rounded-xl border border-border/70 bg-muted/40 p-1">
                <button
                  type="button"
                  onClick={() => {
                    setThreadTab("active");
                    setSelectedConvId(null);
                  }}
                  className={cn(
                    "rounded-lg px-2 py-1 text-[11px] font-semibold transition",
                    threadTab === "active"
                      ? "bg-card text-foreground shadow-sm"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  Active ({activeThreads.length})
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setThreadTab("archived");
                    setSelectedConvId(null);
                  }}
                  className={cn(
                    "rounded-lg px-2 py-1 text-[11px] font-semibold transition",
                    threadTab === "archived"
                      ? "bg-card text-foreground shadow-sm"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  Archived ({archivedThreads.length})
                </button>
              </div>
              {conversationsQuery.isPending ? (
                <div className="p-2">
                  <LoadingState rows={3} />
                </div>
              ) : visibleThreads.length === 0 ? (
                <p className="rounded-xl border border-dashed border-border/70 p-3 text-xs text-muted-foreground">
                  {threadTab === "archived"
                    ? "No archived conversations yet."
                    : "No active chats yet. Ask a question on the right or click New above to begin."}
                </p>
              ) : (
                visibleThreads.map((conv) => {
                  const isActive = activeId === conv.id;
                  return (
                    <div
                      key={conv.id}
                      className={cn(
                        "group flex items-start gap-1 rounded-xl border px-2.5 py-2 transition-all duration-150",
                        isActive
                          ? "border-primary/45 bg-primary/10 text-foreground shadow-sm ring-1 ring-primary/20 dark:bg-primary/20"
                          : "border-transparent bg-transparent text-foreground/90 hover:border-border/60 hover:bg-muted/50"
                      )}
                    >
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedConvId(conv.id);
                          setShowMobileThreads(false);
                        }}
                        className="min-w-0 flex-1 text-left"
                      >
                        <div className="flex items-center gap-2">
                          <span
                            className={cn(
                              "h-2 w-2 shrink-0 rounded-full",
                              conv.active_provider_mode === "gemini"
                                ? "bg-emerald-500"
                                : "bg-amber-500"
                            )}
                            title={
                              conv.active_provider_mode === "gemini"
                                ? "Gemini enabled"
                                : "Rules Demo"
                            }
                          />
                          <span className="truncate text-[13px] font-semibold text-foreground">
                            {conv.title}
                          </span>
                        </div>
                        <div className="mt-1 flex items-center justify-between gap-2 pl-4 text-[11px] text-muted-foreground">
                          <span className="truncate">{conv.career_title ?? "General guidance"}</span>
                          <span className="shrink-0 uppercase tracking-wider opacity-75">
                            {conv.active_provider_mode === "rules_demo"
                              ? "demo"
                              : conv.active_provider_mode}
                          </span>
                        </div>
                      </button>

                      <div
                        className={cn(
                          "flex shrink-0 items-center gap-0.5 transition-opacity",
                          isActive
                            ? "opacity-100"
                            : "opacity-100 sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-within:opacity-100"
                        )}
                      >
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="h-7 w-7 rounded-lg text-muted-foreground hover:text-foreground"
                          aria-label={
                            conv.is_archived
                              ? `Unarchive chat ${conv.title}`
                              : `Archive chat ${conv.title}`
                          }
                          title={conv.is_archived ? "Restore chat" : "Archive chat"}
                          disabled={archiveConvMutation.isPending}
                          onClick={(e) => {
                            e.stopPropagation();
                            archiveConvMutation.mutate({
                              convId: conv.id,
                              isArchived: !conv.is_archived,
                            });
                          }}
                        >
                          {conv.is_archived ? (
                            <ArchiveRestore className="h-3.5 w-3.5" aria-hidden="true" />
                          ) : (
                            <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                          )}
                        </Button>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="h-7 w-7 rounded-lg text-muted-foreground hover:bg-red-500/10 hover:text-red-500"
                          aria-label={`Delete chat ${conv.title}`}
                          title="Delete chat"
                          disabled={deleteConvMutation.isPending}
                          onClick={(e) => {
                            e.stopPropagation();
                            setConfirmDeleteConv(conv);
                          }}
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </aside>

          {/* Right ChatGPT / Gemini Conversation Stage */}
          <section className="glass-surface flex min-h-[340px] flex-col overflow-hidden rounded-2xl border border-border/70 sm:min-h-[460px] lg:col-span-8 lg:min-h-0 xl:col-span-9">
            {/* Chat Thread Header */}
            <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-border/70 bg-card/40 px-4 py-3 sm:px-6">
              <div className="flex min-w-0 items-center gap-2.5">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 via-indigo-600 to-cyan-500 text-white shadow-sm">
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <h2 className="truncate font-display text-sm font-bold text-foreground sm:text-base">
                    {activeDetail ? activeDetail.title : "PathPilot AI Career Copilot"}
                  </h2>
                  <p className="truncate text-xs text-muted-foreground">
                    {activeDetail?.career_title
                      ? `Track: ${activeDetail.career_title}`
                      : "Ask about career paths, skill gaps, resume impact, or interviews"}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                {activeDetail ? (
                  <>
                    <Badge variant={activeDetail.used_profile_context ? "success" : "demo"}>
                      {activeDetail.used_profile_context ? "Context Active" : "No PII Shared"}
                    </Badge>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8 rounded-lg text-muted-foreground hover:text-foreground"
                      aria-label={
                        activeDetail.is_archived
                          ? "Unarchive active conversation"
                          : "Archive active conversation"
                      }
                      title={activeDetail.is_archived ? "Restore from archive" : "Archive chat"}
                      disabled={archiveConvMutation.isPending}
                      onClick={() =>
                        archiveConvMutation.mutate({
                          convId: activeDetail.id,
                          isArchived: !activeDetail.is_archived,
                        })
                      }
                    >
                      {activeDetail.is_archived ? (
                        <ArchiveRestore className="h-4 w-4" aria-hidden="true" />
                      ) : (
                        <Archive className="h-4 w-4" aria-hidden="true" />
                      )}
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8 rounded-lg text-muted-foreground hover:bg-red-500/10 hover:text-red-500"
                      aria-label="Delete active conversation"
                      title="Delete chat"
                      disabled={deleteConvMutation.isPending}
                      onClick={() => setConfirmDeleteConv(activeDetail)}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </>
                ) : null}
                <Badge variant={isGeminiLive ? "purple" : "secondary"}>
                  {isGeminiLive ? "Gemini Live" : "Rules Mode"}
                </Badge>
              </div>
            </div>

            {/* Single Clean Scrollable Message Viewport */}
            <div className="sidebar-scroll flex-1 overflow-y-auto px-4 py-6 sm:px-6">
              {detailQuery.isPending && activeId ? (
                <div className="mx-auto max-w-3xl">
                  <LoadingState rows={4} />
                </div>
              ) : detailQuery.isError && activeId ? (
                <div className="mx-auto max-w-3xl">
                  <ErrorState
                    description={
                      detailQuery.error instanceof ApiError
                        ? detailQuery.error.message
                        : "Could not load conversation messages."
                    }
                    onRetry={() => void detailQuery.refetch()}
                  />
                </div>
              ) : !activeId || activeDetail?.messages.length === 0 ? (
                <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center space-y-6 py-8 text-center">
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 via-indigo-600 to-cyan-500 text-white shadow-md">
                    <Bot className="h-6 w-6" aria-hidden="true" />
                  </div>
                  <div className="space-y-1.5">
                    <h3 className="font-display text-xl font-bold text-foreground">
                      How can PathPilot AI help your career today?
                    </h3>
                    <p className="text-sm text-muted-foreground">
                      Choose a prompt below or ask your own question about roadmaps, resumes,
                      projects, or placement prep.
                    </p>
                  </div>
                  <div className="grid w-full gap-2.5 text-left sm:grid-cols-2">
                    {QUICK_PROMPTS.map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => void handleSendText(q)}
                        className="rounded-xl border border-border/80 bg-card/60 p-3.5 text-xs leading-relaxed text-foreground transition hover:border-primary/45 hover:bg-primary/5 dark:hover:bg-primary/10"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="mx-auto w-full max-w-3xl space-y-6">
                  {activeDetail?.messages.map((msg) =>
                    msg.role === "user" ? (
                      <div key={msg.id} className="flex justify-end">
                        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-primary px-4 py-2.5 text-sm leading-relaxed text-primary-foreground shadow-sm sm:max-w-[75%]">
                          <p className="whitespace-pre-wrap">{msg.content}</p>
                        </div>
                      </div>
                    ) : (
                      <div key={msg.id} className="flex items-start gap-3.5">
                        <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 via-indigo-600 to-cyan-500 text-white shadow-sm">
                          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                        </span>
                        <div className="min-w-0 flex-1 space-y-2">
                          <div className="rounded-2xl border border-border/60 bg-card/55 px-4 py-3.5 backdrop-blur-sm">
                            <MarkdownMessage content={msg.content} />
                          </div>
                          <div className="flex flex-wrap items-center gap-2 px-1 text-[11px] text-muted-foreground">
                            <Badge variant={msg.is_fallback ? "demo" : "purple"} className="text-[10px]">
                              {msg.is_fallback
                                ? "Rules-Based Demo Fallback"
                                : `Gemini (${msg.provider_used})`}
                            </Badge>
                            {msg.tokens_used ? (
                              <span>{msg.tokens_used} tokens</span>
                            ) : null}
                            <button
                              type="button"
                              onClick={() => void handleCopy(msg.id, msg.content)}
                              className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-muted-foreground transition hover:bg-muted hover:text-foreground"
                            >
                              {copiedId === msg.id ? (
                                <>
                                  <Check className="h-3 w-3 text-emerald-500" />
                                  Copied
                                </>
                              ) : (
                                <>
                                  <Copy className="h-3 w-3" />
                                  Copy
                                </>
                              )}
                            </button>
                          </div>
                        </div>
                      </div>
                    )
                  )}

                  {streamingPendingUser ? (
                    <>
                      <div className="flex justify-end">
                        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-primary px-4 py-2.5 text-sm leading-relaxed text-primary-foreground shadow-sm sm:max-w-[75%]">
                          <p className="whitespace-pre-wrap">{streamingPendingUser}</p>
                        </div>
                      </div>
                      <div className="flex items-start gap-3.5">
                        <span className="mt-0.5 flex h-7 w-7 shrink-0 animate-pulse items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 via-indigo-600 to-cyan-500 text-white shadow-sm">
                          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                        </span>
                        <div className="min-w-0 flex-1 space-y-2">
                          <div className="rounded-2xl border border-border/60 bg-card/55 px-4 py-3.5 backdrop-blur-sm">
                            {streamingContent ? (
                              <MarkdownMessage content={streamingContent} />
                            ) : (
                              <p className="text-sm text-muted-foreground">Thinking...</p>
                            )}
                          </div>
                        </div>
                      </div>
                    </>
                  ) : null}
                  <div ref={messagesEndRef} />
                </div>
              )}
            </div>

            {/* Bottom ChatGPT / Gemini Composer Bar */}
            <div className="shrink-0 border-t border-border/70 bg-card/50 px-4 py-3 sm:px-6">
              <div className="mx-auto max-w-3xl space-y-2">
                {sendMessageMutation.isError ? (
                  <div
                    role="alert"
                    className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-200"
                  >
                    {sendMessageMutation.error instanceof ApiError
                      ? sendMessageMutation.error.message
                      : "Could not send message."}
                  </div>
                ) : null}

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void handleSendText(prompt);
                  }}
                  className="flex items-end gap-2 rounded-2xl border border-border/80 bg-background/80 p-2 shadow-sm transition focus-within:border-primary/50 focus-within:ring-2 focus-within:ring-ring/20"
                >
                  <Label htmlFor="ai-prompt-input" className="sr-only">
                    Ask the AI Career Assistant
                  </Label>
                  <textarea
                    ref={composerRef}
                    id="ai-prompt-input"
                    rows={1}
                    value={prompt}
                    onChange={(e) => {
                      setPrompt(e.target.value);
                      e.target.style.height = "auto";
                      e.target.style.height = `${Math.min(e.target.scrollHeight, 140)}px`;
                    }}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        void handleSendText(prompt);
                      }
                    }}
                    placeholder="Message PathPilot AI (Enter to send, Shift+Enter for new line)..."
                    className="sidebar-scroll max-h-36 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none"
                  />
                  <Button
                    type="submit"
                    variant="accent"
                    size="sm"
                    className="h-9 shrink-0 rounded-xl px-3.5"
                    disabled={
                      sendMessageMutation.isPending ||
                      createConvMutation.isPending ||
                      !prompt.trim()
                    }
                  >
                    <Send className="h-4 w-4" aria-hidden="true" />
                    <span className="hidden sm:inline">
                      {sendMessageMutation.isPending ? "Sending..." : "Send"}
                    </span>
                  </Button>
                </form>
                <p className="flex items-center justify-center gap-1.5 text-[11px] text-muted-foreground">
                  <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  Guidance is advisory for career planning; verify employer criteria directly.
                </p>
              </div>
            </div>
          </section>
        </div>
      </div>

      <Modal
        open={Boolean(confirmDeleteConv)}
        onClose={() => setConfirmDeleteConv(null)}
        title="Delete Conversation?"
        description="This permanently deletes this conversation thread and all of its messages. This action cannot be undone."
        footer={
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setConfirmDeleteConv(null)}
              disabled={deleteConvMutation.isPending}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={deleteConvMutation.isPending || !confirmDeleteConv}
              onClick={() => {
                if (confirmDeleteConv) {
                  deleteConvMutation.mutate(confirmDeleteConv.id);
                }
              }}
            >
              {deleteConvMutation.isPending ? "Deleting..." : "Delete Chat"}
            </Button>
          </div>
        }
      >
        <p className="rounded-xl border border-border bg-muted/40 px-3.5 py-2.5 text-sm font-medium text-foreground">
          {confirmDeleteConv?.title}
        </p>
      </Modal>
    </AppShell>
  );
}
