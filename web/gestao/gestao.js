const $ = (id) => document.getElementById(id);
const POR_PAGINA = 20;
const estado = { pagina: 0, total: 0, itens: [], selecionada: null, tipos: [] };

const rotulosStatus = {
  aberta: 'Aberta',
  resolvida: 'Resolvida',
  descartada: 'Cancelada',
  duplicada: 'Duplicada',
};

function dataLocal(valor) {
  if (!valor) return 'Data indisponível';
  return new Date(valor).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
}

function coordenadas(lat, lon) {
  return `${Number(lat).toFixed(5)}, ${Number(lon).toFixed(5)}`;
}

function renderResumo(dados) {
  const status = dados.por_status || {};
  const cartoes = [
    ['Abertas', status.aberta || 0, 'badge-azul'],
    ['Resolvidas', status.resolvida || 0, 'badge-verde'],
    ['Canceladas', status.descartada || 0, 'badge-cinza'],
    ['Sinalizações pendentes', dados.sinalizacoes_pendentes || 0, 'badge-ambar'],
  ];
  $('resumo').innerHTML = cartoes.map(([titulo, total, badge]) => `
    <article class="card p-4">
      <p class="text-xs font-semibold text-ink-soft">${titulo}</p>
      <p class="text-3xl font-extrabold mt-1">${Number(total)}</p>
      <span class="badge ${badge} mt-2">${titulo}</span>
    </article>`).join('');
}

function renderLista() {
  $('total-ocorrencias').textContent = `${estado.total} ocorrência(s)`;
  const fim = Math.min(estado.pagina + POR_PAGINA, estado.total);
  $('paginacao-info').textContent = estado.total
    ? `${estado.pagina + 1}–${fim} de ${estado.total}`
    : 'Nenhuma ocorrência nesta página';
  $('pagina-anterior').disabled = estado.pagina === 0;
  $('pagina-proxima').disabled = fim >= estado.total;

  $('lista-ocorrencias').innerHTML = estado.itens.length ? estado.itens.map((o) => `
    <button type="button" class="w-full text-left p-4 hover:bg-brand-50 transition ${estado.selecionada === o.id_ocorrencia ? 'bg-brand-50' : 'bg-white'}"
      data-abrir="${Number(o.id_ocorrencia)}" aria-current="${estado.selecionada === o.id_ocorrencia ? 'true' : 'false'}">
      <span class="flex items-start justify-between gap-3">
        <span class="min-w-0">
          <span class="block font-bold truncate">#${Number(o.id_ocorrencia)} · ${escaparHTML(o.tipo)}${o.categoria ? ` · ${escaparHTML(o.categoria)}` : ''}</span>
          <span class="block text-xs text-ink-soft mt-1">Reportado por ${escaparHTML(o.criador_nome || 'Cidadão não identificado')}</span>
        </span>
        <span class="badge ${o.status === 'aberta' ? 'badge-ambar' : 'badge-cinza'}">${escaparHTML(rotulosStatus[o.status] || o.status)}</span>
      </span>
      <span class="block text-sm text-ink mt-3 line-clamp-2">${escaparHTML(o.descricao || 'Sem descrição informada.')}</span>
      <span class="block text-xs text-ink-soft mt-2">${coordenadas(o.latitude, o.longitude)} · ${dataLocal(o.criado_em)}</span>
    </button>`).join('') : `
      <p class="p-6 text-sm text-ink-soft">Nenhuma ocorrência encontrada com esse filtro.</p>`;
}

