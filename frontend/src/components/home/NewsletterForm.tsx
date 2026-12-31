"use client";

import { useState, FormEvent } from "react";
import { CheckCircle2, Mail } from "lucide-react";
import { subscribeNewsletter } from "@/lib/api";

export function NewsletterForm() {
  const [email, setEmail] = useState("");
  const [organisationName, setOrganisationName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setSuccessMessage(null);
    setErrorMessage(null);

    const res = await subscribeNewsletter({
      email: email.trim(),
      organisation_name: organisationName.trim() || undefined,
    });

    setSubmitting(false);

    if (res.error || !res.data) {
      setErrorMessage(
        res.error || "Unable to complete subscription right now."
      );
      return;
    }

    setSuccessMessage(res.data.message);
    setEmail("");
    setOrganisationName("");
  }

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
      <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="max-w-xl">
          <div className="mb-2 inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
            <Mail className="h-3.5 w-3.5" aria-hidden="true" />
            Funding Alerts
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-navy-900">
            Stay updated on verified funding calls
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-600">
            Receive concise digests when new CSR calls, government schemes, and
            foundation grants are verified and published. No spam.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="w-full max-w-md space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="newsletter-email" className="sr-only">
                Email address
              </label>
              <input
                id="newsletter-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Work email *"
                className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-navy-900 placeholder:text-slate-400 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
              />
            </div>
            <div>
              <label htmlFor="newsletter-org" className="sr-only">
                Organisation name (optional)
              </label>
              <input
                id="newsletter-org"
                type="text"
                value={organisationName}
                onChange={(e) => setOrganisationName(e.target.value)}
                placeholder="Organisation (optional)"
                className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-navy-900 placeholder:text-slate-400 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-forest-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-forest-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? "Subscribing..." : "Subscribe to Funding Alerts"}
          </button>

          {successMessage && (
            <p className="flex items-center gap-1.5 text-sm font-medium text-emerald-700">
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              {successMessage}
            </p>
          )}
          {errorMessage && (
            <p className="text-sm font-medium text-red-700">{errorMessage}</p>
          )}
        </form>
      </div>
    </div>
  );
}
