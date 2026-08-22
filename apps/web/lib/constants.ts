import type { LucideIcon } from "lucide-react";
import {
  AlertTriangle,
  Bot,
  Building2,
  FileText,
  History,
  LayoutDashboard,
  ShieldCheck,
} from "lucide-react";

/** Όνομα προϊόντος και περιγραφή — σταθερά ελληνικά κείμενα της εφαρμογής. */
export const APP_NAME = "ENCOMM Accounting Intelligence";
export const APP_DESCRIPTION =
  "Κέντρο Λογιστικής Νοημοσύνης — έξυπνο επίπεδο λογιστικής ανάλυσης για λογιστικά γραφεία.";

export const SYNTHETIC_DATA_NOTICE =
  "Λειτουργία επίδειξης: η πλατφόρμα χρησιμοποιεί συνθετικά δεδομένα. Δεν πραγματοποιούνται πραγματικές υποβολές προς την ΑΑΔΕ.";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  /** Ενότητες επόμενων φάσεων — εμφανίζονται ως μη ενεργές. */
  future?: boolean;
}

/** Πλοήγηση εφαρμογής χωρισμένη σε ενεργές ενότητες και μελλοντικές φάσεις. */
export const NAV_SECTIONS: { title: string; items: NavItem[] }[] = [
  {
    title: "Εργαστήριο",
    items: [
      { href: "/", label: "Επισκόπηση", icon: LayoutDashboard },
      { href: "/companies", label: "Επιχειρήσεις", icon: Building2 },
      { href: "/findings", label: "Ευρήματα", icon: AlertTriangle },
    ],
  },
  {
    title: "Επόμενες φάσεις",
    items: [
      { href: "/pre-audit", label: "Προέλεγχος", icon: ShieldCheck, future: true },
      { href: "/documents", label: "Έγγραφα", icon: FileText, future: true },
      { href: "/assistant", label: "Βοηθός AI", icon: Bot, future: true },
      { href: "/actions", label: "Αρχείο Ενεργειών", icon: History, future: true },
    ],
  },
];

export const ALL_NAV_ITEMS: NavItem[] = NAV_SECTIONS.flatMap((section) => section.items);

/**
 * Διεύθυνση του backend API.
 * Στο Docker ορίζεται ως build argument (NEXT_PUBLIC_*); τοπικά προεπιλογή.
 */
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";