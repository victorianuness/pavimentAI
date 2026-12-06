-- =====================================================================
-- PavimentAI - migração v13: avisos de mudança de status para o cidadão
-- Quando o gestor resolve, descarta, marca como duplicada ou reabre uma ocorrência,
-- a API guarda um aviso para quem a registrou. O cidadão lê e marca como lido.
-- Pode rodar mais de uma vez sem estragar nada.
-- =====================================================================
BEGIN;

CREATE TABLE IF NOT EXISTS public.notificacoes (
    id_notificacao  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_usuario      bigint      NOT NULL REFERENCES public.usuarios (id_usuario) ON DELETE CASCADE,
    id_ocorrencia   bigint      NOT NULL REFERENCES public.ocorrencias (id_ocorrencia) ON DELETE CASCADE,
    status_anterior varchar(15) NOT NULL
                    CHECK (status_anterior IN ('aberta', 'resolvida', 'descartada', 'duplicada')),
    status_novo     varchar(15) NOT NULL
                    CHECK (status_novo IN ('aberta', 'resolvida', 'descartada', 'duplicada')),
    mensagem        text        NOT NULL,
    lida_em         timestamptz,            -- vazio = ainda não lida
    criado_em       timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_notificacoes_usuario
    ON public.notificacoes (id_usuario, criado_em DESC);
CREATE INDEX IF NOT EXISTS ix_notificacoes_nao_lidas
    ON public.notificacoes (id_usuario) WHERE lida_em IS NULL;

-- Menor privilégio: a API lê, cria e só atualiza o "lida_em". Nunca apaga.
REVOKE ALL ON public.notificacoes FROM PUBLIC;
GRANT SELECT, INSERT ON public.notificacoes TO pavimentai_app;
GRANT UPDATE (lida_em) ON public.notificacoes TO pavimentai_app;

GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO pavimentai_app;

COMMIT;

-- Conferência: deve voltar 1 linha com "true"
SELECT to_regclass('public.notificacoes') IS NOT NULL AS tabela_notificacoes;