function renderDetalhe(occ) {
  estado.selecionada = occ.id_ocorrencia;
  const linkMapa = `https://www.openstreetmap.org/?mlat=${encodeURIComponent(occ.latitude)}&mlon=${encodeURIComponent(occ.longitude)}#map=17/${encodeURIComponent(occ.latitude)}/${encodeURIComponent(occ.longitude)}`;
  const cancelamento = occ.status === 'aberta' ? `
    <section class="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4" id="confirmacao-cancelamento">
      <h3 class="font-bold text-sm">Deseja cancelar esta ocorrência?</h3>
      <p class="text-xs text-ink-soft mt-1">Ela será marcada como cancelada, sem apagar o relato ou o histórico.</p>
      <div class="flex flex-wrap gap-2 mt-3">
        <button type="button" class="btn btn-danger btn-sm" data-cancelar="${Number(occ.id_ocorrencia)}">Sim, cancelar ocorrência</button>
        <button type="button" class="btn btn-ghost btn-sm" data-manter>Manter ocorrência</button>
      </div>
    </section>` : `
    <p class="mt-5 rounded-xl bg-surface p-4 text-xs text-ink-soft">Esta ocorrência está ${escaparHTML(rotulosStatus[occ.status] || occ.status)}; não pode ser cancelada novamente.</p>`;

  $('painel-detalhe').innerHTML = `
    <div class="flex items-start justify-between gap-3">
      <div>
        <p class="text-xs font-semibold text-brand-700 uppercase tracking-wider">Detalhes da ocorrência</p>
        <h2 class="text-xl font-extrabold mt-1">#${Number(occ.id_ocorrencia)} · ${escaparHTML(occ.tipo)}</h2>
      </div>
      <span class="badge ${occ.status === 'aberta' ? 'badge-ambar' : 'badge-cinza'}">${escaparHTML(rotulosStatus[occ.status] || occ.status)}</span>
    </div>
    <dl class="mt-4 space-y-3 text-sm">
      <div><dt class="text-xs font-semibold text-ink-soft">Cidadão que fez a reportagem</dt><dd class="font-semibold mt-0.5">${escaparHTML(occ.criador_nome || 'Cidadão não identificado')}</dd></div>
      <div><dt class="text-xs font-semibold text-ink-soft">Local da reportagem</dt>
        <dd class="mt-0.5"><a class="text-brand-700 underline" href="${linkMapa}" target="_blank" rel="noopener noreferrer">${coordenadas(occ.latitude, occ.longitude)} · abrir no mapa</a></dd></div>
      <div><dt class="text-xs font-semibold text-ink-soft">Registrada em</dt><dd class="mt-0.5">${dataLocal(occ.criado_em)}</dd></div>
    </dl>
    <form id="form-editar" class="mt-5 border-t border-line pt-4">
      <label class="label" for="editar-descricao">Descrição da reportagem</label>
      <textarea id="editar-descricao" class="textarea" rows="4" maxlength="1000">${escaparHTML(occ.descricao || '')}</textarea>
      <p class="text-[11px] text-ink-soft mt-1">A descrição original pode ser corrigida pela gestão; o local do relato permanece preservado.</p>
      <button class="btn btn-primary btn-sm mt-3" type="submit">Salvar descrição</button>
    </form>
    ${cancelamento}`;

  $('form-editar').addEventListener('submit', salvarDescricao);
  $('painel-detalhe').querySelector('[data-cancelar]')?.addEventListener('click', cancelarOcorrencia);
  $('painel-detalhe').querySelector('[data-manter]')?.addEventListener('click', () => {
    $('confirmacao-cancelamento')?.remove();
  });
  renderLista();
}

async function carregarOcorrencias() {
  $('lista-ocorrencias').innerHTML = '<p class="p-6 text-sm text-ink-soft">Carregando ocorrências…</p>';
  const params = new URLSearchParams({
    status: $('filtro-status').value,
    ordenar: $('filtro-ordem').value,
    limite: String(POR_PAGINA),
    deslocamento: String(estado.pagina),
  });
  try {
    const pagina = await api(`/gestao/ocorrencias?${params}`);
    estado.itens = pagina.itens;
    estado.total = pagina.total;
    if (estado.selecionada && !estado.itens.some((o) => o.id_ocorrencia === estado.selecionada)) {
      estado.selecionada = null;
      $('painel-detalhe').innerHTML = '<p class="text-sm text-ink-soft">Selecione uma ocorrência para ver os detalhes e as ações de gestão.</p>';
    }
    renderLista();
  } catch (e) {
    $('lista-ocorrencias').innerHTML = `<p class="p-6 text-sm text-red-700">${escaparHTML(e.message)}</p>`;
    toast(e.message, 'erro');
  }
}

async function abrirOcorrencia(id) {
  try {
    const occ = await api(`/gestao/ocorrencias/${id}`);
    renderDetalhe(occ);
    const url = new URL(location.href);
    url.searchParams.set('ocorrencia', id);
    history.replaceState(null, '', url);
  } catch (e) {
    toast(e.message, 'erro');
  }
}

async function carregarPainel() {
  const tarefas = await Promise.allSettled([
    api('/gestao/resumo'),
    carregarOcorrencias(),
  ]);
  if (tarefas[0].status === 'fulfilled') renderResumo(tarefas[0].value);
  else toast(tarefas[0].reason.message, 'erro');
}

