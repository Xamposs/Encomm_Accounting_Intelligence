"use client";

import type { ReactNode } from "react";
import { useId } from "react";

/**
 * Προσβάσιμες καρτέλες: role=tablist / tab / tabpanel με aria-selected,
 * πλήρως λειτουργικές με πληκτρολόγιο (Tab μεταξύ καρτελών, Enter/Space
 * ενεργοποίηση, βέλη για μετακίνηση επιλογής).
 */
export interface TabDef<T extends string> {
  id: T;
  label: string;
  icon?: ReactNode;
  content: ReactNode;
}

export function Tabs<T extends string>({
  tabs,
  active,
  onChange,
  className = "",
  label = "Καρτέλες περιεχομένου",
}: {
  tabs: TabDef<T>[];
  active: T;
  onChange: (id: T) => void;
  className?: string;
  label?: string;
}) {
  const baseId = useId();
  const activeIndex = Math.max(0, tabs.findIndex((tab) => tab.id === active));
  const activeTab = tabs[activeIndex];

  const move = (direction: 1 | -1) => {
    const next = (activeIndex + direction + tabs.length) % tabs.length;
    onChange(tabs[next].id);
  };

  return (
    <div className={className}>
      <div
        role="tablist"
        aria-label={label}
        className="flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-white p-1 shadow-card"
      >
        {tabs.map((tab) => {
          const selected = tab.id === active;
          return (
            <button
              key={tab.id}
              role="tab"
              id={`${baseId}-tab-${tab.id}`}
              aria-selected={selected}
              aria-controls={`${baseId}-panel-${tab.id}`}
              tabIndex={selected ? 0 : -1}
              type="button"
              onClick={() => onChange(tab.id)}
              onKeyDown={(event) => {
                if (event.key === "ArrowRight") {
                  event.preventDefault();
                  move(1);
                } else if (event.key === "ArrowLeft") {
                  event.preventDefault();
                  move(-1);
                }
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
                selected
                  ? "bg-nav-900 text-white shadow-sm"
                  : "text-ink-soft hover:bg-slate-100 hover:text-ink"
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          );
        })}
      </div>
      {activeTab && (
        <div
          role="tabpanel"
          id={`${baseId}-panel-${activeTab.id}`}
          aria-labelledby={`${baseId}-tab-${activeTab.id}`}
          tabIndex={0}
          className="mt-5 outline-none"
        >
          {activeTab.content}
        </div>
      )}
    </div>
  );
}