import type { Metadata } from "next";

import { navItem, type ModuleId } from "@/config/navigation";

export function moduleMetadata(id: ModuleId): Metadata {
  const item = navItem(id);
  return { title: item.label, description: item.description };
}
