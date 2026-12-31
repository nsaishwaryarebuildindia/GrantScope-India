import type { Metadata } from "next";
import { SITE_NAME } from "@/lib/constants";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description: `Privacy policy for ${SITE_NAME}.`,
};

export default function PrivacyPage() {
  return (
    <div className="bg-surface-muted/60 py-12 sm:py-16">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-10">
          <h1 className="text-3xl font-bold tracking-tight text-navy-900">
            Privacy Policy
          </h1>
          <div className="mt-6 space-y-4 text-sm leading-relaxed text-slate-700">
            <p>
              {SITE_NAME} respects the privacy of visitors, nonprofit
              professionals, and newsletter subscribers.
            </p>
            <h2 className="pt-2 text-base font-semibold text-navy-900">
              Information We Collect
            </h2>
            <p>
              If you subscribe to funding alerts, we store your email address,
              optional organisation name, and optional category preferences in
              our database solely to deliver relevant opportunity updates.
            </p>
            <h2 className="pt-2 text-base font-semibold text-navy-900">
              Data Security &amp; Third Parties
            </h2>
            <p>
              We do not sell subscriber information to third parties. External
              application links take you directly to the funder&apos;s official
              website, which maintains its own privacy practices.
            </p>
            <h2 className="pt-2 text-base font-semibold text-navy-900">
              Note
            </h2>
            <p className="text-slate-600">
              This policy is a foundational template and should be reviewed by
              legal counsel before production launch.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
