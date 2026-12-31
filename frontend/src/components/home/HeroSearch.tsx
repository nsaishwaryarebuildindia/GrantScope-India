"use client";

import { useState, FormEvent } from "react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import { SEARCH_SUGGESTIONS } from "@/lib/constants";

export function HeroSearch() {
  const router = useRouter();
  const [query, setQuery] = useState("");

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const trimmed = query.trim();
    if (trimmed) {
      router.push(`/opportunities?q=${encodeURIComponent(trimmed)}`);
    } else {
      router.push("/opportunities");
    }
  }

  return (
    <div className="w-full max-w-2xl">
      <form
        onSubmit={handleSubmit}
        role="search"
        className="flex flex-col gap-2 rounded-xl border border-slate-200 bg-white p-2 shadow-sm sm:flex-row"
      >
        <label htmlFor="hero-search-input" className="sr-only">
          Search CSR funding, grants, and government schemes
        </label>
        <div className="flex flex-1 items-center gap-2.5 px-3">
          <Search className="h-5 w-5 shrink-0 text-slate-400" aria-hidden="true" />
          <input
            id="hero-search-input"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search grants, CSR calls, ministries, or sectors..."
            className="w-full bg-transparent py-2.5 text-sm text-navy-900 placeholder:text-slate-400 focus:outline-none"
          />
        </div>
        <button
          type="submit"
          className="inline-flex items-center justify-center rounded-lg bg-navy-900 px-6 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-navy-800"
        >
          Search Opportunities
        </button>
      </form>

      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-600">
        <span className="font-medium text-slate-500">Try:</span>
        {SEARCH_SUGGESTIONS.map((term) => (
          <button
            key={term}
            type="button"
            onClick={() =>
              router.push(`/opportunities?q=${encodeURIComponent(term)}`)
            }
            className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-navy-900 transition-colors hover:border-teal-600/50 hover:text-teal-700"
          >
            {term}
          </button>
        ))}
      </div>
    </div>
  );
}
