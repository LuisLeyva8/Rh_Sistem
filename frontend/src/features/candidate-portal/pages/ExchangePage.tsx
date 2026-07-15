import { useEffect, useState } from 'react';
import { Navigate, useParams } from 'react-router-dom';
import { exchangePortalToken } from '../../../api/endpoints/portal';
import { apiErrorMessage } from '../../../api/client';
import { savePortalSession } from '../../../api/portalClient';
import { Skeleton } from '../../../shared/components/Skeleton';
import { PortalLayout } from '../PortalLayout';

type State = { status: 'loading' } | { status: 'error'; message: string } | { status: 'done'; to: string };

/** Canjea el token de un solo uso del enlace por una sesión de portal de corta duración. */
export function ExchangePage() {
  const { token = '' } = useParams();
  const [state, setState] = useState<State>({ status: 'loading' });

  useEffect(() => {
    let cancelled = false;
    exchangePortalToken(token)
      .then((response) => {
        if (cancelled) return;
        savePortalSession(response.access_token, {
          purpose: response.purpose,
          candidateName: response.candidate_name,
          expiresAt: Date.now() + response.expires_in * 1000,
          themeStyle: response.theme_style,
          textSize: response.text_size,
          primaryColor: response.primary_color,
          secondaryColor: response.secondary_color,
          titleColor: response.title_color,
          subtitleColor: response.subtitle_color,
          buttonTextColor: response.button_text_color,
          inputTextColor: response.input_text_color,
        });
        setState({
          status: 'done',
          to: response.purpose === 'psychometric_test' ? '/portal/test' : '/portal/exam',
        });
      })
      .catch((error: unknown) => {
        if (!cancelled) setState({ status: 'error', message: apiErrorMessage(error, 'Enlace inválido o expirado') });
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  if (state.status === 'done') return <Navigate to={state.to} replace />;

  return (
    <PortalLayout>
      {state.status === 'loading' && (
        <div className="space-y-3">
          <Skeleton className="h-6 w-2/3" />
          <Skeleton className="h-40 w-full" />
        </div>
      )}
      {state.status === 'error' && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-5 text-center">
          <p className="text-sm font-medium text-red-800">No pudimos validar tu enlace</p>
          <p className="mt-1 text-sm text-red-600">{state.message}</p>
          <p className="mt-3 text-xs text-red-500">
            Solicita un nuevo enlace a la persona de Recursos Humanos que te contactó.
          </p>
        </div>
      )}
    </PortalLayout>
  );
}
