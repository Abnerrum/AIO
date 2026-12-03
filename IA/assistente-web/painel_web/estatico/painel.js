// painel.js - conversa com o Claude: texto, anexos (colar/arrastar/escolher) e audio.
const $ = id => document.getElementById(id);
const conversa = $('conversa'), texto = $('texto'), previas = $('previas'), statusEl = $('status');
const agenteSelect = $('agente');
function temaAtual() {
  return document.documentElement.dataset.tema ||
    (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'escuro' : 'claro');
}
function atualizarBotaoTema() {
  const escuro = temaAtual() === 'escuro';
  $('alternar-tema').textContent = escuro ? 'Modo claro' : 'Modo escuro';
  $('alternar-tema').title = escuro ? 'Mudar para o tema claro' : 'Mudar para o tema escuro';
  $('alternar-tema').setAttribute('aria-label', escuro ? 'Ativar modo claro' : 'Ativar modo escuro');
}
try {
  const temaSalvo = localStorage.getItem('aio-tema');
  if (temaSalvo === 'claro' || temaSalvo === 'escuro') {
    document.documentElement.dataset.tema = temaSalvo;
  }
} catch (e) { console.warn('Nao foi possivel recuperar o tema salvo.', e); }
atualizarBotaoTema();
$('alternar-tema').onclick = () => {
  const novoTema = temaAtual() === 'escuro' ? 'claro' : 'escuro';
  document.documentElement.dataset.tema = novoTema;
  atualizarBotaoTema();
  try { localStorage.setItem('aio-tema', novoTema); }
  catch (e) { console.warn('Nao foi possivel salvar a preferencia de tema.', e); }
};
let agenteAtual = 'operacional';
let perfilAtual = 'admin';
let pendentes = [];          // arquivos a enviar
let fonte = null;            // EventSource da resposta em andamento
let viva = null;             // bolha da resposta em andamento
let limiteAtingido = false, enviando = false;
let gravador = null, pedacos = [], inicioGravacao = 0, relogio = null;

