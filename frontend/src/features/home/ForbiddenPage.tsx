import { Link } from 'react-router-dom';

export function ForbiddenPage() {
  return (
    <main className="min-h-screen bg-slate-100 flex items-center justify-center p-4">
      <div className="text-center">
        <h1 className="text-4xl font-bold text-slate-800 mb-2">403</h1>
        <p className="text-slate-600 mb-4">No tienes permisos para acceder a esta sección.</p>
        <Link to="/" className="text-indigo-600 hover:underline">
          Volver al inicio
        </Link>
      </div>
    </main>
  );
}
