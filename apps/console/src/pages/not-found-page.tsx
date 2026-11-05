import { Compass } from "lucide-react";
import { Link } from "react-router-dom";

import { Button, Card, EmptyState } from "@eaos/ui";

import { useDocumentTitle } from "../hooks/use-document-title";

export function NotFoundPage() {
  useDocumentTitle("Page not found");

  return (
    <Card className="mx-auto mt-8 max-w-2xl">
      <EmptyState
        icon={Compass}
        title="This page doesn’t exist"
        description="The address may be outdated, or the module may not have been built yet. Return to the Overview to continue."
        action={
          <Button asChild>
            <Link to="/">Back to Overview</Link>
          </Button>
        }
      />
    </Card>
  );
}
