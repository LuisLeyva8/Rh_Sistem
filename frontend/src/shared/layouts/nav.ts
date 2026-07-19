import {
  Building2,
  CalendarClock,
  ClipboardCheck,
  ClipboardList,
  CreditCard,
  FileSearch,
  Globe,
  LayoutDashboard,
  Library,
  MessagesSquare,
  Palette,
  ScrollText,
  Settings2,
  Sparkles,
  UserRound,
  Users,
  Workflow,
  type LucideIcon,
} from 'lucide-react';
import type { AppRole } from '../../auth/roles';

export interface NavItem {
  label: string;
  path: string;
  icon: LucideIcon;
  /** Roles que ven el ítem en el sidebar. */
  roles: AppRole[];
}

/**
 * Fuente única de la navegación. El sidebar filtra por rol;
 * los guards de ruta viven en cada `routes.tsx` de feature.
 */
export const NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard', path: '/dashboard', icon: LayoutDashboard, roles: ['tenant_admin', 'rh'] },
  { label: 'Empresas', path: '/admin/tenants', icon: Building2, roles: ['super_admin'] },
  { label: 'Planes', path: '/admin/plans', icon: CreditCard, roles: ['super_admin'] },
  { label: 'Biblioteca Global', path: '/admin/psychometrics', icon: Library, roles: ['super_admin'] },
  { label: 'Uso de IA', path: '/admin/ai-usage', icon: Sparkles, roles: ['super_admin'] },
  { label: 'Usuarios', path: '/users', icon: Users, roles: ['tenant_admin'] },
  { label: 'Vacantes', path: '/vacancies', icon: ClipboardList, roles: ['tenant_admin', 'rh'] },
  { label: 'Candidatos', path: '/candidates', icon: UserRound, roles: ['tenant_admin', 'rh'] },
  { label: 'Revisión manual', path: '/exam-review', icon: ClipboardCheck, roles: ['tenant_admin', 'rh'] },
  { label: 'Workflows', path: '/workflows', icon: Workflow, roles: ['tenant_admin'] },
  { label: 'Biblioteca Psicométrica', path: '/psychometrics', icon: Library, roles: ['tenant_admin'] },
  { label: 'Mis Entrevistas', path: '/my-interviews', icon: CalendarClock, roles: ['interviewer', 'rh'] },
  { label: 'Mensajería', path: '/messaging', icon: MessagesSquare, roles: ['tenant_admin'] },
  { label: 'Reglas', path: '/rules', icon: Settings2, roles: ['tenant_admin'] },
  { label: 'Reportes', path: '/reports', icon: FileSearch, roles: ['tenant_admin', 'rh'] },
  { label: 'Auditoría', path: '/audit', icon: ScrollText, roles: ['tenant_admin'] },
  { label: 'Apariencia', path: '/settings/appearance', icon: Palette, roles: ['tenant_admin'] },
  { label: 'Perfil público', path: '/settings/public-profile', icon: Globe, roles: ['tenant_admin'] },
];
