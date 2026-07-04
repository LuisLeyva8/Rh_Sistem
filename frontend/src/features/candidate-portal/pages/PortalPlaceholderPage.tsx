import { PortalLayout } from '../PortalLayout';

export function PortalExpiredPage() {
  return (
    <PortalLayout>
      <div className="rounded-lg border border-amber-200 bg-amber-50 p-6 text-center">
        <h1 className="text-lg font-semibold text-amber-800">Tu sesión expiró</h1>
        <p className="mt-2 text-sm text-amber-700">
          Solicita un nuevo enlace a la persona de Recursos Humanos que te contactó.
        </p>
      </div>
    </PortalLayout>
  );
}