// ------------------------------------------------------------ markdown simples
function esc(s) { return s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function inline(s) {
  return s
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>')
    .replace(/\[([^\]]+)\]\((\/relatorios\/(?:frotas|financeiro|operacional|administrativo|claude-ia)\/[A-Za-z0-9_-]+\.html)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
}
function md(fonteTexto) {
  const blocos = [];
  let s = esc(fonteTexto || '').replace(/```\w*\n?([\s\S]*?)```/g, (_, c) => `\u0000${blocos.push(c) - 1}\u0000`);
  const linhas = s.split('\n'), out = [];
  let i = 0;
  const celulas = l => l.trim().replace(/^\||\|$/g, '').split('|').map(c => inline(c.trim()));
  while (i < linhas.length) {
    const l = linhas[i];
    if (/^\u0000\d+\u0000$/.test(l.trim())) { out.push(`<pre><code>${blocos[+l.trim().slice(1, -1)]}</code></pre>`); i++; continue; }
    if (/^#{1,6}\s/.test(l)) { out.push(`<h3>${inline(l.replace(/^#+\s/, ''))}</h3>`); i++; continue; }
    if (l.trim().startsWith('|') && /^\s*\|?[\s:|-]+\|?\s*$/.test(linhas[i + 1] || '')) {
      let t = '<table><tr>' + celulas(l).map(c => `<th>${c}</th>`).join('') + '</tr>';
      i += 2;
      while (i < linhas.length && linhas[i].trim().startsWith('|')) { t += '<tr>' + celulas(linhas[i]).map(c => `<td>${c}</td>`).join('') + '</tr>'; i++; }
      out.push(t + '</table>'); continue;
    }
    if (/^\s*([-*]|\d+[.)])\s+/.test(l)) {
      const ordenada = /^\s*\d/.test(l), itens = [];
      while (i < linhas.length && /^\s*([-*]|\d+[.)])\s+/.test(linhas[i])) { itens.push(`<li>${inline(linhas[i].replace(/^\s*([-*]|\d+[.)])\s+/, ''))}</li>`); i++; }
      out.push(ordenada ? `<ol>${itens.join('')}</ol>` : `<ul>${itens.join('')}</ul>`); continue;
    }
    if (!l.trim()) { i++; continue; }
    const par = [];
    while (i < linhas.length && linhas[i].trim() && !/^(#{1,6}\s|\s*([-*]|\d+[.)])\s+|\s*\||\u0000)/.test(linhas[i])) { par.push(inline(linhas[i])); i++; }
    if (par.length) out.push(`<p>${par.join('<br>')}</p>`); else { out.push(`<p>${inline(l)}</p>`); i++; }
  }
  return out.join('').replace(/\u0000(\d+)\u0000/g, (_, n) => `<code>${blocos[+n]}</code>`);
}

// ------------------------------------------------------------ util
async function api(caminho, opcoes = {}) {
  opcoes.headers = Object.assign({'X-Painel': '1'}, opcoes.headers || {});
  const r = await fetch(caminho, opcoes);
  if (r.status === 401) { location.href = '/login'; throw new Error('sessao'); }
  const dados = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(dados.erro || `Erro ${r.status}`);
  return dados;
}
function perto() { return conversa.scrollHeight - conversa.scrollTop - conversa.clientHeight < 120; }
function rolar(forcar) { if (forcar || perto()) conversa.scrollTop = conversa.scrollHeight; }
function aviso(msg) { statusEl.textContent = msg || ''; }
function erroAcessoRh(erro) {
  return erro.message === 'Erro 404'
    ? 'O servidor precisa ser reiniciado para carregar o acesso separado do RH. Feche o painel e abra novamente pelo INICIAR.bat.'
    : erro.message;
}
function el(tag, classe, html) { const e = document.createElement(tag); if (classe) e.className = classe; if (html != null) e.innerHTML = html; return e; }
function urlAgente(caminho) {
  return `${caminho}${caminho.includes('?') ? '&' : '?'}agente=${encodeURIComponent(agenteAtual)}`;
}
function atualizarUsoClaude(uso) {
  const bloqueado = uso.bloqueado;
  limiteAtingido = bloqueado;
  $('uso-claude').textContent = uso.habilitado
    ? `Claude hoje: ${uso.mensagens}/${uso.limite}`
    : `Trava desligada · ${uso.mensagens} hoje`;
  $('uso-claude').classList.toggle('bloqueado', bloqueado);
  $('trava-claude').textContent = uso.habilitado ? 'Destravar' : 'Ativar trava';
  $('trava-claude').title = uso.habilitado
    ? 'Desativar o limite diário de mensagens'
    : 'Reativar o limite diário de mensagens';
  $('enviar').disabled = bloqueado || enviando;
  $('texto').disabled = bloqueado;
  $('anexar').disabled = bloqueado;
  $('microfone').disabled = bloqueado;
  $('arquivo').disabled = bloqueado;
  if (bloqueado) {
    aviso(`Limite de ${uso.limite} mensagens hoje atingido. Use Destravar se precisar continuar.`);
  } else if (statusEl.textContent.startsWith('Limite de ')) {
    aviso('');
  }
}

// ------------------------------------------------------------ conversa
function anexosHtml(lista) {
  if (!lista || !lista.length) return '';
  return '<div class="anexos-msg">' + lista.map(a => {
    const url = '/anexos/' + a.split('/').map(encodeURIComponent).join('/');
    const nome = esc(a.split('/').pop().replace(/^\d{6}_[0-9a-f]{4}_/, ''));
    return /\.(png|jpe?g|gif|webp)$/i.test(a) ? `<a href="${url}" target="_blank"><img src="${url}" alt="${nome}"></a>`
                                               : `<a class="arquivo" href="${url}" target="_blank">📎 ${nome}</a>`;
  }).join('') + '</div>';
}
function bolha(m) {
  const b = el('div', 'msg ' + m.papel);
  let html = m.papel === 'usuario' ? anexosHtml(m.anexos) + (m.texto ? `<p>${esc(m.texto).replace(/\n/g, '<br>')}</p>` : '')
                                   : md(m.texto || '_(sem texto)_');
  if (m.acoes && m.acoes.length) html += `<details class="acoes"><summary>${m.acoes.length} ${m.acoes.length === 1 ? 'ação' : 'ações'}</summary><ul>${m.acoes.map(a => `<li>${esc(a)}</li>`).join('')}</ul></details>`;
  b.innerHTML = html + `<div class="hora">${esc(m.hora || '')}</div>`;
  botoesCompartilhamento(b);
  return b;
}
function botoesCompartilhamento(container) {
  if (perfilAtual !== 'admin') return;
  container.querySelectorAll('a[href^="/relatorios/"]').forEach(link => {
    if (link.nextElementSibling?.classList.contains('compartilhar-relatorio')) return;
    const botao = document.createElement('button');
    botao.type = 'button';
    botao.className = 'compartilhar-relatorio';
    botao.textContent = 'Compartilhar';
    botao.dataset.relatorio = link.getAttribute('href');
    link.insertAdjacentElement('afterend', botao);
  });
}
async function carregar() {
  const solicitado = agenteAtual;
  const dados = await api(urlAgente('/api/conversa'));
  if (solicitado !== agenteAtual) return;
  if (fonte) { fonte.close(); fonte = null; }
  conversa.innerHTML = '';
  if (!dados.mensagens.length && !dados.rodando) {
    const agenteSelecionado = agenteSelect.selectedOptions[0]?.textContent || 'o agente';
    conversa.appendChild(el('div', 'vazio', `<img class="boas-vindas-icone" src="/estatico/aio-cerebro.png" alt=""><span class="boas-vindas-etiqueta">AIO · ${esc(agenteSelecionado).toLocaleUpperCase('pt-BR')}</span><h2>Como posso ajudar você hoje?</h2><p>Converse, peça ajuda com uma tarefa ou ensine um processo. Este departamento mantém sua própria conversa e memória.</p><div class="sugestoes"><button type="button" data-sugestao="Me ajude a organizar minhas tarefas de hoje">Organizar minhas tarefas</button><button type="button" data-sugestao="Quero ensinar um processo deste departamento">Ensinar um processo</button><button type="button" data-sugestao="Me ajude a criar um relatório">Criar um relatório</button></div><span class="boas-vindas-dica">Escreva uma mensagem, envie um arquivo ou cole uma imagem.</span>`));
    conversa.querySelectorAll('[data-sugestao]').forEach(botao => {
      botao.addEventListener('click', () => {
        texto.value = botao.dataset.sugestao;
        ajustar();
        texto.focus();
      });
    });
  }
  dados.mensagens.forEach(m => conversa.appendChild(bolha(m)));
  mostrarPastaAtual(dados.pasta);
  const primeira = dados.mensagens.find(m => m.papel === 'usuario' && m.texto);
  resumoAtual = {
    titulo: dados.titulo ? dados.titulo : primeira ? primeira.texto.replace(/\s+/g, ' ').slice(0, 90) : 'Nova conversa',
    pasta: dados.pasta ? dados.pasta.id : null
  };
  if (resumoAtual.pasta) expandidas.add(resumoAtual.pasta);
  atualizarLateral().catch(e => console.warn('Nao foi possivel atualizar a barra lateral.', e));
  rolar(true);
  if (dados.rodando) acompanhar();
  else { ocupado(false); viva = null; }
  atualizarUsoClaude(dados.uso_claude);
}

// ------------------------------------------------------------ resposta ao vivo
function ocupado(sim) {
  $('enviar').hidden = sim; $('parar').hidden = !sim;
  if (!sim) aviso('');
}
function acompanhar() {
  ocupado(true);
  viva = el('div', 'msg claude');
  viva.appendChild(el('div', 'pensando', 'Trabalhando'));
  conversa.appendChild(viva);
  rolar(true);
  if (fonte) fonte.close();
  fonte = new EventSource(urlAgente('/api/eventos?desde=0'));
  fonte.onmessage = e => tratar(JSON.parse(e.data));
  fonte.onerror = () => aviso('Conexão instável, tentando de novo...');
}
function tratar(ev) {
  aviso('');
  const pensando = viva.querySelector('.pensando');
  if (ev.tipo === 'texto') {
    const t = el('div', 'parte', md(ev.texto));
    botoesCompartilhamento(t);
    viva.insertBefore(t, pensando);
  } else if (ev.tipo === 'ferramenta') {
    viva.insertBefore(el('div', 'chip', esc(ev.texto)), pensando);
  } else if (ev.tipo === 'modelo') {
    viva.insertBefore(el('div', 'chip', esc(ev.texto)), pensando);
  } else if (ev.tipo === 'erro') {
    viva.insertBefore(el('p', 'erro', esc(ev.texto)), pensando);
  } else if (ev.tipo === 'pergunta') {
    const c = el('div', 'pedido'); c.id = 'p-' + ev.id;
    const respostas = {};
    (ev.perguntas || []).forEach(q => {
      c.appendChild(el('strong', '', esc(q.question || '')));
      const botoes = el('div', 'botoes');
      (q.options || []).forEach(o => {
        const b = el('button', 'opcao', `${esc(o.label)}${o.description ? `<small>${esc(o.description)}</small>` : ''}`);
        b.onclick = () => {
          botoes.querySelectorAll('button').forEach(x => x.style.outline = '');
          b.style.outline = '2px solid var(--destaque)';
          respostas[q.question] = o.label;
          if (Object.keys(respostas).length === ev.perguntas.length) responder(ev.id, {respostas}, c);
        };
        botoes.appendChild(b);
      });
      const outra = el('button', 'opcao', 'Outra resposta (escrever)');
      outra.onclick = () => { const r = prompt(q.question); if (r) { respostas[q.question] = r; if (Object.keys(respostas).length === ev.perguntas.length) responder(ev.id, {respostas}, c); } };
      botoes.appendChild(outra);
      c.appendChild(botoes);
    });
    const cancelar = el('button', 'negar', 'Não responder'); cancelar.onclick = () => responder(ev.id, {permitir: false}, c);
    c.appendChild(cancelar);
    conversa.appendChild(c);
  } else if (ev.tipo === 'respondido') {
    const c = $('p-' + ev.id); if (c) c.classList.add('feito');
  } else if (ev.tipo === 'fim') {
    if (fonte) { fonte.close(); fonte = null; }
    carregar();
    return;
  }
  rolar();
}
async function responder(id, resposta, cartao) {
  cartao.classList.add('feito');
  try { await api('/api/responder', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(Object.assign({id, agente: agenteAtual}, resposta))}); }
  catch (e) { aviso(e.message); }
}

// ------------------------------------------------------------ envio
function mostrarPrevias() {
  previas.innerHTML = '';
  pendentes.forEach((f, i) => {
    const p = el('div', 'previa');
    if (f.type.startsWith('image/')) { const img = el('img'); img.src = URL.createObjectURL(f); p.appendChild(img); }
    p.appendChild(el('span', '', esc(f.name)));
    const x = el('button', '', '×'); x.title = 'Remover'; x.onclick = () => { pendentes.splice(i, 1); mostrarPrevias(); };
    p.appendChild(x);
    previas.appendChild(p);
  });
}
function adicionar(arquivos) {
  for (const f of arquivos) {
    if (!f) continue;
    const nome = f.name && f.name !== 'image.png' ? f.name : `print_${new Date().toISOString().slice(11, 19).replace(/:/g, '')}.png`;
    pendentes.push(f.name === nome ? f : new File([f], nome, {type: f.type}));
  }
  mostrarPrevias();
}
async function enviar() {
  if (enviando || limiteAtingido) return;
  const t = texto.value.trim();
  if (!t && !pendentes.length) return;
  const dados = new FormData();
  dados.append('agente', agenteAtual);
  dados.append('texto', t);
  dados.append('ensinar', $('ensinar').checked ? '1' : '0');
  pendentes.forEach(f => dados.append('arquivos', f, f.name));
  enviando = true;
  $('enviar').disabled = true;
  aviso(pendentes.length ? 'Enviando anexos...' : '');
  try {
    await api('/api/mensagem', {method: 'POST', body: dados});
    texto.value = ''; pendentes = []; mostrarPrevias(); ajustar();
    await carregar();
  } catch (e) {
    aviso(e.message);
    if (e.message.includes('Limite diario')) {
      try {
        const uso = await api(urlAgente('/api/conversa'));
        atualizarUsoClaude(uso.uso_claude);
      } catch (atualizacao) { aviso(atualizacao.message); }
    }
  } finally {
    enviando = false;
    $('enviar').disabled = limiteAtingido;
  }
}

// ------------------------------------------------------------ audio
async function microfone() {
  if (gravador) { gravador.stop(); return; }
  if (!window.isSecureContext || !navigator.mediaDevices) {
    aviso('Microfone só funciona em https ou no próprio PC (localhost). Use o link de internet ou anexe um arquivo de áudio.');
    return;
  }
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({audio: true}); }
  catch (e) {
    aviso(e.name === 'NotFoundError' || e.name === 'OverconstrainedError'
      ? 'Nenhum microfone encontrado neste aparelho. Conecte um fone com microfone, use o celular (opção 6) ou anexe um arquivo de áudio pelo 📎.'
      : e.name === 'NotReadableError'
        ? 'O microfone está em uso por outro programa (Teams, WhatsApp...). Feche-o e tente de novo.'
        : 'Microfone bloqueado: clique no ícone à esquerda do endereço, em Microfone escolha Permitir e recarregue a página.');
    return;
  }
  const tipo = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg'].find(t => MediaRecorder.isTypeSupported(t)) || '';
  gravador = new MediaRecorder(stream, tipo ? {mimeType: tipo} : undefined);
  pedacos = [];
  gravador.ondataavailable = e => e.data.size && pedacos.push(e.data);
  gravador.onstop = async () => {
    stream.getTracks().forEach(t => t.stop());
    clearInterval(relogio);
    $('microfone').classList.remove('gravando');
    const mime = gravador.mimeType || 'audio/webm';
    gravador = null;
    const ext = mime.includes('mp4') ? 'm4a' : mime.includes('ogg') ? 'ogg' : 'webm';
    const dados = new FormData();
    dados.append('audio', new Blob(pedacos, {type: mime}), `audio.${ext}`);
    aviso('Transcrevendo áudio... (a primeira vez demora mais)');
    try {
      const r = await api('/api/transcrever', {method: 'POST', body: dados});
      texto.value = (texto.value ? texto.value + ' ' : '') + r.texto;
      ajustar(); texto.focus();
      aviso('Áudio transcrito. Confira o texto e envie.');
    } catch (e) { aviso(e.message); }
  };
  gravador.start();
  inicioGravacao = Date.now();
  $('microfone').classList.add('gravando');
  relogio = setInterval(() => aviso(`Gravando ${Math.round((Date.now() - inicioGravacao) / 1000)}s - toque no microfone para parar`), 500);
}

// ------------------------------------------------------------ eventos da tela
function ajustar() { texto.style.height = 'auto'; texto.style.height = Math.min(texto.scrollHeight, 180) + 'px'; }
texto.addEventListener('input', ajustar);
texto.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !matchMedia('(pointer: coarse)').matches) { e.preventDefault(); enviar(); } });
texto.addEventListener('paste', e => {
  const arquivos = [...(e.clipboardData?.items || [])].filter(i => i.kind === 'file').map(i => i.getAsFile());
  if (arquivos.length) { e.preventDefault(); adicionar(arquivos); }
});
$('anexar').onclick = () => $('arquivo').click();
$('arquivo').onchange = e => { adicionar(e.target.files); e.target.value = ''; };
$('enviar').onclick = enviar;
$('parar').onclick = () => api('/api/parar', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({agente: agenteAtual})
}).catch(e => aviso(e.message));
$('agente').onchange = async () => {
  if ($('modal-mini-agentes').open) $('modal-mini-agentes').close();
  if ($('modal-pastas').open) $('modal-pastas').close();
  pastaAberta = 'historico';
  expandidas.clear();
  agenteAtual = agenteSelect.value;
  $('agente-descricao').textContent = agenteSelect.selectedOptions[0]?.dataset.descricao || 'Seu assistente especializado';
  try { localStorage.setItem('agente-departamento', agenteAtual); }
  catch (e) { console.warn('Nao foi possivel salvar o departamento selecionado.', e); }
  pendentes = [];
  mostrarPrevias();
  $('ensinar').checked = false;
  try { await carregar(); } catch (e) { aviso(e.message); }
};
$('microfone').onclick = microfone;
$('compartilhamentos').onclick = abrirCompartilhamentos;
$('fechar-compartilhamentos').onclick = () => $('modal-compartilhamentos').close();
conversa.addEventListener('click', async e => {
  const botao = e.target.closest('.compartilhar-relatorio');
  if (!botao) return;
  const relatorio = botao.dataset.relatorio.match(
    /^\/relatorios\/(frotas|financeiro|operacional|administrativo|claude-ia)\/([A-Za-z0-9_-]+\.html)$/
  );
  if (!relatorio) { aviso('O endereço deste relatório não é válido para compartilhamento.'); return; }
  if (!confirm('Este link será público: qualquer pessoa que o receber poderá ver o relatório. Ele permanecerá ativo até ser revogado. Para acesso pela internet, deixe a opção 6 ou 7 ativa. Continuar?')) return;
  botao.disabled = true;
  try {
    const compartilhamento = await api('/api/compartilhamentos', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({agente: relatorio[1], nome: relatorio[2]})
    });
    const hostname = new URL(compartilhamento.url).hostname;
    const enderecoLocal = hostname === 'localhost' || hostname === '[::1]' ||
      /^(127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(hostname);
    const dicaTunel = enderecoLocal
      ? ' Para acesso fora da rede local, inicie a opção 6 ou 7.'
      : '';
    try {
      await navigator.clipboard.writeText(compartilhamento.url);
      aviso(`Link público copiado.${dicaTunel} Você pode revogá-lo em “Links públicos”.`);
    } catch (e) {
      window.prompt('Copie o link público do relatório:', compartilhamento.url);
      aviso(`Link criado.${dicaTunel} Você pode revogá-lo em “Links públicos”.`);
    }
  } catch (e) { aviso(e.message); }
  finally { botao.disabled = false; }
});
async function abrirCompartilhamentos() {
  const lista = $('lista-compartilhamentos');
  lista.replaceChildren(el('p', '', 'Carregando links...'));
  $('modal-compartilhamentos').showModal();
  try {
    const dados = await api('/api/compartilhamentos');
    lista.replaceChildren();
    if (!dados.compartilhamentos.length) {
      lista.appendChild(el('p', '', 'Ainda não há relatórios compartilhados.'));
      return;
    }
    dados.compartilhamentos.forEach(compartilhamento => {
      const item = el('div', 'item-compartilhamento');
      const info = document.createElement('div');
      const nome = document.createElement('strong');
      nome.textContent = `${compartilhamento.agente} · ${compartilhamento.nome}`;
      const link = document.createElement('a');
      link.href = compartilhamento.url;
      link.target = '_blank';
      link.rel = 'noopener';
      link.textContent = compartilhamento.url;
      const criado = document.createElement('small');
      criado.textContent = `Criado em ${compartilhamento.criado || 'data desconhecida'}`;
      info.append(nome, document.createElement('br'), link, document.createElement('br'), criado);
      const revogar = el('button', 'botao-revogar', 'Revogar');
      revogar.type = 'button';
      revogar.onclick = async () => {
        if (!confirm(`Revogar o link público de "${compartilhamento.nome}"?`)) return;
        revogar.disabled = true;
        try {
          await api('/api/compartilhamentos', {
            method: 'DELETE',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({token: compartilhamento.token})
          });
          item.remove();
          if (!lista.querySelector('.item-compartilhamento')) {
            lista.appendChild(el('p', '', 'Ainda não há relatórios compartilhados.'));
          }
        } catch (e) {
          aviso(e.message);
          revogar.disabled = false;
        }
      };
      item.append(info, revogar);
      lista.appendChild(item);
    });
  } catch (e) {
    lista.replaceChildren(el('p', 'erro', e.message));
  }
}
$('trava-claude').onclick = async () => {
  try {
    const atual = await api('/api/limite');
    const habilitado = !atual.habilitado;
    const confirmacao = habilitado
      ? 'Reativar o limite diário de mensagens?'
      : 'Destravar o limite diário? O painel poderá enviar mensagens sem esse teto e consumir mais créditos.';
    if (!confirm(confirmacao)) return;
    const uso = await api('/api/limite', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({habilitado})
    });
    atualizarUsoClaude(uso);
  } catch (e) { aviso(e.message); }
};
$('conhecimentos').onclick = async () => {
  try {
    const dados = await api(urlAgente('/api/conhecimentos'));
    const editor = $('texto-conhecimentos');
    editor.value = dados.conteudo;
    editor.dataset.original = dados.conteudo;
    $('status-conhecimentos').textContent = '';
    $('modal-conhecimentos').showModal();
  } catch (e) { aviso(e.message); }
};
$('acesso-rh').onclick = async () => {
  try {
    const acesso = await api('/api/acesso-rh');
    $('usuario-rh').value = acesso.usuario || '';
    $('senha-rh').value = '';
    $('repetir-senha-rh').value = '';
    $('status-acesso-rh').textContent = acesso.configurado
      ? 'Acesso configurado. Preencha uma nova senha para atualizar.'
      : 'Ainda não há um login separado configurado para RH.';
    $('modal-acesso-rh').showModal();
  } catch (e) { aviso(erroAcessoRh(e)); }
};
async function verificarContaClaudeRh(abrir = false) {
  if (abrir) {
    $('status-login-claude-rh').textContent = '';
    $('modal-claude-rh').showModal();
  }
  try {
    const status = await api('/api/claude-rh');
    $('status-claude-rh').textContent = status.conectado
      ? `Conectado à conta ${status.email_conectado}.`
      : status.email_conectado
        ? `Conectada outra conta (${status.email_conectado}). Conecte a conta correta do RH.`
        : status.instalado
          ? `A conta ${status.email_esperado} ainda não foi conectada neste computador.`
          : 'Claude Code não está instalado neste computador.';
  } catch (e) { $('status-claude-rh').textContent = erroAcessoRh(e); }
}
$('conta-claude-rh').onclick = () => verificarContaClaudeRh(true);
$('fechar-claude-rh').onclick = () => $('modal-claude-rh').close();
$('verificar-claude-rh').onclick = () => verificarContaClaudeRh();
$('login-claude-rh').onclick = async () => {
  const botao = $('login-claude-rh');
  botao.disabled = true;
  $('status-login-claude-rh').textContent = 'Abrindo o login oficial no computador do painel...';
  try {
    const resultado = await api('/api/claude-rh/login', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: '{}'
    });
    $('status-login-claude-rh').textContent = resultado.conectado
      ? 'A conta Claude do RH já está conectada.'
      : resultado.iniciado
        ? 'Janela de login aberta neste computador. Conclua o acesso e clique em “Verificar conexão”.'
        : 'A janela de login já está aberta. Conclua o acesso e depois verifique a conexão.';
  } catch (e) { $('status-login-claude-rh').textContent = erroAcessoRh(e); }
  finally { botao.disabled = false; }
};
$('fechar-acesso-rh').onclick = () => $('modal-acesso-rh').close();
$('salvar-acesso-rh').onclick = async () => {
  const botao = $('salvar-acesso-rh');
  botao.disabled = true;
  $('status-acesso-rh').textContent = 'Salvando acesso...';
  try {
    const dados = await api('/api/acesso-rh', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        usuario: $('usuario-rh').value,
        senha: $('senha-rh').value,
        repetir: $('repetir-senha-rh').value
      })
    });
    $('senha-rh').value = '';
    $('repetir-senha-rh').value = '';
    $('status-acesso-rh').textContent = `Acesso RH configurado para "${dados.usuario}". A senha fica protegida no cofre do Windows.`;
  } catch (e) { $('status-acesso-rh').textContent = erroAcessoRh(e); }
  finally { botao.disabled = false; }
};
$('fechar-conhecimentos').onclick = () => {
  const editor = $('texto-conhecimentos');
  if (editor.value !== editor.dataset.original && !confirm('Descartar as alteracoes nao salvas?')) return;
  $('modal-conhecimentos').close();
};
$('salvar-conhecimentos').onclick = async () => {
  const botao = $('salvar-conhecimentos');
  botao.disabled = true;
  $('status-conhecimentos').textContent = 'Salvando...';
  try {
    const conteudo = $('texto-conhecimentos').value;
    const dados = await api('/api/conhecimentos', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({conteudo, agente: agenteAtual})
    });
    $('texto-conhecimentos').dataset.original = conteudo;
    $('status-conhecimentos').textContent = `${dados.caracteres} caracteres salvos neste computador.`;
  } catch (e) { $('status-conhecimentos').textContent = e.message; }
  finally { botao.disabled = false; }
};
function novoMiniAgente() {
  $('form-mini-agente').reset();
  $('mini-agente-id').value = '';
  $('mini-agente-titulo').textContent = 'Novo mini-agente';
  $('status-mini-agentes').textContent = '';
  $('salvar-mini-agente').textContent = 'Salvar';
  $('mini-agente-nome').focus();
}
async function carregarMiniAgentes() {
  const dados = await api(urlAgente('/api/mini-agentes'));
  const lista = $('lista-mini-agentes');
  lista.innerHTML = '';
  dados.mini_agentes.forEach(item => {
    const cartao = el('article', 'item-mini-agente');
    const acoes = item.padrao
      ? '<span class="item-mini-agente-padrao">PADRÃO</span>'
      : `<div class="item-mini-agente-acoes"><button type="button" data-acao="editar">Editar</button><button type="button" data-acao="remover">Excluir</button></div>`;
    cartao.innerHTML = `<div class="item-mini-agente-cabecalho"><strong>${esc(item.nome)}</strong>${acoes}</div><small>${esc(item.descricao)}</small>`;
    if (!item.padrao) {
      cartao.querySelector('[data-acao="editar"]').onclick = () => {
        $('mini-agente-id').value = item.id;
        $('mini-agente-nome').value = item.nome;
        $('mini-agente-descricao').value = item.descricao;
        $('mini-agente-prompt').value = item.prompt;
        $('mini-agente-titulo').textContent = 'Editar mini-agente';
        $('status-mini-agentes').textContent = '';
        $('salvar-mini-agente').textContent = 'Salvar alterações';
        $('mini-agente-nome').focus();
      };
      cartao.querySelector('[data-acao="remover"]').onclick = async () => {
        if (!confirm(`Excluir o mini-agente "${item.nome}"?`)) return;
        try {
          await api(urlAgente('/api/mini-agentes'), {
            method: 'DELETE',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({id: item.id})
          });
          novoMiniAgente();
          await carregarMiniAgentes();
        } catch (e) { $('status-mini-agentes').textContent = e.message; }
      };
    }
    lista.appendChild(cartao);
  });
  $('novo-mini-agente').disabled = dados.personalizados >= dados.limite;
  $('novo-mini-agente').title = $('novo-mini-agente').disabled
    ? `Limite de ${dados.limite} mini-agentes personalizados atingido`
    : '';
  $('status-mini-agentes').textContent =
    `${dados.personalizados}/${dados.limite} personalizados · ${dados.modelo.toUpperCase()} · até ${dados.turnos_maximos} turnos`;
  return dados;
}
$('mini-agentes').onclick = async () => {
  novoMiniAgente();
  $('modal-mini-agentes').showModal();
  try { await carregarMiniAgentes(); }
  catch (e) { $('status-mini-agentes').textContent = e.message; }
};
$('fechar-mini-agentes').onclick = () => $('modal-mini-agentes').close();
$('novo-mini-agente').onclick = novoMiniAgente;
$('form-mini-agente').onsubmit = async e => {
  e.preventDefault();
  const botao = $('salvar-mini-agente');
  botao.disabled = true;
  $('status-mini-agentes').textContent = 'Salvando...';
  const dados = {
    nome: $('mini-agente-nome').value,
    descricao: $('mini-agente-descricao').value,
    prompt: $('mini-agente-prompt').value
  };
  if ($('mini-agente-id').value) dados.id = $('mini-agente-id').value;
  try {
    await api(urlAgente('/api/mini-agentes'), {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(dados)
    });
    novoMiniAgente();
    await carregarMiniAgentes();
    $('status-mini-agentes').textContent = 'Mini-agente salvo. A AIO poderá usá-lo automaticamente quando a tarefa combinar.';
  } catch (erro) { $('status-mini-agentes').textContent = erro.message; }
  finally { botao.disabled = false; }
};
// Fecha o menu "Mais" ao escolher uma opcao ou clicar fora.
const menuMais = document.querySelector('.menu-mais');
menuMais.querySelectorAll('.menu-mais-lista button').forEach(b => b.addEventListener('click', () => { menuMais.open = false; }));
document.addEventListener('click', e => { if (!menuMais.contains(e.target)) menuMais.open = false; });
// ------------------------------------------------------------ pastas
let pastaAberta = 'historico', pastasCache = [];
function mostrarPastaAtual(pasta) {
  const chip = $('pasta-atual');
  chip.hidden = !pasta;
  chip.textContent = pasta ? `📁 ${pasta.nome}` : '';
  chip.dataset.pasta = pasta ? pasta.id : '';
}
function apiPastas(caminho, metodo, corpo) {
  return api(caminho, {
    method: metodo,
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(Object.assign({agente: agenteAtual}, corpo))
  });
}
function tamanho(bytes) {
  return bytes < 1024 ? `${bytes} B` : bytes < 1048576 ? `${Math.round(bytes / 1024)} KB` : `${(bytes / 1048576).toFixed(1)} MB`;
}
async function carregarPastas() {
  const dados = await api(urlAgente('/api/pastas'));
  pastasCache = dados.pastas;
  if (pastaAberta !== 'historico' && !pastasCache.some(p => p.id === pastaAberta)) pastaAberta = 'historico';
  const lista = $('lista-pastas');
  lista.replaceChildren();
  const itens = [{id: 'historico', nome: 'Sem pasta', conversas: dados.sem_pasta, arquivos: null}].concat(pastasCache);
  itens.forEach(p => {
    const cartao = el('article', 'item-mini-agente item-pasta' + (p.id === pastaAberta ? ' ativa' : ''));
    const contagem = `${p.conversas} ${p.conversas === 1 ? 'conversa' : 'conversas'}` +
      (p.arquivos == null ? '' : ` · ${p.arquivos} ${p.arquivos === 1 ? 'arquivo' : 'arquivos'}`);
    cartao.innerHTML = `<strong>${p.id === 'historico' ? '🗂' : '📁'} ${esc(p.nome)}</strong><small>${contagem}</small>`;
    cartao.onclick = () => { pastaAberta = p.id; carregarPastas().catch(e => aviso(e.message)); };
    lista.appendChild(cartao);
  });
  await mostrarPasta();
  atualizarLateral().catch(e => console.warn('Nao foi possivel atualizar a barra lateral.', e));
}

