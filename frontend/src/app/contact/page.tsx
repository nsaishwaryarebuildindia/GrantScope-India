import type { Metadata } from "next";
import { ContactForm } from "@/components/home/ContactForm";
import { NewsletterForm } from "@/components/home/NewsletterForm";
import { SITE_NAME } from "@/lib/constants";

export const metadata: Metadata = {
  title: "Contact Us",
  description: `Get in touch with ${SITE_NAME} to suggest an official funding source or report a correction.`,
};

export default function ContactPage() {
  return (
    <div className="bg-surface-muted/60 py-12 sm:py-16">
      <div className="mx-auto max-w-4xl space-y-8 px-4 sm:px-6 lg:px-8">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-10">
          <h1 className="text-3xl font-bold tracking-tight text-navy-900">
            Contact {SITE_NAME}
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-slate-600">
            Suggest an official CSR funding call, government scheme, or
            statutory board notice, or report an update or correction to an
            existing announcement. Submissions are stored securely for our team
            to review.
          </p>
          <p className="mt-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm text-slate-700">
            Official support email:{" "}
            <a
              href="mailto:contact.rebuildindia@gmail.com"
              className="font-semibold text-teal-700 hover:underline"
            >
              contact.rebuildindia@gmail.com
            </a>
          </p>

          <div className="mt-6">
            <ContactForm />
          </div>
        </div>

        <NewsletterForm />
      </div>
    </div>
  );
}
