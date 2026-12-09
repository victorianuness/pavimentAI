const $cid = (id) => document.getElementById(id);
const estadoCidadao = {
  usuario: null,
  ocorrencias: [],
  notificacoes: [],
  notificacoesNaoLidas: 0,
  tipos: [],
  localizacao: null,
};

function dataCurta(data) {
  return data ? new Date(data).toLocaleDateString('pt-BR') : '—';
}

function rotuloTipo(codigo) {
  return estadoCidadao.tipos.find((tipo) => tipo.codigo === codigo)?.nome || codigo || 'Ocorrência';
}

function abrirVista(nome) {
  document.querySelectorAll('[data-vista]').forEach((vista) => {
    vista.hidden = vista.dataset.vista !== nome;
  });
  document.querySelectorAll('[data-abrir-vista]').forEach((botao) => {
    const ativo = botao.dataset.abrirVista === nome;
    if (botao.tagName === 'BUTTON') {
      botao.setAttribute('aria-current', ativo ? 'page' : 'false');
      botao.classList.toggle('btn-primary', ativo);
      botao.classList.toggle('btn-outline', !ativo);
    }
  });
  if (nome === 'ocorrencias') carregarOcorrencias();
  if (nome === 'notificacoes') carregarNotificacoes();
  if (nome === 'nova') $cid('novo-tipo').focus();
  $cid('painel').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderOcorrencias(container, ocorrencias, vazio) {
  if (!ocorrencias.length) {
    container.innerHTML = `<p class="text-sm text-ink-soft">${vazio}</p>`;
    return;
  }
  container.innerHTML = ocorrencias.map((ocorrencia) => {
    const id = Number(ocorrencia.id_ocorrencia);
    const coords = `${Number(ocorrencia.latitude).toFixed(5)}, ${Number(ocorrencia.longitude).toFixed(5)}`;
    return `<article class="rounded-xl border border-line p-4 flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <p class="font-bold text-white">#${id} · ${escaparHTML(rotuloTipo(ocorrencia.tipo))}${ocorrencia.categoria ? ` · ${escaparHTML(ocorrencia.categoria.replace(/_/g, ' '))}` : ''}</p>
        <p class="text-xs text-ink-soft mt-1">${escaparHTML(dataCurta(ocorrencia.criado_em))} · ${escaparHTML(coords)}</p>
        <p class="mt-2">${badgeStatus(ocorrencia.status)}</p>
      </div>
      <button type="button" class="btn btn-outline btn-sm" data-detalhe-ocorrencia="${id}">Acompanhar</button>
    </article>`;
  }).join('');
}

function renderNotificacoes(container, notificacoes, vazio) {
  if (!notificacoes.length) {
    container.innerHTML = `<p class="text-sm text-ink-soft">${vazio}</p>`;
    return;
  }
  container.innerHTML = notificacoes.map((aviso) => `
    <article class="rounded-xl border border-line p-4 ${aviso.lida_em ? '' : 'bg-brand-100/5'}">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p class="font-semibold text-white">${escaparHTML(aviso.mensagem)}</p>
          <p class="text-xs text-ink-soft mt-1">Ocorrência #${Number(aviso.id_ocorrencia)} · ${escaparHTML(formatarData(aviso.criado_em))}</p>
        </div>
        <div class="flex gap-2">
          <button type="button" class="btn btn-ghost btn-sm" data-detalhe-ocorrencia="${Number(aviso.id_ocorrencia)}">Ver ocorrência</button>
          ${aviso.lida_em ? '' : `<button type="button" class="btn btn-outline btn-sm" data-marcar-lida="${Number(aviso.id_notificacao)}">Marcar como lida</button>`}
        </div>
      </div>
    </article>`).join('');
}

function atualizarResumo() {
  const abertas = estadoCidadao.ocorrencias.filter((item) => item.status === 'aberta').length;
  const resolvidas = estadoCidadao.ocorrencias.filter((item) => item.status === 'resolvida').length;
  const naoLidas = estadoCidadao.notificacoesNaoLidas;
  $cid('resumo-abertas').textContent = String(abertas);
  $cid('resumo-resolvidas').textContent = String(resolvidas);
  $cid('resumo-nao-lidas').textContent = String(naoLidas);
  $cid('sino-nao-lidas').textContent = naoLidas ? `(${naoLidas})` : '';
}

async function carregarOcorrencias() {
  const lista = $cid('lista-ocorrencias');
  lista.innerHTML = '<p class="text-sm text-ink-soft">Carregando suas ocorrências…</p>';
  try {
    const pagina = await api('/ocorrencias/minhas?limite=100');
    estadoCidadao.ocorrencias = pagina.itens || [];
    renderOcorrencias(lista, estadoCidadao.ocorrencias, 'Você ainda não registrou ocorrências.');
    renderOcorrencias($cid('inicio-ocorrencias'), estadoCidadao.ocorrencias.slice(0, 3), 'Nenhuma solicitação registrada. Quando precisar, você pode registrar uma nova ocorrência.');
    atualizarResumo();
  } catch (erro) {
    lista.innerHTML = `<p class="text-sm text-red-400">${escaparHTML(erro.message)}</p>`;
    toast(`Não foi possível carregar suas ocorrências: ${erro.message}`, 'erro');
  }
}

async function carregarNotificacoes() {
  const lista = $cid('lista-notificacoes');
  lista.innerHTML = '<p class="text-sm text-ink-soft">Carregando notificações…</p>';
  try {
    const pagina = await api('/notificacoes?limite=100');
    estadoCidadao.notificacoes = pagina.itens || [];
    estadoCidadao.notificacoesNaoLidas = pagina.nao_lidas || 0;
    renderNotificacoes(lista, estadoCidadao.notificacoes, 'Você não tem atualizações por enquanto.');
    renderNotificacoes($cid('inicio-atualizacoes'), estadoCidadao.notificacoes.slice(0, 3), 'As atualizações das suas solicitações aparecerão aqui.');
    atualizarResumo();
  } catch (erro) {
    lista.innerHTML = `<p class="text-sm text-red-400">${escaparHTML(erro.message)}</p>`;
    toast(`Não foi possível carregar as notificações: ${erro.message}`, 'erro');
  }
}

function preencherTipos() {
  const seletor = $cid('novo-tipo');
  seletor.innerHTML = '<option value="">Selecione o problema</option>' + estadoCidadao.tipos.map((tipo) =>
    `<option value="${escaparHTML(tipo.codigo)}">${escaparHTML(tipo.nome)}</option>`).join('');
  const inicial = estadoCidadao.tipos.find((tipo) => tipo.codigo === 'buraco') || estadoCidadao.tipos[0];
  if (inicial) seletor.value = inicial.codigo;
  atualizarCategorias();
}

function atualizarCategorias() {
  const tipo = estadoCidadao.tipos.find((item) => item.codigo === $cid('novo-tipo').value);
  const categorias = tipo?.categorias || [];
  const seletor = $cid('nova-categoria');
  $cid('categoria-wrap').hidden = !categorias.length;
  seletor.required = categorias.length > 0;
  seletor.innerHTML = categorias.length
    ? '<option value="">Selecione uma categoria</option>' + categorias.map((categoria) =>
      `<option value="${escaparHTML(categoria)}">${escaparHTML(categoria.replace(/_/g, ' '))}</option>`).join('')
    : '';
}

function atualizarLocalizacao(latitude, longitude) {
  estadoCidadao.localizacao = { latitude, longitude };
  $cid('confirmar-local').disabled = false;
  $cid('confirmar-local').checked = false;
  $cid('localizacao-texto').innerHTML = `Localização encontrada: <a class="underline" target="_blank" rel="noopener noreferrer" href="https://www.openstreetmap.org/?mlat=${latitude}&mlon=${longitude}#map=18/${latitude}/${longitude}">${latitude.toFixed(5)}, ${longitude.toFixed(5)} · conferir no mapa</a>`;
}

function obterLocalizacao() {
  const texto = $cid('localizacao-texto');
  if (!navigator.geolocation) {
    texto.textContent = 'Este navegador não disponibiliza localização GPS.';
    toast(texto.textContent, 'erro');
    return;
  }
  texto.textContent = 'Obtendo localização…';
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => atualizarLocalizacao(coords.latitude, coords.longitude),
    (erro) => {
      texto.textContent = erro.code === erro.PERMISSION_DENIED
        ? 'Permita o acesso à localização para registrar a ocorrência.'
        : 'Não foi possível obter o GPS. Tente novamente em um local com sinal.';
      toast(texto.textContent, 'erro');
    },
    { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
  );
}

function renderizarPreviaFotos() {
  const fotos = [...$cid('novas-fotos').files];
  const previa = $cid('previa-fotos');
  previa.querySelectorAll('img').forEach((imagem) => URL.revokeObjectURL(imagem.src));
  previa.innerHTML = '';
  if (fotos.length > 5) {
    $cid('novas-fotos').value = '';
    toast('Você pode anexar até 5 fotos.', 'aviso');
    return;
  }
  fotos.forEach((foto) => {
    const imagem = document.createElement('img');
    imagem.src = URL.createObjectURL(foto);
    imagem.alt = `Prévia da foto ${foto.name}`;
    imagem.className = 'w-20 h-20 rounded-lg object-cover border border-line';
    previa.appendChild(imagem);
  });
}

async function enviarOcorrencia(event) {
  event.preventDefault();
  if (!estadoCidadao.localizacao || !$cid('confirmar-local').checked) {
    toast('Obtenha o GPS e confirme o local antes de enviar.', 'aviso');
    return;
  }
  const fotos = [...$cid('novas-fotos').files];
  if (fotos.length > 5) {
    toast('Você pode anexar até 5 fotos.', 'aviso');
    return;
  }
  if (fotos.some((foto) => foto.size > 8 * 1024 * 1024 || !['image/jpeg', 'image/png', 'image/webp'].includes(foto.type))) {
    toast('Cada foto deve ser JPEG, PNG ou WEBP e ter no máximo 8 MB.', 'aviso');
    return;
  }
  const descricao = $cid('nova-descricao').value.trim();
  const endereco = $cid('novo-endereco').value.trim();
  const descricaoCompleta = endereco ? `Endereço indicado: ${endereco}\n\n${descricao}` : descricao;
  if (descricaoCompleta.length > 1000) {
    toast('A descrição e o endereço juntos podem ter no máximo 1.000 caracteres.', 'aviso');
    return;
  }

  const tipo = $cid('novo-tipo').value;
  const body = {
    tipo,
    categoria: $cid('nova-categoria').value || null,
    descricao: descricaoCompleta,
    latitude: estadoCidadao.localizacao.latitude,
    longitude: estadoCidadao.localizacao.longitude,
  };
  const botao = $cid('btn-enviar-ocorrencia');
  botao.disabled = true;
  $cid('estado-envio').textContent = 'Enviando ocorrência…';
  try {
    let ocorrencia;
    try {
      ocorrencia = await api('/ocorrencias', { method: 'POST', json: body });
    } catch (erro) {
      const duplicada = erro.status === 409 &&
        (erro.detail?.detail?.codigo === 'ocorrencia_duplicada' || erro.detail?.codigo === 'ocorrencia_duplicada');
      if (!duplicada) throw erro;
      const ids = (erro.detail?.detail?.proximas || erro.detail?.proximas || [])
        .map((item) => `#${item.id_ocorrencia} (${item.distancia_m} m)`).join(', ');
      if (!confirm(`Já existe um registro parecido por perto${ids ? `: ${ids}` : ''}. Deseja registrar mesmo assim?`)) {
        $cid('estado-envio').textContent = '';
        return;
      }
      ocorrencia = await api('/ocorrencias', { method: 'POST', json: { ...body, criar_mesmo_assim: true } });
    }

    let erroFoto = null;
    for (const foto of fotos) {
      const dados = new FormData();
      dados.append('arquivo', foto);
      dados.append('fonte', 'camera');
      dados.append('latitude', String(body.latitude));
      dados.append('longitude', String(body.longitude));
      try {
        await api(`/ocorrencias/${ocorrencia.id_ocorrencia}/fotos`, { method: 'POST', body: dados });
      } catch (erro) {
        erroFoto = erro;
        break;
      }
    }

    $cid('form-nova-ocorrencia').reset();
    $cid('previa-fotos').innerHTML = '';
    $cid('confirmar-local').disabled = true;
    $cid('localizacao-texto').textContent = 'A localização GPS é necessária para registrar o problema.';
    estadoCidadao.localizacao = null;
    await carregarOcorrencias();
    await carregarNotificacoes();
    if (erroFoto) {
      $cid('estado-envio').textContent = `Ocorrência #${ocorrencia.id_ocorrencia} registrada, mas uma foto não foi enviada.`;
      toast(`Ocorrência #${ocorrencia.id_ocorrencia} registrada. Falha ao enviar foto: ${erroFoto.message}`, 'aviso');
    } else {
      $cid('estado-envio').textContent = `Ocorrência #${ocorrencia.id_ocorrencia} enviada com sucesso.`;
      toast(`Ocorrência #${ocorrencia.id_ocorrencia} enviada com sucesso.`, 'sucesso');
    }
    abrirVista('ocorrencias');
  } catch (erro) {
    $cid('estado-envio').textContent = `Não foi possível enviar: ${erro.message}`;
    toast(`Não foi possível enviar a ocorrência: ${erro.message}`, 'erro');
  } finally {
    botao.disabled = false;
  }
}

async function abrirDetalhe(id) {
  const modal = $cid('modal-detalhe-cidadao');
  const conteudo = $cid('detalhe-cid-conteudo');
  $cid('detalhe-cid-titulo').textContent = `Ocorrência #${id}`;
  conteudo.innerHTML = '<p class="text-sm text-ink-soft">Carregando detalhes…</p>';
  modal.classList.remove('hidden');
  try {
    const [ocorrencia, fotos] = await Promise.all([
      api(`/ocorrencias/${id}`),
      api(`/ocorrencias/${id}/fotos`),
    ]);
    const historico = estadoCidadao.notificacoes.filter((aviso) => Number(aviso.id_ocorrencia) === id);
    const endereco = ocorrencia.descricao?.match(/^Endereço indicado: (.+)$/m)?.[1];
    const coordenadas = `${Number(ocorrencia.latitude).toFixed(5)}, ${Number(ocorrencia.longitude).toFixed(5)}`;
    const fotosHtml = fotos.length ? fotos.map((foto) => `
      <div class="rounded-xl overflow-hidden border border-line">
        <img data-foto-url="${escaparHTML(API_BASE + foto.url)}" alt="Foto enviada para a ocorrência #${id}" class="w-full h-48 object-contain bg-black/20" />
      </div>`).join('') : '<p class="text-sm text-ink-soft">Nenhuma fotografia anexada.</p>';
    conteudo.innerHTML = `
      <div class="flex flex-wrap items-center gap-2">${badgeStatus(ocorrencia.status)}<span class="badge badge-cinza">${escaparHTML(rotuloTipo(ocorrencia.tipo))}</span></div>
      <p class="text-sm text-ink-soft">Registrada em ${escaparHTML(formatarData(ocorrencia.criado_em))}${endereco ? ` · ${escaparHTML(endereco)}` : ''}</p>
      <p class="rounded-xl border border-line p-4 text-sm text-ink">${escaparHTML(ocorrencia.descricao || 'Sem descrição informada.')}</p>
      <a class="text-sm underline" target="_blank" rel="noopener noreferrer" href="https://www.openstreetmap.org/?mlat=${Number(ocorrencia.latitude)}&mlon=${Number(ocorrencia.longitude)}#map=18/${Number(ocorrencia.latitude)}/${Number(ocorrencia.longitude)}">Ver localização · ${escaparHTML(coordenadas)}</a>
      <div class="grid sm:grid-cols-2 gap-3">${fotosHtml}</div>
      <section><h3 class="font-bold text-white">Histórico de atualizações</h3>
        <ol class="mt-2 space-y-2">
          <li class="rounded-lg border border-line p-3 text-sm text-ink-soft">Registro criado · ${escaparHTML(formatarData(ocorrencia.criado_em))}</li>
          ${historico.map((aviso) => `<li class="rounded-lg border border-line p-3 text-sm text-ink-soft">${escaparHTML(formatarData(aviso.criado_em))} · ${escaparHTML(aviso.mensagem)}</li>`).join('')}
        </ol>
      </section>`;
    carregarFotosAutenticadas(conteudo);
  } catch (erro) {
    conteudo.innerHTML = `<p class="text-sm text-red-400">${escaparHTML(erro.message)}</p>`;
    toast(`Não foi possível carregar a ocorrência: ${erro.message}`, 'erro');
  }
}

async function marcarNotificacaoLida(id) {
  try {
    await api(`/notificacoes/${id}/lida`, { method: 'POST' });
    await carregarNotificacoes();
  } catch (erro) {
    toast(`Não foi possível atualizar a notificação: ${erro.message}`, 'erro');
  }
}

async function salvarPerfil(event) {
  event.preventDefault();
  try {
    const usuario = await api('/auth/me', {
      method: 'PATCH',
      json: {
        nome: $cid('perfil-nome').value.trim(),
        telefone: $cid('perfil-telefone').value.trim() || null,
      },
    });
    estadoCidadao.usuario = { ...estadoCidadao.usuario, ...usuario };
    $cid('boas-vindas').textContent = `Olá, ${estadoCidadao.usuario.nome.split(' ')[0]}!`;
    toast('Perfil atualizado.', 'sucesso');
  } catch (erro) {
    toast(`Não foi possível salvar o perfil: ${erro.message}`, 'erro');
  }
}

async function salvarResidencia(event) {
  event.preventDefault();
  try {
    const cep = $cid('perfil-cep').value.replace(/\D/g, '');
    const atualizado = await api('/auth/residencia', { method: 'PUT', json: { cep } });
    estadoCidadao.usuario = { ...estadoCidadao.usuario, ...atualizado };
    const municipio = atualizado.municipio_residencia
      ? `${atualizado.municipio_residencia}${atualizado.uf_residencia ? ` · ${atualizado.uf_residencia}` : ''}`
      : 'Município não identificado na área de atendimento.';
    $cid('perfil-municipio').textContent = `Município: ${municipio}`;
    $cid('perfil-municipio-residencia').textContent = `Município: ${municipio}`;
    $cid('municipio-cidadao').textContent = atualizado.municipio_residencia
      ? `Solicitações de ${municipio}`
      : 'Acompanhe e ajude a cuidar da sua cidade.';
    $cid('form-residencia').reset();
    toast('Município atualizado.', 'sucesso');
  } catch (erro) {
    toast(`Não foi possível atualizar o município: ${erro.message}`, 'erro');
  }
}

async function alterarSenha(event) {
  event.preventDefault();
  try {
    await api('/auth/me/senha', {
      method: 'POST',
      json: { senha_atual: $cid('senha-atual').value, senha_nova: $cid('senha-nova').value },
    });
    $cid('form-senha').reset();
    toast('Senha alterada com sucesso.', 'sucesso');
  } catch (erro) {
    toast(`Não foi possível alterar a senha: ${erro.message}`, 'erro');
  }
}

function configurarEventos() {
  document.querySelectorAll('[data-portal-auth]').forEach((botao) => {
    botao.addEventListener('click', () => abrirModalAuth(botao.dataset.portalAuth));
  });
  document.querySelectorAll('[data-abrir-vista]').forEach((botao) => {
    botao.addEventListener('click', () => abrirVista(botao.dataset.abrirVista));
  });
  $cid('btn-localizacao').addEventListener('click', obterLocalizacao);
  $cid('novo-tipo').addEventListener('change', atualizarCategorias);
  $cid('novas-fotos').addEventListener('change', renderizarPreviaFotos);
  $cid('form-nova-ocorrencia').addEventListener('submit', enviarOcorrencia);
  $cid('btn-atualizar-ocorrencias').addEventListener('click', carregarOcorrencias);
  $cid('btn-marcar-todas').addEventListener('click', async () => {
    try {
      await api('/notificacoes/lidas', { method: 'POST' });
      await carregarNotificacoes();
    } catch (erro) {
      toast(`Não foi possível marcar as notificações como lidas: ${erro.message}`, 'erro');
    }
  });
  $cid('form-perfil').addEventListener('submit', salvarPerfil);
  $cid('form-residencia').addEventListener('submit', salvarResidencia);
  $cid('form-senha').addEventListener('submit', alterarSenha);
  document.addEventListener('click', (event) => {
    const detalhe = event.target.closest('[data-detalhe-ocorrencia]');
    if (detalhe) abrirDetalhe(Number(detalhe.dataset.detalheOcorrencia));
    const lida = event.target.closest('[data-marcar-lida]');
    if (lida) marcarNotificacaoLida(Number(lida.dataset.marcarLida));
  });
  $cid('fechar-detalhe-cid').addEventListener('click', () => $cid('modal-detalhe-cidadao').classList.add('hidden'));
  $cid('modal-detalhe-cidadao').addEventListener('click', (event) => {
    if (event.target.id === 'modal-detalhe-cidadao') $cid('modal-detalhe-cidadao').classList.add('hidden');
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') $cid('modal-detalhe-cidadao').classList.add('hidden');
  });
}

window.addEventListener('DOMContentLoaded', async () => {
  configurarEventos();
  try {
    const usuario = await usuarioAtual();
    if (!usuario) {
      document.querySelectorAll('[data-portal-auth]').forEach((botao) => {
        botao.addEventListener('click', () => {
          const query = new URLSearchParams(location.search);
          if (query.has('nova')) {
            const volta = encodeURIComponent(`${location.pathname}${location.search}`);
            location.href = `${RAIZ}index.html?auth=login&volta=${volta}`;
          }
        }, { once: true });
      });
      return;
    }
    if (usuario.papel !== 'cidadao') {
      location.replace(painelDoPapel(usuario.papel));
      return;
    }
    estadoCidadao.usuario = usuario;
    $cid('cidadao-guest').hidden = true;
    $cid('cidadao-app').hidden = false;
    $cid('boas-vindas').textContent = `Olá, ${usuario.nome.split(' ')[0]}!`;
    if (usuario.municipio_residencia) {
      $cid('municipio-cidadao').textContent = `Solicitações de ${usuario.municipio_residencia}${usuario.uf_residencia ? ` · ${usuario.uf_residencia}` : ''}`;
      $cid('perfil-municipio').textContent = `Município: ${usuario.municipio_residencia}${usuario.uf_residencia ? ` · ${usuario.uf_residencia}` : ''}`;
      $cid('perfil-municipio-residencia').textContent = `Município: ${usuario.municipio_residencia}${usuario.uf_residencia ? ` · ${usuario.uf_residencia}` : ''}`;
    } else {
      $cid('perfil-municipio').textContent = 'Município ainda não informado.';
      $cid('perfil-municipio-residencia').textContent = 'Município ainda não informado.';
    }
    $cid('perfil-nome').value = usuario.nome || '';
    $cid('perfil-email').value = usuario.email || '';
    $cid('perfil-telefone').value = usuario.telefone || '';
    const [tipos, ocorrencias, notificacoes] = await Promise.all([
      api('/ocorrencias/tipos'),
      api('/ocorrencias/minhas?limite=100'),
      api('/notificacoes?limite=100'),
    ]);
    estadoCidadao.tipos = tipos || [];
    estadoCidadao.ocorrencias = ocorrencias.itens || [];
    estadoCidadao.notificacoes = notificacoes.itens || [];
    estadoCidadao.notificacoesNaoLidas = notificacoes.nao_lidas || 0;
    preencherTipos();
    renderOcorrencias($cid('lista-ocorrencias'), estadoCidadao.ocorrencias, 'Você ainda não registrou ocorrências.');
    renderOcorrencias($cid('inicio-ocorrencias'), estadoCidadao.ocorrencias.slice(0, 3), 'Nenhuma solicitação registrada. Quando precisar, você pode registrar uma nova ocorrência.');
    renderNotificacoes($cid('lista-notificacoes'), estadoCidadao.notificacoes, 'Você não tem atualizações por enquanto.');
    renderNotificacoes($cid('inicio-atualizacoes'), estadoCidadao.notificacoes.slice(0, 3), 'As atualizações das suas solicitações aparecerão aqui.');
    atualizarResumo();

    const query = new URLSearchParams(location.search);
    if (query.get('nova') === '1') {
      const latitude = Number(query.get('lat'));
      const longitude = Number(query.get('lon'));
      if (Number.isFinite(latitude) && Number.isFinite(longitude) &&
          latitude >= -90 && latitude <= 90 && longitude >= -180 && longitude <= 180) {
        atualizarLocalizacao(latitude, longitude);
      }
      abrirVista('nova');
    }
    if (query.has('ocorrencia')) abrirDetalhe(Number(query.get('ocorrencia')));
  } catch (erro) {
    toast(`Não foi possível carregar sua área do cidadão: ${erro.message}`, 'erro');
  }
});
