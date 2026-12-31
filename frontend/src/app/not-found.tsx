import Link from "next/link";
import { FileQuestion } from "lucide-react";

export default function NotFound() {
  return (
    <div className="mx-auto flex max-w-2xl flex-col items-center justify-center px-4 py-24 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-full border border-slate-200 bg-slate-50 text-navy-900">
        <FileQuestion className="h-6 w-6" aria-hidden="true" />
      </div>
      <h1 className="text-2xl font-bold text-navy-900">Page not found</h1>
      <p className="mt-2 text-sm text-slate-600">
        The opportunity or page you requested could not be found or is no longer
        published.
      </p>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        <Link
          href="/opportunities"
          className="rounded-lg bg-navy-900 px-4 py-2 text-sm font-semibold text-white hover:bg-navy-800"
        >
          Browse Opportunities
        </Link>
        <Link
          href="/"
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-navy-900 hover:bg-slate-50"
        >
          Return Home
        </Link>
      </div>
    </div>
  );
}
