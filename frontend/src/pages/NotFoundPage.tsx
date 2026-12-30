import { Link } from "react-router-dom";
import { Button } from "@/components/ui/Button";

export function NotFoundPage() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <p className="font-mono text-sm font-semibold text-brand-violet">404</p>
      <h1 className="mt-2 font-display text-3xl font-bold text-ink">Page not found</h1>
      <p className="mt-2 max-w-md text-sm text-ink-muted">
        The route you requested does not exist in the Zenex 2.0 foundation shell.
      </p>
      <Link to="/" className="mt-6">
        <Button>Return to Overview</Button>
      </Link>
    </div>
  );
}
