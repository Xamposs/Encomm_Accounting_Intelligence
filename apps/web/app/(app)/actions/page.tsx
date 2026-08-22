import { History } from "lucide-react";

import PlaceholderPage from "@/features/placeholder/placeholder-page";

export const metadata = { title: "Αρχείο Ενεργειών" };

export default function ActionsPage() {
  return (
    <PlaceholderPage
      title="Αρχείο Ενεργειών"
      description="Αδιάβλητο αρχείο καταγραφής ενεργειών (audit log) για συμμόρφωση και έλεγχο."
      icon={History}
      scope={[
        "Καταγραφή όλων των ενεργειών (εκτελέσεις αντιπαραβολής, τροποποιήσεις, κτ.)",
        "Αναζήτηση και φιλτράρισμα ανά επιχείρηση, χρήστη και χρονικό διάστημα",
        "Ακεραιότητα καταγραφών για έλεγχο και για συμμόρφωση",
      ]}
    />
  );
}