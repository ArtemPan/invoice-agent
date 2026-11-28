import { CircleX, TriangleAlert } from "lucide-react";

import type { Issue } from "@/api/types";
import { Card, CardHeader } from "@/components/ui/card";

import { issueTitle } from "./issue-titles";

export function IssuesList({ issues }: { issues: Issue[] }) {
  if (issues.length === 0) {
    return null;
  }
  return (
    <Card>
      <CardHeader title={`${issues.length} ${issues.length === 1 ? "problem" : "problems"} found by the checks`} />
      <ul className="divide-y divide-line">
        {issues.map((issue) => (
          <li key={`${issue.code}-${issue.field}`} className="flex gap-3 px-5 py-3 text-sm">
            {issue.severity === "error" ? (
              <CircleX aria-label="Error" className="mt-0.5 size-4 shrink-0 text-red-600" />
            ) : (
              <TriangleAlert aria-label="Warning" className="mt-0.5 size-4 shrink-0 text-amber-600" />
            )}
            <div>
              <p className="font-medium">{issueTitle(issue.code)}</p>
              <p className="text-muted">{issue.message}</p>
              <p className="mt-1 font-mono text-xs text-muted">{issue.field}</p>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}
