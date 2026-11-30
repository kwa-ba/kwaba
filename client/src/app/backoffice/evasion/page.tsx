"use client";

import { Suspense } from "react";
import EvasionAdmin from "@/features/evasion/admin/EvasionAdmin";

export default function EvasionPage() {
  return <Suspense><EvasionAdmin /></Suspense>;
}
