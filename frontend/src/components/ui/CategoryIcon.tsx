import {
  Building2,
  Coffee,
  FolderOpen,
  GraduationCap,
  HeartHandshake,
  Landmark,
  Leaf,
  Sparkles,
  Sprout,
  Trees,
  Users,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

const ICON_MAP: Record<string, LucideIcon> = {
  "building-2": Building2,
  landmark: Landmark,
  "heart-handshake": HeartHandshake,
  "graduation-cap": GraduationCap,
  leaf: Leaf,
  sprout: Sprout,
  users: Users,
  coffee: Coffee,
  sparkles: Sparkles,
  trees: Trees,
};

export function getCategoryIcon(iconName: string | null | undefined): LucideIcon {
  if (!iconName) return FolderOpen;
  return ICON_MAP[iconName] ?? FolderOpen;
}