// ------------------------------------------------------------ barra lateral (pastas e conversas)
const expandidas = new Set();
let resumoAtual = null, pedidoLateral = 0;
const ICONE_PASTA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9h16M6 5h12M5 9l1 10h12l1-10"/></svg>';
const ICONE_CONVERSA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11.5a8 8 0 0 1-11.6 7.1L4 20l1.4-4.1A8 8 0 1 1 20 11.5Z"/></svg>';
const ICONE_MAIS = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M12 6v12M6 12h12"/></svg>';
function itemLateral(icone, texto, classe, titulo) {
  const b = el('button', 'lateral-item ' + (classe || ''), `${icone}<span>${esc(texto)}</span>`);
  b.type = 'button';
  b.title = titulo || texto;
  return b;
}
function fecharLateral() { document.querySelector('.app').classList.remove('lateral-aberta'); }
async function acaoLateral(acao) {
  try { await acao(); fecharLateral(); await carregar(); }
  catch (e) { aviso(e.message); }
}
// Pergunta o novo nome e renomeia. conversa = 'atual' ou o arquivo de uma conversa guardada.
async function renomearConversa(conversa, origem, tituloAtual) {
  const titulo = prompt('Novo nome da conversa:', tituloAtual);
  if (!titulo || !titulo.trim() || titulo.trim() === tituloAtual) return;
  try {
    await apiPastas('/api/pastas/conversa', 'POST', {acao: 'renomear', conversa, origem, titulo});
    if (conversa === 'atual') resumoAtual.titulo = titulo.trim();
    await atualizarLateral();
  } catch (e) { aviso(e.message); }
}
function comRenomear(item, conversa, origem, titulo) {
  const linha = el('div', 'lateral-linha');
  const lapis = el('button', 'lateral-mais', '✎');
  lapis.type = 'button';
  lapis.title = 'Renomear conversa';
  lapis.setAttribute('aria-label', `Renomear a conversa ${titulo}`);
  lapis.onclick = () => renomearConversa(conversa, origem, titulo);
  linha.append(item, lapis);
  return linha;
}
function conversaLateral(c, origem) {
  const b = itemLateral(ICONE_CONVERSA, c.titulo, '', `${c.titulo} · ${c.data}`);
  b.onclick = () => acaoLateral(() => apiPastas('/api/pastas/conversa', 'POST', {acao: 'abrir', conversa: c.nome, origem}));
  return comRenomear(b, c.nome, origem, c.titulo);
}
function conversaAtualLateral() {
  const b = itemLateral(ICONE_CONVERSA, resumoAtual.titulo, 'ativa', 'Conversa aberta agora');
  b.onclick = fecharLateral;
  return comRenomear(b, 'atual', null, resumoAtual.titulo);
}
async function atualizarLateral() {
  const pedido = ++pedidoLateral;
  const [dados, soltas] = await Promise.all([
    api(urlAgente('/api/pastas')),
    api(urlAgente('/api/pastas/conteudo?pasta=historico'))
  ]);
  const conteudos = {};
  await Promise.all(dados.pastas.filter(p => expandidas.has(p.id)).map(async p => {
    conteudos[p.id] = await api(urlAgente(`/api/pastas/conteudo?pasta=${p.id}`));
  }));
  if (pedido !== pedidoLateral) return;

  const listaPastas = $('lateral-pastas');
  listaPastas.replaceChildren();
  if (!dados.pastas.length) listaPastas.appendChild(el('small', 'lateral-vazio', 'Nenhuma pasta ainda.'));
  dados.pastas.forEach(p => {
    const aberta = expandidas.has(p.id);
    const linha = el('div', 'lateral-linha');
    const item = itemLateral(ICONE_PASTA, p.nome, '', `${p.nome} · ${p.conversas} conversas · ${p.arquivos} arquivos`);
    item.setAttribute('aria-expanded', aberta);
    item.onclick = () => {
      if (aberta) expandidas.delete(p.id); else expandidas.add(p.id);
      atualizarLateral().catch(e => aviso(e.message));
    };
    const opcoes = el('button', 'lateral-mais', '⋯');
    opcoes.type = 'button';
    opcoes.title = 'Arquivos, renomear e excluir';
    opcoes.setAttribute('aria-label', `Opções da pasta ${p.nome}`);
    opcoes.onclick = () => { fecharLateral(); pastaAberta = p.id; $('pastas').click(); };
    linha.append(item, opcoes);
    listaPastas.appendChild(linha);
    if (!aberta) return;
    const sub = el('div', 'lateral-sub');
    if (resumoAtual && resumoAtual.pasta === p.id) sub.appendChild(conversaAtualLateral());
    const nova = itemLateral(ICONE_MAIS, 'Nova conversa nesta pasta', 'discreto');
    nova.onclick = () => acaoLateral(() => apiPastas('/api/nova', 'POST', {pasta: p.id}));
    sub.appendChild(nova);
    conteudos[p.id].conversas.forEach(c => sub.appendChild(conversaLateral(c, p.id)));
    listaPastas.appendChild(sub);
  });

  const listaConversas = $('lateral-conversas');
  listaConversas.replaceChildren();
  if (resumoAtual && !resumoAtual.pasta) listaConversas.appendChild(conversaAtualLateral());
  soltas.conversas.forEach(c => listaConversas.appendChild(conversaLateral(c, 'historico')));
}
$('lateral-nova-conversa').onclick = () => { fecharLateral(); $('nova').click(); };
$('lateral-nova-pasta').onclick = async () => {
  const nome = prompt('Nome da nova pasta:');
  if (!nome || !nome.trim()) return;
  try {
    const dados = await apiPastas('/api/pastas', 'POST', {nome});
    expandidas.add(dados.id);
    await atualizarLateral();
  } catch (e) { aviso(e.message); }
};
document.querySelectorAll('.lateral-titulo').forEach(titulo => {
  titulo.onclick = () => {
    const aberto = titulo.getAttribute('aria-expanded') !== 'false';
    titulo.setAttribute('aria-expanded', !aberto);
    $(titulo.dataset.secao).hidden = aberto;
  };
});
$('abrir-lateral').onclick = () => document.querySelector('.app').classList.add('lateral-aberta');
$('lateral-fundo').onclick = fecharLateral;
async function mostrarPasta() {
  const detalhe = $('detalhe-pasta');
  const dados = await api(urlAgente(`/api/pastas/conteudo?pasta=${encodeURIComponent(pastaAberta)}`));
  const ehPasta = dados.id !== 'historico';
  detalhe.replaceChildren(el('h3', '', `${ehPasta ? '📁' : '🗂'} ${esc(dados.nome)}`));
  const executar = async (acao, sucesso) => {
    $('status-pastas').textContent = '';
    try {
      await acao();
      if (sucesso) $('status-pastas').textContent = sucesso;
      await carregarPastas();
    } catch (e) { $('status-pastas').textContent = e.message; }
  };
  if (ehPasta) {
    const acoes = el('div', 'detalhe-pasta-acoes');
    const botao = (texto, acao) => { const b = el('button', '', texto); b.type = 'button'; b.onclick = acao; acoes.appendChild(b); };
    botao('Nova conversa aqui', () => executar(async () => {
      await apiPastas('/api/nova', 'POST', {pasta: dados.id});
      $('modal-pastas').close();
      await carregar();
    }));
    botao('Guardar conversa atual aqui', () => executar(async () => {
      await apiPastas('/api/pastas/conversa', 'POST', {acao: 'atual', destino: dados.id});
      await carregar();
    }, `Conversa atual guardada em "${dados.nome}".`));
    botao('Adicionar arquivos', () => $('arquivo-pasta').click());
    botao('Renomear', () => {
      const nome = prompt('Novo nome da pasta:', dados.nome);
      if (nome && nome.trim() !== dados.nome) executar(() => apiPastas('/api/pastas', 'PATCH', {id: dados.id, nome}));
    });
    botao('Excluir pasta', () => {
      if (!confirm(`Excluir a pasta "${dados.nome}"? As conversas voltam para "Sem pasta" e os arquivos da pasta serão apagados.`)) return;
      executar(async () => {
        await apiPastas('/api/pastas', 'DELETE', {id: dados.id});
        pastaAberta = 'historico';
        await carregar();
      });
    });
    detalhe.appendChild(acoes);
  }

  detalhe.appendChild(el('strong', '', 'Conversas'));
  if (!dados.conversas.length) detalhe.appendChild(el('small', '', ehPasta ? 'Nenhuma conversa nesta pasta ainda.' : 'Nenhuma conversa arquivada sem pasta.'));
  dados.conversas.forEach(c => {
    const item = el('div', 'item-conversa');
    item.innerHTML = `<strong title="${esc(c.titulo)}">${esc(c.titulo)}</strong><div></div><small>${esc(c.data)} · ${c.mensagens} mensagens</small>`;
    const botoes = item.querySelector('div');
    const abrir = el('button', '', 'Abrir'); abrir.type = 'button';
    abrir.onclick = () => {
      if (!confirm('Abrir esta conversa? A conversa atual será guardada (na pasta dela, se tiver).')) return;
      executar(async () => {
        await apiPastas('/api/pastas/conversa', 'POST', {acao: 'abrir', conversa: c.nome, origem: dados.id});
        $('modal-pastas').close();
        await carregar();
      });
    };
    const mover = el('select');
    mover.setAttribute('aria-label', 'Mover conversa para outra pasta');
    mover.appendChild(new Option('Mover para…', ''));
    if (ehPasta) mover.appendChild(new Option('Sem pasta', 'historico'));
    pastasCache.filter(p => p.id !== dados.id).forEach(p => mover.appendChild(new Option(p.nome, p.id)));
    mover.onchange = () => {
      if (mover.value) executar(() => apiPastas('/api/pastas/conversa', 'POST', {acao: 'mover', conversa: c.nome, origem: dados.id, destino: mover.value}));
    };
    const renomear = el('button', '', 'Renomear'); renomear.type = 'button';
    renomear.onclick = () => {
      const titulo = prompt('Novo nome da conversa:', c.titulo);
      if (titulo && titulo.trim() && titulo.trim() !== c.titulo) {
        executar(() => apiPastas('/api/pastas/conversa', 'POST', {acao: 'renomear', conversa: c.nome, origem: dados.id, titulo}));
      }
    };
    botoes.append(abrir, renomear, mover);
    detalhe.appendChild(item);
  });

  if (!ehPasta) return;
  detalhe.appendChild(el('strong', '', 'Arquivos'));
  if (!dados.arquivos.length) detalhe.appendChild(el('small', '', 'Nenhum arquivo. Use “Adicionar arquivos” para guardar documentos, prints e planilhas.'));
  dados.arquivos.forEach(a => {
    const item = el('div', 'item-conversa');
    const url = `/pastas/${encodeURIComponent(agenteAtual)}/${dados.id}/${encodeURIComponent(a.nome)}`;
    item.innerHTML = `<a href="${url}" target="_blank" rel="noopener">📎 ${esc(a.nome)}</a><div></div><small>${tamanho(a.tamanho)}</small>`;
    const excluir = el('button', '', 'Excluir'); excluir.type = 'button';
    excluir.onclick = () => {
      if (confirm(`Excluir o arquivo "${a.nome}" da pasta?`)) executar(() => apiPastas('/api/pastas/arquivos', 'DELETE', {pasta: dados.id, nome: a.nome}));
    };
    item.querySelector('div').appendChild(excluir);
    detalhe.appendChild(item);
  });
}
$('pastas').onclick = async () => {
  $('status-pastas').textContent = '';
  $('modal-pastas').showModal();
  try { await carregarPastas(); }
  catch (e) { $('status-pastas').textContent = e.message; }
};
$('importar-conversas').onclick = () => {
  $('status-importar-claude').textContent = '';
  $('downloads-manifesto').hidden = true;
  $('links-manifesto').replaceChildren();
  $('modal-importar-claude').showModal();
};
$('fechar-importar-claude').onclick = () => $('modal-importar-claude').close();
$('escolher-manifesto-claude').onclick = () => $('arquivo-manifesto-claude').click();
$('escolher-zips-claude').onclick = () => $('arquivos-zips-claude').click();
function linksDownloadsManifesto(manifesto) {
  if (!manifesto || manifesto.version !== '1.0' ||
      !Array.isArray(manifesto.data_files) || manifesto.total_files !== manifesto.data_files.length ||
      manifesto.data_files.length < 1 || manifesto.data_files.length > 10) {
    throw new Error('O manifesto não tem o formato esperado; solicite uma nova exportação do Claude.');
  }
  return manifesto.data_files.map(parte => {
    if (!parte || typeof parte.filename !== 'string' ||
        !/^[a-z][a-z0-9_-]*-\d{3}\.zip$/i.test(parte.filename) ||
        typeof parte.export_url !== 'string') {
      throw new Error('O manifesto contém uma parte inválida.');
    }
    const url = new URL(parte.export_url);
    if (url.protocol !== 'https:' || url.hostname !== 'claude.ai' ||
        !/^\/export\/[0-9a-f-]{36}\/download\/[0-9a-f]{32}$/i.test(url.pathname) ||
        url.username || url.password || url.search || url.hash) {
      throw new Error('O manifesto contém um link de download inválido.');
    }
    return {nome: parte.filename, url: url.href};
  });
}
$('arquivo-manifesto-claude').onchange = async e => {
  const manifesto = e.target.files[0];
  e.target.value = '';
  if (!manifesto) return;
  const downloads = $('downloads-manifesto');
  const links = $('links-manifesto');
  downloads.hidden = true;
  links.replaceChildren();
  $('status-importar-claude').textContent = 'Lendo o manifesto sem abrir os links...';
  try {
    const partes = linksDownloadsManifesto(JSON.parse(await manifesto.text()));
    partes.forEach(parte => {
      const link = document.createElement('a');
      link.href = parte.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = `Baixar ${parte.nome}`;
      links.appendChild(link);
    });
    downloads.hidden = false;
    $('status-importar-claude').textContent =
      `Manifesto reconhecido: ${partes.length} arquivos. Baixe cada ZIP e depois selecione todos juntos.`;
  } catch (erro) {
    $('status-importar-claude').textContent = erro.message;
  }
};
$('arquivos-zips-claude').onchange = async e => {
  const arquivos = [...e.target.files];
  e.target.value = '';
  if (!arquivos.length) return;
  const formulario = new FormData();
  arquivos.forEach(arquivo => formulario.append('arquivo', arquivo, arquivo.name));
  const botao = $('escolher-zips-claude');
  botao.disabled = true;
  $('status-importar-claude').textContent = 'Importando projetos e conversas...';
  try {
    const resultado = await api('/api/importar-claude', {method: 'POST', body: formulario});
    const resumo = resultado.resumo;
    const departamentos = Object.entries(resumo.departamentos)
      .filter(([, dados]) => dados.conversas || dados.pastas || dados.documentos)
      .map(([id, dados]) => {
        const nome = [...agenteSelect.options].find(opcao => opcao.value === id)?.textContent || id;
        return `${nome}: ${dados.conversas} conversas`;
      });
    const distribuicao = departamentos.length ? ` ${departamentos.join('; ')}.` : '';
    $('status-importar-claude').textContent =
      `Concluído: ${resumo.conversas} conversas, ${resumo.pastas} pastas e ${resumo.documentos} documentos. ` +
      `${resumo.puladas - (resumo.vazias || 0)} já estavam importadas.${distribuicao}` +
      (resumo.vazias ? ` Atenção: ${resumo.vazias} conversas vieram sem título e sem texto no próprio export do Claude e não puderam ser importadas; peça uma nova exportação no claude.ai.` : '');
    await atualizarLateral();
  } catch (erro) {
    $('status-importar-claude').textContent = erro.message;
  } finally {
    botao.disabled = false;
  }
};
$('pasta-atual').onclick = () => {
  pastaAberta = $('pasta-atual').dataset.pasta || 'historico';
  $('pastas').click();
};
$('fechar-pastas').onclick = () => $('modal-pastas').close();
$('form-nova-pasta').onsubmit = async e => {
  e.preventDefault();
  try {
    const dados = await apiPastas('/api/pastas', 'POST', {nome: $('nome-nova-pasta').value});
    $('nome-nova-pasta').value = '';
    pastaAberta = dados.id;
    $('status-pastas').textContent = 'Pasta criada.';
    await carregarPastas();
  } catch (erro) { $('status-pastas').textContent = erro.message; }
};
$('arquivo-pasta').onchange = async e => {
  const arquivos = [...e.target.files];
  e.target.value = '';
  if (!arquivos.length || pastaAberta === 'historico') return;
  const dados = new FormData();
  dados.append('agente', agenteAtual);
  dados.append('pasta', pastaAberta);
  arquivos.forEach(f => dados.append('arquivos', f, f.name));
  $('status-pastas').textContent = 'Enviando arquivos...';
  try {
    await api('/api/pastas/arquivos', {method: 'POST', body: dados});
    $('status-pastas').textContent = `${arquivos.length} ${arquivos.length === 1 ? 'arquivo guardado' : 'arquivos guardados'}.`;
    await carregarPastas();
  } catch (erro) { $('status-pastas').textContent = erro.message; }
};

