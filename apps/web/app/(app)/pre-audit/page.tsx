import { ShieldCheck } from "lucide-react";

import PlaceholderPage from "@/features/placeholder/placeholder-page";

export const metadata = { title: "Προέλεγχος" };

export default function PreAuditPage() {
  return (
    <PlaceholderPage
      title="Προέλεγχος"
      description="Ετοιμότητα Ελέγχου (Audit Readiness) ανά επιχείρηση — προσδιοριστικοί έλεγχοι με εξηγήσιμη βαθμολογία."
      icon={ShieldCheck}
      scope={[
        "Υπολογισμός ετοιμότητας ελέγχου ανά επιχείρηση με προσδιοριστικούς κανόνες",
        "Λίστα ελέγχων (checklist) που πρέπει να ολοκληρώσει ο λογιστής πριν το κλείσιμο",
        "Εξηγήσιμη βαθμολογία και ανάλυση ανά κατηγορία κινδύνου",
        "Ένταξη ευρημάτων της αντιπαραβολής στον υπολογισμό της ετοιμότητας",
      ]}
    />
  );
}