import { Plus, Trash2 } from 'lucide-react';
import { useState } from 'react';
import type {
  CandidateState,
  ConditionField,
  ConditionLeaf,
  MessageChannel,
  RuleCreate,
  RuleRead,
} from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../shared/components/FormField';
import { CANDIDATE_STATE_LABELS } from '../../../shared/utils/labels';
import { maxLengthError } from '../../../shared/utils/validation';
import { MESSAGE_CHANNEL_LABELS, toOptions as toCandidateOptions } from '../../candidates/types';
import {
  ACTION_TYPE_LABELS,
  CONDITION_FIELD_LABELS,
  CONDITION_OP_LABELS,
  NUMERIC_FIELDS,
  isSimpleCondition,
  toLeaves,
  toOptions,
  type ActionType,
} from '../types';

const MAX_NAME = 200;
const MAX_DESCRIPTION = 2000;
const MAX_TEMPLATE_CODE = 100;

interface LeafRow {
  field: ConditionField;
  op: ConditionLeaf['op'];
  value: string;
}

function leafToRow(leaf: ConditionLeaf): LeafRow {
  const raw = leaf.value;
  const value = Array.isArray(raw) ? raw.join(', ') : raw == null ? '' : String(raw);
  return { field: leaf.field, op: leaf.op, value };
}

function rowToLeaf(row: LeafRow): ConditionLeaf {
  const numeric = NUMERIC_FIELDS.includes(row.field);
  let value: unknown;
  if (row.op === 'in' || row.op === 'not_in') {
    const items = row.value.split(',').map((item) => item.trim()).filter(Boolean);
    value = numeric ? items.map(Number) : items;
  } else {
    value = numeric ? Number(row.value) : row.value;
  }
  return { field: row.field, op: row.op, value };
}

interface ActionState {
  type: ActionType;
  toState: CandidateState | '';
  channel: MessageChannel;
  templateCode: string;
}

function actionFromRule(action: Record<string, unknown> | undefined): ActionState {
  const type = (action?.type as ActionType) ?? 'transition_state';
  return {
    type,
    toState: (action?.to_state as CandidateState) ?? '',
    channel: (action?.channel as MessageChannel) ?? 'email',
    templateCode: (action?.template_code as string) ?? '',
  };
}

interface RuleFormProps {
  rule?: RuleRead;
  onSubmit: (payload: RuleCreate) => void;
  submitting: boolean;
  onCancel: () => void;
}

