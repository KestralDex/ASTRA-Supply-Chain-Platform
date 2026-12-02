import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Decision Center | ASTRA Supply Chain OS",
  description:
    "Review evidence-backed recovery recommendations, stage human approvals, and track decision audit history.",
};

export default function DecisionCenterLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
