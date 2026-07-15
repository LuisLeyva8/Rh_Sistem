import { Download, Trash2, Upload } from 'lucide-react';
import { useRef, useState, type ChangeEvent } from 'react';
import { apiErrorMessage } from '../../../../api/client';
import type { CandidateRead, DocumentType } from '../../../../api/types';
import { Button } from '../../../../shared/components/Button';
import { SelectField } from '../../../../shared/components/FormField';
import { Skeleton } from '../../../../shared/components/Skeleton';
import { useToast } from '../../../../shared/components/Toast';
import { formatDateTime } from '../../../../shared/utils/labels';
import {
  getDocumentDownloadUrl,
  useCandidateDocuments,
  useDeleteDocument,
  useUploadCandidateDocument,
} from '../../hooks/useCandidateDocuments';
import { DOCUMENT_TYPE_LABELS, toOptions } from '../../types';

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function DocumentsTab({ candidate }: { candidate: CandidateRead }) {
  const { data: documents, isLoading } = useCandidateDocuments(candidate.id);
  const upload = useUploadCandidateDocument(candidate.id);
  const remove = useDeleteDocument(candidate.id);
  const { toast } = useToast();
  const [docType, setDocType] = useState<DocumentType>('cv');
  const fileInputRef = useRef<HTMLInputElement>(null);

  const onFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    upload.mutate(
      { file, docType },
      {
        onSuccess: () => toast('success', 'Documento subido'),
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo subir el documento')),
      },
    );
    event.target.value = '';
  };

  const download = async (documentId: string, fileName: string) => {
    try {
      const url = await getDocumentDownloadUrl(documentId);
      const link = document.createElement('a');
      link.href = url;
      link.download = fileName;
      link.rel = 'noopener noreferrer';
      link.click();
    } catch (error) {
      toast('error', apiErrorMessage(error, 'No se pudo obtener el enlace de descarga'));
    }
  };

  return (
    <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
      <h3 className="mb-3 text-sm font-semibold text-slate-700">Documentos</h3>

      <div className="mb-4 flex flex-wrap items-end gap-2">
        <SelectField
          label="Tipo de documento"
          options={toOptions(DOCUMENT_TYPE_LABELS)}
          value={docType}
          onChange={(event) => setDocType(event.target.value as DocumentType)}
        />
        <input ref={fileInputRef} type="file" className="hidden" onChange={onFileChange} />
        <Button
          variant="secondary"
          loading={upload.isPending}
          onClick={() => fileInputRef.current?.click()}
        >
          <Upload className="h-4 w-4" aria-hidden />
          Subir documento
        </Button>
      </div>

      {isLoading && <Skeleton className="h-16 w-full" />}
      {documents && documents.length === 0 && <p className="text-sm text-slate-500">Sin documentos aún.</p>}
      {documents && documents.length > 0 && (
        <ul className="space-y-2">
          {documents.map((doc) => (
            <li
              key={doc.id}
              className="flex items-center justify-between rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] p-3 text-sm"
            >
              <div>
                <p className="font-medium text-slate-800">{doc.file_name}</p>
                <p className="text-xs text-slate-500">
                  {DOCUMENT_TYPE_LABELS[doc.doc_type]} · {formatSize(doc.size_bytes)} · {formatDateTime(doc.created_at)}
                </p>
              </div>
              <div className="flex items-center gap-1">
                <Button size="sm" variant="ghost" onClick={() => void download(doc.id, doc.file_name)}>
                  <Download className="h-4 w-4" aria-hidden />
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  loading={remove.isPending}
                  onClick={() =>
                    remove.mutate(doc.id, {
                      onSuccess: () => toast('success', 'Documento eliminado'),
                      onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo eliminar')),
                    })
                  }
                >
                  <Trash2 className="h-4 w-4 text-red-500" aria-hidden />
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
