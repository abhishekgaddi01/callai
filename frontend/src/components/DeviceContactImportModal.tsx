"use client";

import React, { useState, useEffect } from "react";
import {
  X,
  Smartphone,
  Upload,
  CheckCircle2,
  AlertCircle,
  FileSpreadsheet,
  Users,
  CheckSquare,
  Square,
  ArrowRight
} from "lucide-react";
import { api } from "@/lib/api";

interface DeviceContactImportModalProps {
  isOpen: boolean;
  onClose: () => void;
  onImportComplete: (importedCount: number, skippedCount: number) => void;
}

interface ParsedContact {
  id: string;
  first_name: string;
  last_name: string;
  name: string;
  phone: string;
  email?: string;
  company?: string;
  selected: boolean;
  error?: string;
}

export default function DeviceContactImportModal({
  isOpen,
  onClose,
  onImportComplete,
}: DeviceContactImportModalProps) {
  const [isSupported, setIsSupported] = useState(false);
  const [selectedContacts, setSelectedContacts] = useState<ParsedContact[]>([]);
  const [isImporting, setIsImporting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error" | "info"; text: string } | null>(null);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const supported = "contacts" in navigator && "ContactsManager" in window;
      setIsSupported(supported);
    }
  }, []);

  if (!isOpen) return null;

  // Trigger Native Web Contact Picker API
  const handleSelectFromDevice = async () => {
    setStatusMessage(null);
    try {
      const props = ["name", "tel", "email"];
      const opts = { multiple: true };
      const contacts = await (navigator as any).contacts.select(props, opts);

      if (!contacts || contacts.length === 0) {
        setStatusMessage({ type: "info", text: "No contacts were selected from your device." });
        return;
      }

      const parsed: ParsedContact[] = contacts.map((c: any, index: number) => {
        const rawName = Array.isArray(c.name) ? c.name[0] : (c.name || "Contact");
        const nameParts = String(rawName).trim().split(" ");
        const fName = nameParts[0] || "Contact";
        const lName = nameParts.slice(1).join(" ") || "";
        const rawPhone = Array.isArray(c.tel) ? c.tel[0] : (c.tel || "");
        const rawEmail = Array.isArray(c.email) ? c.email[0] : (c.email || "");

        return {
          id: `device-${index}-${Date.now()}`,
          first_name: fName,
          last_name: lName,
          name: rawName,
          phone: rawPhone,
          email: rawEmail,
          selected: true,
        };
      });

      setSelectedContacts(parsed);
      setStatusMessage({
        type: "info",
        text: `Selected ${parsed.length} contact${parsed.length === 1 ? "" : "s"} from your device. Review and confirm import below.`
      });
    } catch (err: any) {
      if (err.name !== "AbortError") {
        setStatusMessage({
          type: "error",
          text: err.message || "Failed to access device contacts. Please ensure permission was granted."
        });
      }
    }
  };

  // CSV File Import Fallback (Supported on all Desktop & Mobile browsers)
  const handleCSVUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    setStatusMessage(null);
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (event) => {
      try {
        const text = event.target?.result as string;
        const lines = text.split(/\r?\n/).filter((line) => line.trim().length > 0);
        if (lines.length < 2) {
          setStatusMessage({ type: "error", text: "CSV file is empty or missing headers." });
          return;
        }

        const headers = lines[0].split(",").map((h) => h.trim().toLowerCase());
        const fNameIdx = headers.findIndex((h) => h.includes("first") || h === "fname");
        const lNameIdx = headers.findIndex((h) => h.includes("last") || h === "lname");
        const nameIdx = headers.findIndex((h) => h.includes("name") && !h.includes("first") && !h.includes("last"));
        const phoneIdx = headers.findIndex((h) => h.includes("phone") || h.includes("mobile") || h.includes("tel"));
        const emailIdx = headers.findIndex((h) => h.includes("email") || h.includes("mail"));
        const compIdx = headers.findIndex((h) => h.includes("company") || h.includes("org"));

        if (phoneIdx === -1) {
          setStatusMessage({ type: "error", text: "CSV must contain a 'Phone' or 'Mobile' column." });
          return;
        }

        const parsed: ParsedContact[] = [];
        for (let i = 1; i < lines.length; i++) {
          const cols = lines[i].split(",").map((c) => c.trim().replace(/^["']|["']$/g, ""));
          if (!cols[phoneIdx]) continue;

          let fName = fNameIdx !== -1 ? cols[fNameIdx] : "";
          let lName = lNameIdx !== -1 ? cols[lNameIdx] : "";
          let fullName = nameIdx !== -1 ? cols[nameIdx] : "";

          if (!fName && !lName && fullName) {
            const parts = fullName.split(" ");
            fName = parts[0] || "";
            lName = parts.slice(1).join(" ") || "";
          } else if (!fullName) {
            fullName = `${fName} ${lName}`.trim();
          }

          if (!fName && !fullName) {
            fName = `Contact ${i}`;
            fullName = fName;
          }

          parsed.push({
            id: `csv-${i}-${Date.now()}`,
            first_name: fName,
            last_name: lName,
            name: fullName,
            phone: cols[phoneIdx],
            email: emailIdx !== -1 ? cols[emailIdx] : undefined,
            company: compIdx !== -1 ? cols[compIdx] : undefined,
            selected: true,
          });
        }

        if (parsed.length === 0) {
          setStatusMessage({ type: "error", text: "No valid contacts found in the uploaded CSV." });
          return;
        }

        setSelectedContacts(parsed);
        setStatusMessage({
          type: "info",
          text: `Loaded ${parsed.length} contacts from CSV. Review and confirm import below.`
        });
      } catch (err: any) {
        setStatusMessage({ type: "error", text: "Failed to parse CSV file. Please check format." });
      }
    };
    reader.readAsText(file);
  };

  const toggleSelectAll = () => {
    const allSelected = selectedContacts.every((c) => c.selected);
    setSelectedContacts(selectedContacts.map((c) => ({ ...c, selected: !allSelected })));
  };

  const toggleContact = (id: string) => {
    setSelectedContacts(
      selectedContacts.map((c) => (c.id === id ? { ...c, selected: !c.selected } : c))
    );
  };

  const handleExecuteImport = async () => {
    const toImport = selectedContacts.filter((c) => c.selected);
    if (toImport.length === 0) {
      setStatusMessage({ type: "error", text: "Please select at least one contact to import." });
      return;
    }

    setIsImporting(true);
    setStatusMessage(null);

    const payload = toImport.map((c) => ({
      first_name: c.first_name,
      last_name: c.last_name,
      name: c.name || `${c.first_name} ${c.last_name}`.trim(),
      phone: c.phone,
      email: c.email || null,
      company: c.company || null,
      country: "India",
      country_calling_code: "+91",
      preferred_language: "en",
      private_contact: false,
    }));

    try {
      const res = await api.bulkImportContacts(payload);
      onImportComplete(res.imported_count, res.skipped_duplicates_count);
      onClose();
    } catch (err: any) {
      setStatusMessage({
        type: "error",
        text: err.message || "Failed to import contacts. Please verify phone number formats."
      });
    } finally {
      setIsImporting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-slate-900/60 backdrop-blur-xs animate-in fade-in duration-200">
      <div className="glass-card max-w-xl w-full max-h-[92vh] flex flex-col rounded-3xl border border-slate-200 dark:border-slate-800 shadow-glow relative overflow-hidden bg-white dark:bg-slate-900">
        {/* Header */}
        <div className="px-6 py-5 border-b border-slate-200/80 dark:border-slate-800/80 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-brand-50 dark:bg-brand-950/60 text-brand-600 dark:text-brand-400 flex items-center justify-center shadow-xs">
              <Smartphone className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white leading-tight">
                Import Contacts
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Import contacts from your mobile device or a CSV address book.
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-xl text-slate-400 hover:text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          {statusMessage && (
            <div
              className={`p-3.5 rounded-2xl border text-xs flex items-center gap-2.5 ${
                statusMessage.type === "error"
                  ? "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/50 dark:border-rose-900 dark:text-rose-300"
                  : statusMessage.type === "success"
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:border-emerald-900 dark:text-emerald-300"
                  : "bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/50 dark:border-blue-900 dark:text-blue-300"
              }`}
            >
              {statusMessage.type === "error" ? (
                <AlertCircle className="w-4 h-4 shrink-0" />
              ) : (
                <CheckCircle2 className="w-4 h-4 shrink-0" />
              )}
              <span>{statusMessage.text}</span>
            </div>
          )}

          {/* Action Trigger Buttons */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            {/* Device Contact Picker */}
            <div className="p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40 flex flex-col justify-between space-y-3">
              <div>
                <div className="flex items-center gap-2 text-brand-600 dark:text-brand-400">
                  <Smartphone className="w-4 h-4" />
                  <p className="text-xs font-bold text-slate-900 dark:text-white">Device Contact Picker</p>
                </div>
                <p className="text-[11px] text-slate-500 mt-1">
                  {isSupported
                    ? "Select individual contacts from your phone's address book."
                    : "Supported on Chrome Android and modern mobile browsers."}
                </p>
              </div>

              {isSupported ? (
                <button
                  type="button"
                  onClick={handleSelectFromDevice}
                  className="w-full py-2 px-3 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow transition-all flex items-center justify-center gap-1.5"
                >
                  <Smartphone className="w-3.5 h-3.5" />
                  <span>Choose Contacts</span>
                </button>
              ) : (
                <div className="text-[10px] text-amber-700 dark:text-amber-400 font-semibold bg-amber-50 dark:bg-amber-950/50 px-2.5 py-1.5 rounded-lg border border-amber-200 dark:border-amber-900">
                  Web Contact Picker is inactive in desktop browser mode. Use CSV upload below.
                </div>
              )}
            </div>

            {/* CSV File Upload */}
            <div className="p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40 flex flex-col justify-between space-y-3">
              <div>
                <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400">
                  <FileSpreadsheet className="w-4 h-4" />
                  <p className="text-xs font-bold text-slate-900 dark:text-white">CSV File Import</p>
                </div>
                <p className="text-[11px] text-slate-500 mt-1">
                  Upload a standard spreadsheet with Name, Phone, and Email headers.
                </p>
              </div>

              <label className="w-full py-2 px-3 rounded-xl text-xs font-bold text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700 cursor-pointer text-center flex items-center justify-center gap-1.5 shadow-xs transition-all">
                <Upload className="w-3.5 h-3.5 text-brand-500" />
                <span>Upload CSV File</span>
                <input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={handleCSVUpload}
                  className="hidden"
                />
              </label>
            </div>
          </div>

          {/* Selected Contacts Preview */}
          {selectedContacts.length > 0 && (
            <div className="mt-4 space-y-3">
              <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={toggleSelectAll}
                    className="text-xs font-bold text-brand-600 hover:text-brand-700 flex items-center gap-1"
                  >
                    {selectedContacts.every((c) => c.selected) ? (
                      <CheckSquare className="w-4 h-4" />
                    ) : (
                      <Square className="w-4 h-4" />
                    )}
                    <span>
                      {selectedContacts.filter((c) => c.selected).length} of {selectedContacts.length} Selected
                    </span>
                  </button>
                </div>
                <span className="text-[11px] text-slate-400">
                  Duplicates in your account will be skipped automatically
                </span>
              </div>

              <div className="max-h-60 overflow-y-auto space-y-2 pr-1">
                {selectedContacts.map((contact) => (
                  <div
                    key={contact.id}
                    onClick={() => toggleContact(contact.id)}
                    className={`p-3 rounded-xl border flex items-center justify-between gap-3 cursor-pointer transition-all ${
                      contact.selected
                        ? "bg-brand-50/50 dark:bg-brand-950/40 border-brand-300 dark:border-brand-800"
                        : "bg-white dark:bg-slate-800/40 border-slate-200 dark:border-slate-800 opacity-60"
                    }`}
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="text-brand-600">
                        {contact.selected ? (
                          <CheckSquare className="w-4 h-4" />
                        ) : (
                          <Square className="w-4 h-4 text-slate-400" />
                        )}
                      </div>
                      <div className="min-w-0">
                        <p className="text-xs font-bold text-slate-900 dark:text-white truncate">
                          {contact.first_name} {contact.last_name}
                        </p>
                        <p className="text-[11px] font-mono text-slate-500">
                          {contact.phone}
                        </p>
                      </div>
                    </div>

                    {contact.email && (
                      <span className="text-[10px] text-slate-400 truncate hidden sm:inline">
                        {contact.email}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-slate-200/80 dark:border-slate-800/80 bg-slate-50/60 dark:bg-slate-900/60 flex items-center justify-end gap-3 shrink-0">
          <button
            type="button"
            onClick={onClose}
            disabled={isImporting}
            className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-600 dark:text-slate-400 hover:bg-slate-200/60 dark:hover:bg-slate-800 transition-colors"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleExecuteImport}
            disabled={isImporting || selectedContacts.filter((c) => c.selected).length === 0}
            className="px-5 py-2.5 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow disabled:opacity-50 transition-all flex items-center gap-2"
          >
            {isImporting ? (
              <>
                <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                <span>Importing...</span>
              </>
            ) : (
              <span>Import Selected ({selectedContacts.filter((c) => c.selected).length})</span>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}