export function RuleForm({ rule, onSubmit, submitting, onCancel }: RuleFormProps) {
  const [name, setName] = useState(rule?.name ?? '');
  const [description, setDescription] = useState(rule?.description ?? '');
  const [eventType] = useState<'state_changed'>('state_changed');
  const complexCondition = rule ? !isSimpleCondition(rule.condition) : false;
  const [leaves, setLeaves] = useState<LeafRow[]>(
    rule && !complexCondition ? toLeaves(rule.condition).map(leafToRow) : [{ field: 'state', op: 'eq', value: '' }],
  );
  const [action, setAction] = useState<ActionState>(actionFromRule(rule?.action));

  const setLeaf = (index: number, patch: Partial<LeafRow>) =>
    setLeaves((current) => current.map((row, i) => (i === index ? { ...row, ...patch } : row)));

  const canSubmit =
    name.trim() &&
    name.length <= MAX_NAME &&
    description.length <= MAX_DESCRIPTION &&
    leaves.every((row) => row.value.trim()) &&
    (action.type !== 'transition_state' || action.toState) &&
    (action.type !== 'send_message' ||
      (action.templateCode.trim() && action.templateCode.length <= MAX_TEMPLATE_CODE));

  const submit = () => {
    const condition =
      leaves.length === 1 ? rowToLeaf(leaves[0]!) : { all: leaves.map(rowToLeaf) };
    const actionPayload: RuleCreate['action'] =
      action.type === 'transition_state'
        ? { type: 'transition_state', to_state: action.toState as CandidateState }
        : action.type === 'advance_workflow'
          ? { type: 'advance_workflow' }
          : action.type === 'analyze_cv'
            ? { type: 'analyze_cv' }
            : { type: 'send_message', channel: action.channel, template_code: action.templateCode.trim() };

    onSubmit({
      name: name.trim(),
      description: description.trim() || null,
      event_type: eventType,
      condition,
      action: actionPayload,
      is_active: rule?.is_active ?? true,
    });
  };

  return (
    <div className="space-y-5 rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-6">
      <TextField
        label="Nombre"
        required
        maxLength={MAX_NAME}
        value={name}
        error={maxLengthError(name, MAX_NAME, 'Nombre')}
        onChange={(event) => setName(event.target.value)}
      />
      <TextAreaField
        label="Descripción"
        rows={2}
        maxLength={MAX_DESCRIPTION}
        value={description}
        error={maxLengthError(description, MAX_DESCRIPTION, 'Descripción')}
        onChange={(event) => setDescription(event.target.value)}
      />

      {complexCondition && (
        <p className="rounded-md bg-amber-50 p-3 text-sm text-amber-700">
          Esta regla tiene una condición compuesta (con `any` o grupos anidados) que este constructor no puede editar
          visualmente. Guardar sobrescribirá la condición con las filas de abajo.
        </p>
      )}

      <div className="space-y-2 border-t border-slate-100 pt-4">
        <p className="text-sm font-semibold text-slate-700">
          Cuando el candidato cambie de estado, si se cumple (todas las condiciones):
        </p>
        {leaves.map((row, index) => {
          const numeric = NUMERIC_FIELDS.includes(row.field);
          const isListOp = row.op === 'in' || row.op === 'not_in';
          return (
            <div key={index} className="flex flex-wrap items-end gap-2">
              <SelectField
                label="Campo"
                options={toOptions(CONDITION_FIELD_LABELS)}
                value={row.field}
                onChange={(event) => setLeaf(index, { field: event.target.value as ConditionField })}
              />
              <SelectField
                label="Operador"
                options={toOptions(CONDITION_OP_LABELS)}
                value={row.op}
                onChange={(event) => setLeaf(index, { op: event.target.value as ConditionLeaf['op'] })}
              />
              {row.field === 'state' && row.op !== 'in' && row.op !== 'not_in' ? (
                <SelectField
                  label="Valor"
                  placeholder="Selecciona…"
                  options={toCandidateOptions(CANDIDATE_STATE_LABELS)}
                  value={row.value}
                  onChange={(event) => setLeaf(index, { value: event.target.value })}
                />
              ) : (
                <TextField
                  label="Valor"
                  type={numeric && !isListOp ? 'number' : 'text'}
                  step={numeric && !isListOp ? 'any' : undefined}
                  inputMode={numeric ? 'decimal' : 'text'}
                  placeholder={isListOp ? 'valor1, valor2…' : ''}
                  value={row.value}
                  onChange={(event) => setLeaf(index, { value: event.target.value })}
                />
              )}
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={leaves.length <= 1}
                onClick={() => setLeaves((current) => current.filter((_, i) => i !== index))}
              >
                <Trash2 className="h-4 w-4 text-red-500" aria-hidden />
              </Button>
            </div>
          );
        })}
        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={() => setLeaves((current) => [...current, { field: 'state', op: 'eq', value: '' }])}
        >
          <Plus className="h-4 w-4" aria-hidden />
          Agregar condición
        </Button>
      </div>

      <div className="space-y-3 border-t border-slate-100 pt-4">
        <p className="text-sm font-semibold text-slate-700">Entonces:</p>
        <SelectField
          label="Acción"
          options={toOptions(ACTION_TYPE_LABELS)}
          value={action.type}
          onChange={(event) => setAction((current) => ({ ...current, type: event.target.value as ActionType }))}
        />
        {action.type === 'transition_state' && (
          <SelectField
            label="Nuevo estado"
            required
            placeholder="Selecciona…"
            options={toCandidateOptions(CANDIDATE_STATE_LABELS)}
            value={action.toState}
            onChange={(event) => setAction((current) => ({ ...current, toState: event.target.value as CandidateState }))}
          />
        )}
        {action.type === 'send_message' && (
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField
              label="Canal"
              options={toCandidateOptions(MESSAGE_CHANNEL_LABELS)}
              value={action.channel}
              onChange={(event) => setAction((current) => ({ ...current, channel: event.target.value as MessageChannel }))}
            />
            <TextField
              label="Código de plantilla"
              required
              maxLength={MAX_TEMPLATE_CODE}
              value={action.templateCode}
              error={maxLengthError(action.templateCode, MAX_TEMPLATE_CODE, 'Código')}
              onChange={(event) => setAction((current) => ({ ...current, templateCode: event.target.value }))}
            />
          </div>
        )}
      </div>

      <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
        <Button type="button" variant="secondary" onClick={onCancel}>
          Cancelar
        </Button>
        <Button type="button" disabled={!canSubmit} loading={submitting} onClick={submit}>
          {rule ? 'Guardar cambios' : 'Crear regla'}
        </Button>
      </div>
    </div>
  );
}