$('nova').onclick = async () => {
  if (!confirm('Começar uma conversa nova? A atual fica guardada no histórico.')) return;
  try {
    await api('/api/nova', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({agente: agenteAtual})
    });
    carregar();
  } catch (e) { aviso(e.message); }
};
['dragover', 'dragenter'].forEach(t => document.addEventListener(t, e => { e.preventDefault(); document.body.classList.add('soltar'); }));
['dragleave', 'drop'].forEach(t => document.addEventListener(t, e => { e.preventDefault(); document.body.classList.remove('soltar'); }));
document.addEventListener('drop', e => adicionar(e.dataTransfer.files));

async function iniciar() {
  try {
    const dados = await api('/api/agentes');
    perfilAtual = dados.perfil;
    agenteSelect.innerHTML = '';
    dados.agentes.forEach(item => {
      const opcao = document.createElement('option');
      opcao.value = item.id;
      opcao.textContent = item.nome;
      opcao.title = item.descricao;
      opcao.dataset.descricao = item.descricao;
      agenteSelect.appendChild(opcao);
    });
    const acessoRh = dados.perfil === 'rh';
    $('acesso-rh').hidden = acessoRh;
    $('conta-claude-rh').hidden = acessoRh;
    $('compartilhamentos').hidden = acessoRh;
    $('importar-conversas').hidden = acessoRh;
    $('trava-claude').hidden = acessoRh;
    $('agente').disabled = acessoRh;
    $('perfil-acesso').hidden = !acessoRh;
    $('perfil-acesso').textContent = acessoRh ? 'Acesso exclusivo do RH' : '';
    let salvo = null;
    try { salvo = localStorage.getItem('agente-departamento'); }
    catch (e) { console.warn('Nao foi possivel recuperar o departamento selecionado.', e); }
    agenteAtual = acessoRh ? 'rh' : dados.agentes.some(item => item.id === salvo) ? salvo : 'operacional';
    agenteSelect.value = agenteAtual;
    $('agente-descricao').textContent = agenteSelect.selectedOptions[0]?.dataset.descricao || 'Seu assistente especializado';
    await carregar();
  } catch (e) { aviso(e.message); }
}

iniciar();
