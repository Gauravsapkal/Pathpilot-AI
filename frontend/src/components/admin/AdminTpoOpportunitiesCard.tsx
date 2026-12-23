import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldAlert, Trash2 } from "lucide-react";
import { useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError, apiRequest } from "@/lib/api";

export interface AdminTpoOpportunity {
  id: string;
  tpo_profile_id: string;
  institution_name: string;
  officer_email: string;
  title: string;
  company: string;
  opportunity_type: string;
  opportunity_status: "draft" | "published" | "closed" | "expired";
  location: string;
  deadline_at: string | null;
  created_at: string;
}

const STATUS_BADGE: Record<
  AdminTpoOpportunity["opportunity_status"],
  "secondary" | "success" | "warning" | "danger"
> = {
  draft: "secondary",
  published: "success",
  closed: "warning",
  expired: "danger",
};

export function AdminTpoOpportunitiesCard() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const oppsQuery = useQuery({
    queryKey: ["admin", "tpo-opportunities", statusFilter],
    queryFn: () => {
      const qs = statusFilter ? `?opportunity_status=${encodeURIComponent(statusFilter)}` : "";
      return apiRequest<AdminTpoOpportunity[]>(`/admin/tpo-opportunities${qs}`);
    },
  });

  const moderateMutation = useMutation({
    mutationFn: ({
      id,
      status,
    }: {
      id: string;
      status: "published" | "closed";
    }) =>
      apiRequest<AdminTpoOpportunity>(`/admin/tpo-opportunities/${id}/moderate`, {
        method: "PATCH",
        body: JSON.stringify({
          opportunity_status: status,
          reason:
            status === "closed"
              ? "Closed during admin placement moderation review"
              : "Restored to published during admin review",
        }),
      }),
    onSuccess: (res) => {
      setFeedback(`Updated "${res.data.title}" to ${res.data.opportunity_status}.`);
      void queryClient.invalidateQueries({ queryKey: ["admin", "tpo-opportunities"] });
      void queryClient.invalidateQueries({ queryKey: ["admin", "audit"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<void>(`/admin/tpo-opportunities/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      setFeedback("Institutional opportunity deleted and audit logged.");
      void queryClient.invalidateQueries({ queryKey: ["admin", "tpo-opportunities"] });
      void queryClient.invalidateQueries({ queryKey: ["admin", "audit"] });
    },
  });

  const items = oppsQuery.data?.data ?? [];

  return (
    <Card>
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <CardTitle className="flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            Institutional Opportunity Moderation
          </CardTitle>
          <CardDescription>
            Review, close, republish, or remove TPO-posted placement opportunities across institutions
          </CardDescription>
        </div>
        <div className="w-full sm:w-48">
          <Select
            aria-label="Filter institutional opportunities by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All Statuses</option>
            <option value="published">Published</option>
            <option value="draft">Draft</option>
            <option value="closed">Closed</option>
            <option value="expired">Expired</option>
          </Select>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {feedback ? (
          <p className="rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-900 dark:border dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200">{feedback}</p>
        ) : null}

        {moderateMutation.isError || deleteMutation.isError ? (
          <p className="rounded-xl bg-red-50 px-3 py-2 text-xs text-red-900 dark:border dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
            {((moderateMutation.error || deleteMutation.error) instanceof ApiError
              ? (moderateMutation.error || deleteMutation.error)?.message
              : "Moderation action failed.")}
          </p>
        ) : null}

        {oppsQuery.isPending ? (
          <LoadingState rows={3} />
        ) : oppsQuery.isError ? (
          <ErrorState
            description={
              oppsQuery.error instanceof ApiError
                ? oppsQuery.error.message
                : "Could not load TPO opportunities."
            }
            onRetry={() => void oppsQuery.refetch()}
          />
        ) : items.length === 0 ? (
          <EmptyState
            title="No institutional opportunities found"
            description="Opportunities posted by approved campus TPOs will appear here for moderation."
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Opportunity</TableHead>
                <TableHead>Institution / Officer</TableHead>
                <TableHead>Type</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Deadline</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((item) => (
                <TableRow key={item.id}>
                  <TableCell>
                    <p className="font-semibold text-foreground">{item.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {item.company} • {item.location}
                    </p>
                  </TableCell>
                  <TableCell>
                    <p className="text-sm text-foreground">{item.institution_name}</p>
                    <p className="text-xs text-muted-foreground">{item.officer_email}</p>
                  </TableCell>
                  <TableCell className="capitalize">
                    {item.opportunity_type.replace(/_/g, " ")}
                  </TableCell>
                  <TableCell>
                    <Badge variant={STATUS_BADGE[item.opportunity_status]}>
                      {item.opportunity_status}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground">
                    {item.deadline_at ? new Date(item.deadline_at).toLocaleDateString() : "—"}
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="inline-flex flex-wrap justify-end gap-2">
                      {item.opportunity_status === "published" ? (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={moderateMutation.isPending}
                          onClick={() =>
                            moderateMutation.mutate({ id: item.id, status: "closed" })
                          }
                        >
                          Close
                        </Button>
                      ) : item.opportunity_status === "closed" ? (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={moderateMutation.isPending}
                          onClick={() =>
                            moderateMutation.mutate({ id: item.id, status: "published" })
                          }
                        >
                          Re-publish
                        </Button>
                      ) : null}
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={deleteMutation.isPending}
                        onClick={() => deleteMutation.mutate(item.id)}
                        aria-label={`Delete ${item.title}`}
                      >
                        <Trash2 className="h-3.5 w-3.5 text-red-600" aria-hidden="true" />
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
