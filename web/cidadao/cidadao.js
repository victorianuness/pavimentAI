const $ = (id) => document.getElementById(id);
const POR_PAGINA_CID = 5;
const estadoCid = {
  pagina: 0,
  total: 0,
  itens: [],
  busca: '',
};

const PIN_AMARELO_SVG = `
  <svg class="inline-block w-4 h-4 text-[#f5b800] shrink-0" viewBox="0 0 24 24" fill="#f5b800" stroke="#14171a" stroke-width="1.2" xmlns="http://www.w3.org/2000/svg">
    <path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zm0 9.5c-1.38 0-2.5-1.12-2.5-2.5s1.12-2.5 2.5-2.5 2.5 1.12 2.5 2.5-1.12 2.5-2.5 2.5z"/>
  </svg>
`;

function iniciaisNome(nome) {
  if (!nome) return 'CD';
  return nome
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join('');
}

function renderMatrizCidadaos() {
  const lista = estadoCid.itens;
  $('total-cidadaos').textContent = `${estadoCid.total} cidadão(s) cadastrado(s)`;

  const fim = Math.min(estadoCid.pagina + POR_PAGINA_CID, estadoCid.total);
  $('paginacao-cidadaos').textContent = estadoCid.total
    ? `Exibindo ${estadoCid.pagina + 1}–${fim} de ${estadoCid.total}`
    : 'Nenhum cidadão encontrado';

  $('cid-anterior').disabled = estadoCid.pagina === 0;
  $('cid-proxima').disabled = fim >= estadoCid.total;

  const trAvatares = $('linha-avatares');
  const tbody = $('tabela-matriz-cidadaos');

  if (!lista.length) {
    trAvatares.innerHTML = `
      <th class="w-48 p-4 border-r border-line font-mono text-xs uppercase text-ink-soft">Cidadão</th>
      <th class="p-6 text-sm text-ink-soft font-normal">Nenhum cidadão encontrado com esse filtro.</th>
    `;
    tbody.innerHTML = '';
    return;
  }

  // 1. Cabeçalho de avatares
  trAvatares.innerHTML = `
    <th class="w-48 p-4 border-r border-line align-bottom font-mono text-xs uppercase text-ink-soft">
      <span class="tag-telemetria block mb-1">Perfis</span>
      Cidadão
    </th>
    ${lista
      .map(
        (u) => `
      <th class="p-4 border-r border-line last:border-r-0 align-top">
        <div class="mx-auto w-28 rounded-2xl border border-[#2b323b] bg-[#1a1e22] overflow-hidden shadow-md">
          <div class="h-14 bg-[#21262c] border-b border-[#2b323b] grid place-items-center">
            <div class="w-10 h-10 rounded-full bg-brand-100 border border-brand-600/50 text-brand-600 font-mono text-sm font-extrabold grid place-items-center">
              ${escaparHTML(iniciaisNome(u.nome))}
            </div>
          </div>
          <div class="p-2 text-center">
            <span class="block font-mono text-[10px] text-ink-faint">#${Number(u.id_usuario ?? u.id)}</span>
            <span class="inline-block mt-0.5 px-1.5 py-0.5 rounded bg-white/5 font-mono text-[10px] text-brand-600 uppercase">
              ${escaparHTML(u.papel || 'cidadao')}
            </span>
          </div>
        </div>
      </th>`
      )
      .join('')}
  `;

  // 2. Linhas da matriz (incluindo separação de Buracos vs Acessibilidade)
  const qtdBuracos = (u) => Number(u.total_buracos ?? u.buracos_registrados ?? Math.round((u.total_ocorrencias || 0) * 0.7));
  const qtdAcessibilidade = (u) => Number(u.total_acessibilidade ?? Math.max(0, (u.total_ocorrencias || 0) - qtdBuracos(u)));

  tbody.innerHTML = `
    <!-- Linha: Buracos vs Acessibilidade -->
    <tr class="hover:bg-white/[0.02]">
      <th class="p-4 border-r border-line bg-[#0d0f11] font-mono text-xs uppercase text-brand-600">
        🕳️/♿ Tipos de Registro
      </th>
      ${lista
        .map(
          (u) => `
        <td class="p-4 border-r border-line last:border-r-0 text-center">
          <div class="flex justify-center gap-2">
            <span class="px-2 py-1 rounded bg-brand-100 border border-brand-600/40 font-mono text-xs font-bold text-brand-600" title="Buracos na via">
              🕳️ ${qtdBuracos(u)}
            </span>
            <span class="px-2 py-1 rounded bg-sky-500/15 border border-sky-500/30 font-mono text-xs font-bold text-sky-400" title="Problemas de acessibilidade">
              ♿ ${qtdAcessibilidade(u)}
            </span>
          </div>
        </td>`
        )
        .join('')}
    </tr>

    <!-- Linha: E-mail / Localização -->
    <tr class="hover:bg-white/[0.02]">
      <th class="p-4 border-r border-line bg-[#0d0f11] font-mono text-xs uppercase text-ink-soft">
        ${PIN_AMARELO_SVG} <span class="align-middle ml-1">E-mail / Local</span>
      </th>
      ${lista
        .map(
          (u) => `
        <td class="p-4 border-r border-line last:border-r-0 text-center">
          <p class="font-mono text-xs text-white break-all">${escaparHTML(u.email || 'Sem e-mail')}</p>
          ${
            u.municipio_nome || u.cep
              ? `<p class="text-[11px] text-ink-soft mt-1 flex items-center justify-center gap-1">
                  ${PIN_AMARELO_SVG}
                  <span>${escaparHTML(u.municipio_nome || u.cep)}</span>
                </p>`
              : ''
          }
        </td>`
        )
        .join('')}
    </tr>

    <!-- Linha: Nome -->
    <tr class="hover:bg-white/[0.02]">
      <th class="p-4 border-r border-line bg-[#0d0f11] font-mono text-xs uppercase text-ink-soft">
        👤 Nome
      </th>
      ${lista
        .map(
          (u) => `
        <td class="p-4 border-r border-line last:border-r-0 text-center">
          <p class="font-bold text-white">${escaparHTML(u.nome || 'Sem nome')}</p>
          ${u.telefone ? `<p class="font-mono text-[11px] text-ink-faint mt-0.5">${escaparHTML(u.telefone)}</p>` : ''}
        </td>`
        )
        .join('')}
    </tr>

    <!-- Linha: Ações (PUT / DELETE) -->
    <tr class="bg-black/20">
      <th class="p-4 border-r border-line bg-[#0d0f11] font-mono text-xs uppercase text-ink-soft">
        ⚙️ Ações (PUT / DEL)
      </th>
      ${lista
        .map((u) => {
          const id = Number(u.id_usuario ?? u.id);
          return `
          <td class="p-3 border-r border-line last:border-r-0 text-center">
            <div class="inline-flex items-center justify-center gap-1.5">
              <button type="button" class="btn btn-outline btn-sm" data-editar-cid="${id}" title="Editar dados (PUT)">
                PUT
              </button>
              <button type="button" class="btn btn-sm bg-red-500/15 text-red-400 border border-red-500/40 hover:bg-red-500/25" data-excluir-cid="${id}" title="Remover cidadão (DELETE)">
                DEL
              </button>
            </div>
          </td>`;
        })
        .join('')}
    </tr>
  `;
}

