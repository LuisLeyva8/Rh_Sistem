import { ArrowLeft } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import { Badge } from '../../../shared/components/Badge';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { formatDateTime } from '../../../shared/utils/labels';
import { RuleForm } from '../components/RuleForm';
import { useCreateRule, useRule, useRuleExecutions, useUpdateRule } from '../hooks/useRules';

export function RuleEditorPage() {
  const { ruleId } = useParams();
  const isNew = !ruleId || ruleId === 'new';
  const navigate = useNavigate();
  const { toast } = useToast();

  const { data: rule, isLoading } = useRule(isNew ? '' : ruleId!);
  const { data: executions } = useRuleExecutions(isNew ? '' : ruleId!);
  const createRule = useCreateRule();
  const updateRule = useUpdateRule(ruleId ?? '');

  if (!isNew && isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  if (!isNew && !rule) {
    return (
      <EmptyState
        title="Regla no encontrada"
        description="Puede que haya sido eliminada."
        action={
          <Link to="/rules">
            <span className="text-sm text-indigo-600 hover:underline">Volver al listado</span>
          </Link>
        }
      />
    );
  }

  return (
    <div>
      <Link to="/rules" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Reglas
      </Link>
      <PageHeader title={isNew ? 'Nueva regla' : rule!.name} />

      <RuleForm
        rule={rule}
        submitting={createRule.isPending || updateRule.isPending}
        onCancel={() => navigate('/rules')}
        onSubmit={(payload) => {
          if (isNew) {
            createRule.mutate(payload, {
              onSuccess: (created) => {
                toast('success', 'Regla creada');
                navigate(`/rules/${created.id}`);
              },
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear la regla')),
            });
          } else {
            updateRule.mutate(payload, {
              onSuccess: () => toast('success', 'Regla actualizada'),
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo actualizar la regla')),
            });
          }
        }}
      />

      {!isNew && (
        <section className="mt-6 rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
          <h3 className="mb-3 text-sm font-semibold text-slate-700">Historial de ejecuciones</h3>
          {executions && executions.length === 0 && <p className="text-sm text-slate-500">Sin ejecuciones aún.</p>}
          {executions && executions.length > 0 && (
            <ul className="space-y-2">
              {executions.map((log) => (
                <li key={log.id} className="flex items-center justify-between border-b border-slate-100 pb-2 text-sm">
                  <span>{log.detail ?? '—'}</span>
                  <div className="flex items-center gap-2">
                    <Badge tone={log.outcome === 'success' ? 'green' : log.outcome === 'error' ? 'red' : 'slate'}>
                      {log.outcome}
                    </Badge>
                    <span className="text-xs text-slate-400">{formatDateTime(log.created_at)}</span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
