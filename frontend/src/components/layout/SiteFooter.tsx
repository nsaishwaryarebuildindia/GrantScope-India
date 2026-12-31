import Link from "next/link";
import { Compass } from "lucide-react";
import { PRIMARY_CATEGORIES, SITE_NAME } from "@/lib/constants";

export function SiteFooter() {
  const firstHalf = PRIMARY_CATEGORIES.slice(0, 5);
  const secondHalf = PRIMARY_CATEGORIES.slice(5);

  return (
    <footer className="border-t border-slate-200 bg-navy-950 text-slate-300">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-3">
            <div className="flex items-center gap-2.5 text-white">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 text-white">
                <Compass className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="text-base font-bold tracking-tight">
                {SITE_NAME}
              </span>
            </div>
            <p className="text-sm leading-relaxed text-slate-400">
              A centralized intelligence platform helping Indian NGOs, social
              enterprises, CSR teams, and development practitioners discover
              verified funding opportunities from official sources.
            </p>
          </div>

          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-white">
              Funding Categories
            </h3>
            <ul className="space-y-2 text-sm">
              {firstHalf.map((cat) => (
                <li key={cat.slug}>
                  <Link
                    href={`/categories/${cat.slug}`}
                    className="text-slate-400 transition-colors hover:text-white"
                  >
                    {cat.name}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-white">
              More Categories
            </h3>
            <ul className="space-y-2 text-sm">
              {secondHalf.map((cat) => (
                <li key={cat.slug}>
                  <Link
                    href={`/categories/${cat.slug}`}
                    className="text-slate-400 transition-colors hover:text-white"
                  >
                    {cat.name}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-white">
              Platform
            </h3>
            <ul className="space-y-2 text-sm">
              <li>
                <Link
                  href="/opportunities"
                  className="text-slate-400 transition-colors hover:text-white"
                >
                  Browse All Opportunities
                </Link>
              </li>
              <li>
                <Link
                  href="/about"
                  className="text-slate-400 transition-colors hover:text-white"
                >
                  About &amp; Methodology
                </Link>
              </li>
              <li>
                <Link
                  href="/contact"
                  className="text-slate-400 transition-colors hover:text-white"
                >
                  Contact Us
                </Link>
              </li>
              <li>
                <Link
                  href="/privacy"
                  className="text-slate-400 transition-colors hover:text-white"
                >
                  Privacy Policy
                </Link>
              </li>
              <li>
                <Link
                  href="/terms"
                  className="text-slate-400 transition-colors hover:text-white"
                >
                  Terms of Use
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 flex flex-col items-start justify-between gap-3 border-t border-white/10 pt-6 text-xs text-slate-400 sm:flex-row sm:items-center">
          <p>
            &copy; {new Date().getFullYear()} {SITE_NAME}. All opportunity links
            attribute their original official source.
          </p>
          <p>
            Verify all eligibility rules and deadlines on the funder&apos;s
            official website before applying.
          </p>
        </div>
      </div>
    </footer>
  );
}