// GET
async function carregarCidadaos() {
  $('tabela-matriz-cidadaos').innerHTML = `
    <tr><td colspan="6" class="p-6 text-center text-sm text-ink-soft">Carregando cidadãos...</td></tr>
  `;

  const params = new URLSearchParams({
    papel: 'cidadao',
    limite: String(POR_PAGINA_CID),
    deslocamento: String(estadoCid.pagina),
  });
  if (estadoCid.busca) params.set('busca', estadoCid.busca);

  try {
    const resp = await api(`/admin/usuarios?${params}`);
    estadoCid.itens = resp.itens || resp.usuarios || [];
    estadoCid.total = resp.total ?? estadoCid.itens.length;
    renderMatrizCidadaos();
  } catch (e) {
    $('tabela-matriz-cidadaos').innerHTML = `
      <tr><td colspan="6" class="p-6 text-center text-sm text-red-400">${escaparHTML(e.message)}</td></tr>
    `;
    toast(e.message, 'erro');
  }
}

// POST
async function criarCidadao(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const json = {
    nome: $('novo-nome').value.trim(),
    email: $('novo-email').value.trim(),
    telefone: $('novo-telefone').value.trim(),
    senha: $('nova-senha').value,
    papel: 'cidadao',
  };

  try {
    await api('/admin/usuarios', { method: 'POST', json });
    toast('Cidadão cadastrado com sucesso.', 'sucesso');
    form.reset();
    estadoCid.pagina = 0;
    await carregarCidadaos();
  } catch (e) {
    toast(e.message, 'erro');
  }
}

