import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Lock, MessageSquarePlus, Send, ShieldAlert, Sparkles } from "lucide-react";
import * as React from "react";
import { Link } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
  "How do I prepare for technical and HR interviews?",
];

export function AssistantPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [newTitle, setNewTitle] = React.useState("Career Planning Chat");
  const [careerSlug, setCareerSlug] = React.useState("data-analyst");
  const [selectedConvId, setSelectedConvId] = React.useState<string | null>(null);
  const [prompt, setPrompt] = React.useState("");
  const [streamingContent, setStreamingContent] = React.useState("");
  const [streamingPendingUser, setStreamingPendingUser] = React.useState<string | null>(null);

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

  const conversations = conversationsQuery.data?.data ?? [];
  const activeId = selectedConvId ?? conversations[0]?.id ?? null;

  const detailQuery = useQuery({
    queryKey: ["ai-conversation", activeId],
    queryFn: () => apiRequest<AIConversationDetail>(`/ai/conversations/${activeId}/messages`),
    enabled: Boolean(activeId),
  });

  const createConvMutation = useMutation({
    mutationFn: () =>
      apiRequest<AIConversationSummary>("/ai/conversations", {
        method: "POST",
        body: JSON.stringify({
          title: newTitle.trim() || "Career Guidance Chat",
          career_id: careerSlug || null,
        }),
      }),
    onSuccess: (res) => {
      setSelectedConvId(res.data.id);
      void queryClient.invalidateQueries({ queryKey: ["ai-conversations"] });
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
      void queryClient.invalidateQueries({ queryKey: ["ai-conversation", vars.convId] });
      void queryClient.invalidateQueries({ queryKey: ["ai-conversations"] });
    },
    onError: () => {
      setStreamingContent("");
      setStreamingPendingUser(null);
    },
  });

  const careers = careersQuery.data?.data ?? [];
  const activeDetail = detailQuery.data?.data;

  return (
    <AppShell title="AI Career Assistant" mode="student">
      <div className="flex flex-col gap-3 rounded-2xl border border-indigo-100 bg-indigo-50/50 p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-2.5 text-sm">
          {user?.ai_data_consent ? (
            <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-indigo-700" aria-hidden="true" />
          ) : (
            <Lock className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          )}
          <div>
            <p className="font-semibold text-foreground">
              {user?.ai_data_consent
                ? aiStatus?.active_provider_mode === "gemini"
                  ? `Google Gemini Live (${aiStatus.model})`
                  : aiStatus && !aiStatus.gemini_configured
                    ? "AI Data Consent Enabled · Server Running in Rules Demo Mode"
                    : "AI Data Consent Enabled (PII-Minimized Career Context Active)"
                : "Privacy Mode Active — Rules-Based Local Guidance"}
            </p>
            <p className="text-xs text-muted-foreground">
              {user?.ai_data_consent
                ? aiStatus && !aiStatus.gemini_configured
                  ? "Add GEMINI_API_KEY in backend environment variables to activate live Gemini responses across chat, resume autofill, and interview coaching."
                  : "Only skills, education tier, and target career metadata are shared; personal identity (name, email, institution) is stripped."
                : "Personal profile context is never sent to external LLMs while consent is off. Responses run cleanly in local rules-based demo mode."}
            </p>
          </div>
        </div>
        <Link to="/settings">
          <Button size="sm" variant="outline">
            Manage Consent in Settings
          </Button>
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-4">
          <Card>
            <CardHeader>
              <CardTitle>Start New Thread</CardTitle>
              <CardDescription>Optionally scope advice to a target career track</CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  createConvMutation.mutate();
                }}
                className="space-y-3"
              >
                <div className="space-y-1">
                  <Label htmlFor="ai-thread-title">Thread title</Label>
                  <Input
                    id="ai-thread-title"
                    value={newTitle}
                    onChange={(e) => setNewTitle(e.target.value)}
                    placeholder="e.g., Data Analyst Roadmap Q&A"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="ai-thread-career">Target career</Label>
                  <Select
                    id="ai-thread-career"
                    value={careerSlug}
                    onChange={(e) => setCareerSlug(e.target.value)}
                  >
                    <option value="">General Career Guidance</option>
                    {careers.map((c) => (
                      <option key={c.slug} value={c.slug}>
                        {c.title}
                      </option>
                    ))}
                  </Select>
                </div>
                <Button
                  type="submit"
                  variant="accent"
                  className="w-full"
                  disabled={createConvMutation.isPending}
                >
                  <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
                  {createConvMutation.isPending ? "Creating..." : "New Chat Thread"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Your Threads</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {conversationsQuery.isPending ? (
                <LoadingState rows={2} />
              ) : conversations.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  No conversations yet. Start a new thread above.
                </p>
              ) : (
                conversations.map((conv) => (
                  <button
                    key={conv.id}
                    type="button"
                    onClick={() => setSelectedConvId(conv.id)}
                    className={cn(
                      "w-full rounded-xl border p-3 text-left transition",
                      activeId === conv.id
                        ? "border-indigo-600 bg-indigo-50/70"
                        : "border-border hover:bg-muted/40"
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-semibold text-foreground">
                        {conv.title}
                      </span>
                      <Badge variant={conv.used_profile_context ? "success" : "demo"}>
                        {conv.active_provider_mode === "rules_demo"
                          ? "Rules Demo"
                          : conv.active_provider_mode}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {conv.career_title ?? "General guidance"}
                    </p>
                  </button>
                ))
              )}
            </CardContent>
          </Card>
        </div>

        <Card className="flex min-h-[540px] flex-col lg:col-span-8">
          <CardHeader className="border-b border-border">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Bot className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                  {activeDetail ? activeDetail.title : "AI Career Assistant Workspace"}
                </CardTitle>
                <CardDescription>
                  {activeDetail?.career_title
                    ? `Focused on ${activeDetail.career_title}`
                    : "Select or start a thread to ask career, skill-gap, or resume questions"}
                </CardDescription>
              </div>
              {activeDetail ? (
                <Badge variant={activeDetail.used_profile_context ? "success" : "demo"}>
                  {activeDetail.used_profile_context ? "Context Enabled" : "No PII Shared"}
                </Badge>
              ) : null}
            </div>
          </CardHeader>

          <CardContent className="flex flex-1 flex-col justify-between gap-4 pt-4">
            {!activeId ? (
              <EmptyState
                icon={<Bot className="h-6 w-6" aria-hidden="true" />}
                title="Start your first career conversation"
                description="Create a thread on the left to ask about learning priorities, projects, resumes, or interview prep."
              />
            ) : detailQuery.isPending ? (
              <LoadingState rows={4} />
            ) : detailQuery.isError ? (
              <ErrorState
                description={
                  detailQuery.error instanceof ApiError
                    ? detailQuery.error.message
                    : "Could not load conversation messages."
                }
                onRetry={() => void detailQuery.refetch()}
              />
            ) : (
              <>
                <div className="max-h-[380px] flex-1 space-y-3 overflow-y-auto pr-1">
                  {activeDetail?.messages.length === 0 ? (
                    <div className="space-y-3 rounded-xl border border-dashed border-border p-4 text-sm text-muted-foreground">
                      <p>Ask a question below or pick a starter prompt:</p>
                      <div className="flex flex-wrap gap-2">
                        {QUICK_PROMPTS.map((q) => (
                          <Button
                            key={q}
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => setPrompt(q)}
                          >
                            {q}
                          </Button>
                        ))}
                      </div>
                    </div>
                  ) : (
                    activeDetail?.messages.map((msg) => (
                      <div
                        key={msg.id}
                        className={cn(
                          "rounded-2xl border p-3.5 text-sm",
                          msg.role === "user"
                            ? "ml-8 border-indigo-200 bg-indigo-50/70"
                            : "mr-8 border-border bg-card"
                        )}
                      >
                        <div className="mb-1.5 flex items-center justify-between gap-2 text-xs">
                          <span className="font-semibold capitalize text-foreground">
                            {msg.role === "user" ? "You" : "PathPilot Assistant"}
                          </span>
                          {msg.role === "assistant" ? (
                            <Badge variant={msg.is_fallback ? "demo" : "purple"}>
                              {msg.is_fallback
                                ? "Rules-Based Demo Fallback"
                                : `Provider: ${msg.provider_used}`}
                            </Badge>
                          ) : null}
                        </div>
                        <p className="whitespace-pre-line leading-relaxed text-foreground">
                          {msg.content}
                        </p>
                      </div>
                    ))
                  )}
                  {streamingPendingUser ? (
                    <div className="ml-8 rounded-2xl border border-indigo-200 bg-indigo-50/70 p-3.5 text-sm">
                      <div className="mb-1.5 flex items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-foreground">You</span>
                      </div>
                      <p className="whitespace-pre-line leading-relaxed text-foreground">
                        {streamingPendingUser}
                      </p>
                    </div>
                  ) : null}
                  {streamingPendingUser ? (
                    <div className="mr-8 rounded-2xl border border-border bg-card p-3.5 text-sm">
                      <div className="mb-1.5 flex items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-foreground">PathPilot Assistant</span>
                        <Badge variant="purple">Streaming...</Badge>
                      </div>
                      <p className="whitespace-pre-line leading-relaxed text-foreground">
                        {streamingContent || "Thinking..."}
                      </p>
                    </div>
                  ) : null}
                </div>

                {sendMessageMutation.isError ? (
                  <div
                    role="alert"
                    className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-900"
                  >
                    {sendMessageMutation.error instanceof ApiError
                      ? sendMessageMutation.error.message
                      : "Could not send message."}
                  </div>
                ) : null}

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (activeId && prompt.trim()) {
                      sendMessageMutation.mutate({ convId: activeId, content: prompt.trim() });
                    }
                  }}
                  className="space-y-2 border-t border-border pt-3"
                >
                  <div className="flex gap-2">
                    <Label htmlFor="ai-prompt-input" className="sr-only">
                      Ask the AI Career Assistant
                    </Label>
                    <Input
                      id="ai-prompt-input"
                      value={prompt}
                      onChange={(e) => setPrompt(e.target.value)}
                      placeholder="Ask about skill gaps, resume bullets, or interview prep..."
                    />
                    <Button
                      type="submit"
                      variant="accent"
                      disabled={sendMessageMutation.isPending || !prompt.trim()}
                    >
                      <Send className="h-4 w-4" aria-hidden="true" />
                      {sendMessageMutation.isPending ? "Sending..." : "Send"}
                    </Button>
                  </div>
                  <p className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                    <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    Guidance is advisory for career planning; verify employer criteria directly.
                  </p>
                </form>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
