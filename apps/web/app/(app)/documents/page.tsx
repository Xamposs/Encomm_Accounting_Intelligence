import { FileText } from "lucide-react";

import PlaceholderPage from "@/features/placeholder/placeholder-page";

export const metadata = { title: "Έγγραφα" };

export default function DocumentsPage() {
  return (
    <PlaceholderPage
      title="Έγγραφα"
      description="Διαχείριση εγγράφων, εξαγωγή κειμένου και συσχέτιση με συναλλαγές."
      icon={FileText}
      scope={[
        "Κεντρική αποθήκη εγγράφων ανά επιχείρηση με μεταδεδομένα",
        "Εξαγωγή κειμένου (OCR) από παραστατικά και συσχέτιση με εγγραφές",
        "Σύνδεση εγγράφων με συγκεκριμένα ευρήματα και τεκμηριώσεις",
      ]}
    />
  );
}