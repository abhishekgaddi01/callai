"use client";

import React from "react";
import ContactFormModal, { ContactFormData } from "./ContactFormModal";

interface QuickAddContactModalProps {
  isOpen: boolean;
  onClose: () => void;
  onContactAdded: () => void;
  initialData?: ContactFormData | null;
}

export default function QuickAddContactModal({
  isOpen,
  onClose,
  onContactAdded,
  initialData,
}: QuickAddContactModalProps) {
  return (
    <ContactFormModal
      isOpen={isOpen}
      onClose={onClose}
      onSaveSuccess={() => {
        onContactAdded();
      }}
      initialData={initialData}
    />
  );
}
