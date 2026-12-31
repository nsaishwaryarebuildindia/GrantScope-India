import type { Metadata } from "next";
import Link from "next/link";
import { SITE_NAME } from "@/lib/constants";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description: `How ${SITE_NAME} collects, protects, and handles account, document, subscriber, and official LinkedIn Company Page data.`,
};

export default function PrivacyPage() {
  return (
    <div className="bg-surface-muted/60 py-12 sm:py-16">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-10">
          <h1 className="text-3xl font-bold tracking-tight text-navy-900">
            Privacy Policy
          </h1>
          <p className="mt-2 text-xs font-medium text-slate-500">
            Draft prepared for Rebuild India Foundation legal review prior to
            public submission (including LinkedIn Developer App review).
          </p>

          <div className="mt-6 space-y-5 text-sm leading-relaxed text-slate-700">
            <p>
              {SITE_NAME}, a CSR and grant intelligence platform operated by
              Rebuild India Foundation, is committed to protecting the privacy
              and security of visitors, nonprofit organisations, newsletter
              subscribers, and administrators.
            </p>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                1. Information We Collect
              </h2>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong>NGO Account &amp; Profile Information:</strong> When
                  an NGO registers on the portal, we collect name, work email
                  address, hashed password, organisation name, legal structure,
                  registration number, year established, operating state and
                  districts, focus sectors, annual budget band, website URL,
                  summary of capabilities, and self-declared registration flags
                  (12A, 80G, CSR-1, FCRA).
                </li>
                <li>
                  <strong>Email Verification &amp; Account Security:</strong>{" "}
                  We store email verification status, verification timestamps,
                  notification preferences, and rate-limiting metadata. Passwords
                  are stored using bcrypt hashing and never in plaintext.
                  Authentication uses HttpOnly session cookies.
                </li>
                <li>
                  <strong>Saved Opportunities &amp; Application Tracking:</strong>{" "}
                  Bookmarked opportunities, application workflow statuses, and
                  private notes submitted by authenticated NGOs are isolated per
                  account.
                </li>
                <li>
                  <strong>Newsletter &amp; Contact Submissions:</strong> Email
                  addresses, optional organisation names, category preferences,
                  and contact form inquiries submitted voluntarily through the
                  website.
                </li>
              </ul>
            </section>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                2. NGO Registration Certificate Uploads (Architecture &amp; Current Status)
              </h2>
              <p>
                {SITE_NAME} includes support for NGOs to upload registration
                certificates (<strong>12A</strong>, <strong>80G</strong>,{" "}
                <strong>CSR-1</strong>, and <strong>FCRA</strong>) in PDF, JPEG,
                or PNG format (up to 5 MB each) for private administrator
                verification.
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong>Private Storage Design:</strong> Documents are
                  designed to be stored in private S3-compatible object storage
                  (planned provider: Cloudflare R2) with opaque UUID keys, no
                  public URLs, no storage on temporary application-server disks,
                  and short-lived presigned download links accessible only to
                  the owning NGO and authorised administrators.
                </li>
                <li>
                  <strong>Current Status:</strong> Production Cloudflare R2
                  object storage is <strong>not yet configured or active</strong>
                  ; document uploads remain disabled in production until
                  explicitly enabled.
                </li>
                <li>
                  <strong>Security Notice:</strong> Uploaded files undergo file
                  signature (magic-byte), MIME, size, and PDF structural
                  validation only. Automated <strong>antivirus/malware scanning
                  is not currently active</strong>, and documents are clearly
                  labelled as unscanned for administrators.
                </li>
              </ul>
            </section>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                3. Official LinkedIn Company Page Integration (Planned / Inactive)
              </h2>
              <p>
                {SITE_NAME} is designed to connect solely to the{" "}
                <strong>Rebuild India Foundation LinkedIn Company Page</strong>{" "}
                through LinkedIn&apos;s official OAuth 2.0 and Posts APIs once
                Developer App approval is obtained.
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  We will read posts published only by our own authorised
                  Company Page to identify and stage potential CSR funding or
                  grant announcements for human review.
                </li>
                <li>
                  We do <strong>not</strong> scrape LinkedIn, perform global
                  keyword discovery across third-party profiles, or access other
                  organisations&apos; private LinkedIn data.
                </li>
                <li>
                  OAuth tokens are encrypted at rest using Fernet authenticated
                  encryption and are never exposed to browsers or logs. Single-use
                  CSRF state tokens protect the authorization callback.
                </li>
              </ul>
            </section>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                4. Third-Party Services Used by the Platform
              </h2>
              <p>
                Depending on the active deployment configuration, {SITE_NAME}{" "}
                integrates with:
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong>Neon PostgreSQL:</strong> Managed relational database
                  hosting platform data.
                </li>
                <li>
                  <strong>Redis Cloud:</strong> Rate limiting, OAuth state
                  management, and distributed locking.
                </li>
                <li>
                  <strong>Resend:</strong> Transactional email delivery (account
                  verification, password resets, and opted-in alerts when
                  configured).
                </li>
                <li>
                  <strong>Google Gemini API:</strong> Structured extraction and
                  classification of publicly accessible funding announcements.
                </li>
                <li>
                  <strong>Render:</strong> Cloud hosting for the frontend and
                  backend web services.
                </li>
                <li>
                  <strong>Planned (not yet active):</strong> Cloudflare R2
                  (private document storage) and LinkedIn APIs (owned Company
                  Page sync).
                </li>
              </ul>
              <p>
                We do not sell user, NGO, or subscriber personal information to
                third parties. External application links direct users to the
                funder&apos;s official website, which is governed by its own
                privacy policy.
              </p>
            </section>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                5. Data Access, Retention &amp; Deletion Requests
              </h2>
              <p>
                Authenticated NGOs can view and update their organisation
                profile, adjust optional email notification preferences, and
                delete uploaded registration documents directly from the NGO
                dashboard. Essential account and security emails (such as email
                verification and password resets) cannot be disabled while an
                account remains active.
              </p>
              <p>
                To request access to, correction of, or deletion of your account
                or contact submission data, or for privacy-related questions,
                please email{" "}
                <a
                  href="mailto:contact.rebuildindia@gmail.com"
                  className="font-medium text-teal-700 hover:underline"
                >
                  contact.rebuildindia@gmail.com
                </a>{" "}
                or submit a request through the{" "}
                <Link
                  href="/contact"
                  className="font-medium text-teal-700 hover:underline"
                >
                  Contact page
                </Link>
                . Specific retention periods, legal entity registration
                details, and grievance-officer information should be confirmed
                by Rebuild India Foundation legal counsel prior to public
                launch.
              </p>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
