-- PavimentAI - migração v14: a gestão pode editar a descrição da ocorrência
-- Pode rodar mais de uma vez sem estragar nada.
BEGIN;

GRANT UPDATE (descricao) ON public.ocorrencias TO pavimentai_app;

COMMIT;