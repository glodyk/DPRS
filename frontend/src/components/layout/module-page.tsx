import { PageHeader } from "@/components/ui/page-header";
import { navItem, type ModuleId } from "@/config/navigation";

/** Standard page frame: header from the navigation config, then the module content. */
export function ModulePage({ id, actions, children }: { id: ModuleId; actions?: React.ReactNode; children: React.ReactNode }) {
  const item = navItem(id);
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={item.label} description={item.description} icon={item.icon} actions={actions} />
      {children}
    </div>
  );
}