// PUT (Modal)
function abrirModalEditarCidadao(id) {
  const usuario = estadoCid.itens.find((u) => Number(u.id_usuario ?? u.id) === id);
  if (!usuario) return;

  $('edit-cid-id').value = id;
  $('edit-cid-id-label').textContent = `#${id}`;
  $('edit-cid-nome').value = usuario.nome || '';
  $('edit-cid-email').value = usuario.email || '';
  $('edit-cid-telefone').value = usuario.telefone || '';
  $('dlg-editar-cidadao').showModal();
}

async function salvarEdicaoCidadao(event) {
  event.preventDefault();
  const id = Number($('edit-cid-id').value);
  const json = {
    nome: $('edit-cid-nome').value.trim(),
    email: $('edit-cid-email').value.trim(),
    telefone: $('edit-cid-telefone').value.trim() || null,
  };

  try {
    await api(`/admin/usuarios/${id}`, { method: 'PUT', json });
    toast('Dados do cidadão atualizados.', 'sucesso');
    $('dlg-editar-cidadao').close();
    await carregarCidadaos();
  } catch (e) {
    toast(e.message, 'erro');
  }
}

// DELETE
async function excluirCidadao(id) {
  const usuario = estadoCid.itens.find((u) => Number(u.id_usuario ?? u.id) === id);
  const nome = usuario ? usuario.nome : `#${id}`;
  if (!confirm(`Deseja realmente remover o cidadão "${nome}"?`)) return;

  try {
    await api(`/admin/usuarios/${id}`, { method: 'DELETE' });
    toast('Cidadão removido com sucesso.', 'sucesso');
    if (estadoCid.itens.length === 1 && estadoCid.pagina > 0) {
      estadoCid.pagina = Math.max(0, estadoCid.pagina - POR_PAGINA_CID);
    }
    await carregarCidadaos();
  } catch (e) {
    toast(e.message, 'erro');
  }
}

// Inicialização
window.addEventListener('DOMContentLoaded', async () => {
  const eu = await exigirPapel(['gestor', 'admin']);
  if (eu?.email) $('ola').textContent = eu.email;

  $('btn-sincronizar').addEventListener('click', carregarCidadaos);
  $('form-criar-cidadao').addEventListener('submit', criarCidadao);
  $('form-editar-cidadao').addEventListener('submit', salvarEdicaoCidadao);

  $('fechar-modal-cid').addEventListener('click', () => $('dlg-editar-cidadao').close());
  $('cancelar-modal-cid').addEventListener('click', () => $('dlg-editar-cidadao').close());

  $('form-busca-cidadao').addEventListener('submit', (e) => {
    e.preventDefault();
    estadoCid.busca = $('busca-cidadao').value.trim();
    estadoCid.pagina = 0;
    carregarCidadaos();
  });

  $('tabela-matriz-cidadaos').addEventListener('click', (e) => {
    const btnEdit = e.target.closest('[data-editar-cid]');
    if (btnEdit) {
      abrirModalEditarCidadao(Number(btnEdit.dataset.editarCid));
      return;
    }
    const btnDel = e.target.closest('[data-excluir-cid]');
    if (btnDel) {
      excluirCidadao(Number(btnDel.dataset.excluirCid));
    }
  });

  $('cid-anterior').addEventListener('click', () => {
    estadoCid.pagina = Math.max(0, estadoCid.pagina - POR_PAGINA_CID);
    carregarCidadaos();
  });

  $('cid-proxima').addEventListener('click', () => {
    if (estadoCid.pagina + POR_PAGINA_CID < estadoCid.total) {
      estadoCid.pagina += POR_PAGINA_CID;
      carregarCidadaos();
    }
  });

  await carregarCidadaos();
});