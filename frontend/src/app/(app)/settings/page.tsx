import { ModulePage } from "@/components/layout/module-page";
import { Section } from "@/components/ui/section";
import { SettingsTabs } from "@/features/settings/settings-tabs";
import { moduleMetadata } from "@/lib/page-metadata";

export const metadata = moduleMetadata("settings");

export default function SettingsPage() {
  return (
    <ModulePage id="settings">
      <Section title="Konfigurasi" description="Nilai berasal dari GET /api/v1/health dan GET /api/v1/system/info.">
        <SettingsTabs />
      </Section>
    </ModulePage>
  );
}
