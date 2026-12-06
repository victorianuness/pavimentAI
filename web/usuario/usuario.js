const $ = (id) => document.getElementById(id);
let estadoPerfil = { usuario: null };

function iniciais(nome) {
  if (!nome) return 'CD';
  return nome
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join('');
}

// Compressor de imagem para foto de perfil
function comprimirFotoPerfil(arquivo) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(arquivo);
    img.onload = () => {
      URL.revokeObjectURL(url);
      let { width, height } = img;
      const maxLado = 500; // Avatar compacto
      if (width > maxLado || height > maxLado) {
        if (width > height) {
          height = Math.round((height * maxLado) / width);
          width = maxLado;
        } else {
          width = Math.round((width * maxLado) / height);
          height = maxLado;
        }
      }
      const canvas = document.createElement('canvas');
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(img, 0, 0, width, height);
      canvas.toBlob(
        (blob) => {
          if (!blob) return reject(new Error('Erro ao processar imagem.'));
          resolve(new File([blob], 'avatar.jpg', { type: 'image/jpeg' }));
        },
        'image/jpeg',
        0.85
      );
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('Falha ao carregar arquivo de imagem.'));
    };
    img.src = url;
  });
}

function preencherFormulario(u) {
  if (!u) return;
  $('ola').textContent = u.email || '';
  $('titulo-nome').textContent = u.nome || 'Meu perfil';
  $('subtitulo-email').textContent = `${u.email || ''} · Papel: ${u.papel || 'cidadao'}`;
  
  $('input-nome').value = u.nome || '';
  $('input-telefone').value = u.telefone || '';
  $('input-descricao').value = u.descricao || u.bio || '';

  if (u.foto_url) {
    $('avatar-img-preview').src = u.foto_url;
    $('avatar-img-preview').classList.remove('hidden');
    $('avatar-iniciais').classList.add('hidden');
  } else {
    $('avatar-iniciais').textContent = iniciais(u.nome);
    $('avatar-iniciais').classList.remove('hidden');
    $('avatar-img-preview').classList.add('hidden');
  }
}

// ==========================================================================
// PATCH — Atualizar dados, descrição e foto do perfil
// ==========================================================================
async function salvarPerfil(event) {
  event.preventDefault();
  try {
    const nome = $('input-nome').value.trim();
    const telefone = $('input-telefone').value.trim() || null;
    const descricao = $('input-descricao').value.trim() || null;

    // 1. Atualiza dados textuais (PATCH /auth/me)
    const atualizado = await api('/auth/me', {
      method: 'PATCH',
      json: { nome, telefone, descricao },
    });

    // 2. Se houver foto selecionada, envia para rota de avatar/foto
    const arquivoFoto = $('input-foto').files?.[0];
    let fotoUrl = atualizado.foto_url;
    if (arquivoFoto) {
      const fotoComprimida = await comprimirFotoPerfil(arquivoFoto);
      const fd = new FormData();
      fd.append('arquivo', fotoComprimida);
      const respFoto = await api('/auth/me/foto', { method: 'POST', body: fd });
      if (respFoto?.foto_url) fotoUrl = respFoto.foto_url;
    }

    estadoPerfil.usuario = { ...estadoPerfil.usuario, ...atualizado, foto_url: fotoUrl };
    preencherFormulario(estadoPerfil.usuario);
    toast('Perfil e biografia atualizados com sucesso!', 'sucesso');
    $('input-foto').value = '';
  } catch (e) {
    toast(e.message, 'erro');
  }
}

// ==========================================================================
// POST — Segurança / Alterar Senha
// ==========================================================================
async function alterarSenha(event) {
  event.preventDefault();
  try {
    const senha_atual = $('senha-atual').value;
    const nova_senha = $('senha-nova').value;

    await api('/auth/me/senha', {
      method: 'POST',
      json: { senha_atual, nova_senha },
    });

    $('form-seguranca').reset();
    toast('Senha alterada com sucesso.', 'sucesso');
  } catch (e) {
    toast(e.message, 'erro');
  }
}

// ==========================================================================
// DELETE — Exclusão de Conta / LGPD
// ==========================================================================
async function excluirContaLGPD() {
  if (!confirm('Atenção: Esta ação é irreversível. Seus dados pessoais serão anonimizados conforme a LGPD. Deseja prosseguir?')) return;
  try {
    await api('/auth/me', { method: 'DELETE' });
    toast('Conta excluída e anonimizada com sucesso.', 'sucesso');
    location.href = '../index.html';
  } catch (e) {
    toast(e.message, 'erro');
  }
}

// ==========================================================================
// INICIALIZAÇÃO
// ==========================================================================
window.addEventListener('DOMContentLoaded', async () => {
  const eu = await exigirPapel(['cidadao', 'gestor', 'admin']);
  estadoPerfil.usuario = eu;
  preencherFormulario(eu);

  $('form-perfil-detalhado').addEventListener('submit', salvarPerfil);
  $('form-seguranca').addEventListener('submit', alterarSenha);
  $('btn-deletar-conta').addEventListener('click', excluirContaLGPD);
});