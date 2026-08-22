import { Bot } from "lucide-react";

import PlaceholderPage from "@/features/placeholder/placeholder-page";

export const metadata = { title: "Βοηθός AI" };

export default function AssistantPage() {
  return (
    <PlaceholderPage
      title="Βοηθός AI"
      description="Βοηθός Λογιστικής Νοημοσύνης — απαντήσεις βασισμένες σε τεκμηρίωση από τα δεδομένα του συστήματος."
      icon={Bot}
      scope={[
        "Η ενότητα δεν είναι ενεργή: κανένα μοντέλο τεχνητής νοημοσύνης δεν είναι συνδεδεμένο",
        "Ο βοηθός θα απαντά μόνο βάσει των δεδομένων του χαρτοφυλακίου, με παραπομπές σε τεκμήρια",
        "Δεν θα παρέχει αυτόνομες φορολογικές κρίσεις ούτε πραγματικές υποβολές",
      ]}
    />
  );
}