ALTER TABLE public.ocorrencia_midias DROP CONSTRAINT IF EXISTS ocorrencia_midias_finalidade_check;
ALTER TABLE public.ocorrencia_midias ADD CONSTRAINT ocorrencia_midias_finalidade_check
    CHECK (finalidade IN ('evidencia', 'revisao', 'depois'));