async function salvarDescricao(event) {
  event.preventDefault();
  const id = estado.selecionada;
  try {
    await api(`/gestao/ocorrencias/${id}`, {
      method: 'PUT',
      json: { descricao: $('editar-descricao').value.trim() || null },
    });
    toast('Descrição atualizada.', 'sucesso');
    await Promise.all([carregarOcorrencias(), abrirOcorrencia(id)]);
  } catch (e) {
    toast(e.message, 'erro');
  }
}

async function cancelarOcorrencia(event) {
  const botao = event.currentTarget;
  const id = Number(botao.dataset.cancelar);
  botao.disabled = true;
  try {
    await api(`/gestao/ocorrencias/${id}`, { method: 'DELETE' });
    toast('Ocorrência cancelada. O histórico foi preservado.', 'sucesso');
    estado.selecionada = id;
    await carregarPainel();
    await abrirOcorrencia(id);
  } catch (e) {
    botao.disabled = false;
    toast(e.message, 'erro');
  }
}

function atualizarCategorias() {
  const tipo = estado.tipos.find((t) => t.codigo === $('nova-tipo').value);
  const categorias = tipo?.categorias || [];
  $('nova-categoria-wrap').classList.toggle('hidden', !categorias.length);
  $('nova-categoria').innerHTML = categorias.map((c) => `<option value="${escaparHTML(c)}">${escaparHTML(c)}</option>`).join('');
  $('nova-categoria').required = categorias.length > 0;
}

async function registrarOcorrencia(event) {
  event.preventDefault();
  const form = event.currentTarget;
  if (!estado.tipos.length) {
    toast('Não há tipos de ocorrência disponíveis para registrar.', 'erro');
    return;
  }
  const tipo = estado.tipos.find((t) => t.codigo === $('nova-tipo').value);
  const json = {
    tipo: tipo.codigo,
    categoria: tipo.categorias?.length ? $('nova-categoria').value : null,
    descricao: $('nova-descricao').value.trim() || null,
    latitude: Number($('nova-latitude').value),
    longitude: Number($('nova-longitude').value),
  };
  try {
    await api('/ocorrencias', { method: 'POST', json });
    toast('Ocorrência registrada.', 'sucesso');
    form.reset();
    atualizarCategorias();
    estado.pagina = 0;
    $('filtro-status').value = 'aberta';
    await carregarPainel();
  } catch (e) {
    toast(e.message, 'erro');
  }
}

window.addEventListener('DOMContentLoaded', async () => {
  const eu = await exigirPapel(['gestor', 'admin']);
  $('ola').textContent = `Olá, ${eu.nome.split(' ')[0]}.`;
  try {
    estado.tipos = await api('/ocorrencias/tipos');
    $('nova-tipo').innerHTML = estado.tipos.map((t) => `<option value="${escaparHTML(t.codigo)}">${escaparHTML(t.nome)}</option>`).join('');
    $('form-criar').querySelector('[type="submit"]').disabled = !estado.tipos.length;
    atualizarCategorias();
  } catch (e) {
    toast(`Não foi possível carregar os tipos de ocorrência: ${e.message}`, 'erro');
  }
  $('nova-tipo').addEventListener('change', atualizarCategorias);
  $('form-criar').addEventListener('submit', registrarOcorrencia);
  $('atualizar').addEventListener('click', carregarPainel);
  $('aplicar-filtros').addEventListener('click', () => {
    estado.pagina = 0;
    carregarOcorrencias();
  });
  $('filtro-status').addEventListener('change', () => {
    estado.pagina = 0;
    carregarOcorrencias();
  });
  $('filtro-ordem').addEventListener('change', () => {
    estado.pagina = 0;
    carregarOcorrencias();
  });
  $('lista-ocorrencias').addEventListener('click', (event) => {
    const item = event.target.closest('[data-abrir]');
    if (item) abrirOcorrencia(Number(item.dataset.abrir));
  });
  $('pagina-anterior').addEventListener('click', () => {
    estado.pagina = Math.max(0, estado.pagina - POR_PAGINA);
    carregarOcorrencias();
  });
  $('pagina-proxima').addEventListener('click', () => {
    if (estado.pagina + POR_PAGINA < estado.total) {
      estado.pagina += POR_PAGINA;
      carregarOcorrencias();
    }
  });

  await carregarPainel();
  const idInicial = new URLSearchParams(location.search).get('ocorrencia');
  if (idInicial && /^\d+$/.test(idInicial)) abrirOcorrencia(Number(idInicial));
});
