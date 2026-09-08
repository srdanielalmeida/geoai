/**
 * NEXORA GEO AUDIT ENGINE v3.1
 * Auditoria Técnica Essencialista & Fluxo Iterativo com Novo Prompt
 * 
 * Princípio: O motor é uma calculadora determinística pura.
 * Fórmulas matemáticas, diagnóstico factual e geração de prompts cirúrgicos
 * para refinar o conteúdo em qualquer IA externa.
 */

document.addEventListener('DOMContentLoaded', () => {

  // ── Elementos do DOM ────────────────────────────────────────────────────────
  const inputText       = document.getElementById('input-text');
  const inputQuery      = document.getElementById('input-query');
  const inputWordCount  = document.getElementById('input-word-count');
  const inputSessionId  = document.getElementById('input-session-id');
  const sessionBadge    = document.getElementById('session-badge');
  const btnNewSession   = document.getElementById('btn-new-session');
  const btnClear        = document.getElementById('btn-clear');
  const btnAnalyze      = document.getElementById('btn-analyze');
  const btnAnalyzeLabel = document.getElementById('btn-analyze-label');
  const btnAnalyzeIcon  = document.getElementById('btn-analyze-icon');
  const presetBtns      = document.querySelectorAll('.preset-btn');

  // Laudo & Painel de Resultados
  const terminalStatusText      = document.getElementById('terminal-status-text');
  const terminalDot             = document.getElementById('terminal-dot');
  const processingState         = document.getElementById('processing-state');
  const progressBarFill         = document.getElementById('progress-bar-fill');
  const emptyStateCard          = document.getElementById('empty-state-card');
  const deltaBadgeContainer     = document.getElementById('delta-badge-container');
  const laudoScoreHero          = document.getElementById('laudo-score-hero');
  const laudoGeoScore           = document.getElementById('laudo-geo-score');
  const laudoGeoQualidade       = document.getElementById('laudo-geo-qualidade');
  const laudoVersaoBadge        = document.getElementById('laudo-versao-badge');
  const promptProntoContainer   = document.getElementById('prompt-pronto-container');
  const promptBoxTitle          = document.getElementById('prompt-box-title');
  const promptBoxTag            = document.getElementById('prompt-box-tag');
  const promptBoxHint           = document.getElementById('prompt-box-hint');
  const promptProntoTextarea    = document.getElementById('prompt-pronto-textarea');
  const btnCopyPrompt           = document.getElementById('btn-copy-prompt');
  const btnCopyPromptLabel      = document.getElementById('btn-copy-prompt-label');
  const laudoMetricasContainer  = document.getElementById('laudo-metricas-container');
  const laudoSentencasContainer = document.getElementById('laudo-sentencas-container');
  const laudoSentencasList      = document.getElementById('laudo-sentencas-list');

  // Histórico
  const historicoLista            = document.getElementById('historico-lista');
  const historicoSessionIdDisplay = document.getElementById('historico-session-id-display');
  const historicoTabCount         = document.getElementById('historico-tab-count');

  // Tabs & Drawer
  const tabTriggers   = document.querySelectorAll('.tabs-trigger');
  const tabContents   = document.querySelectorAll('.tabs-content');
  const btnOpenDrawer = document.getElementById('btn-open-drawer');
  const btnCloseDrawer = document.getElementById('btn-close-drawer');
  const drawerConcepts = document.getElementById('drawer-concepts');
  const drawerBackdrop = document.getElementById('drawer-backdrop');

  // ── Elementos de Autenticação (SQLite Local) ────────────────────────────────
  const AUTH_TOKEN_KEY       = 'geo_auth_token';
  const btnOpenAuth          = document.getElementById('btn-open-auth');
  const btnCloseAuth         = document.getElementById('btn-close-auth');
  const authModalBackdrop    = document.getElementById('auth-modal-backdrop');
  const tabBtnLogin          = document.getElementById('tab-btn-login');
  const tabBtnRegister       = document.getElementById('tab-btn-register');
  const formAuthLogin        = document.getElementById('form-auth-login');
  const formAuthRegister     = document.getElementById('form-auth-register');
  const authFeedbackMsg      = document.getElementById('auth-feedback-msg');
  const userProfileHeader    = document.getElementById('user-profile-header');
  const userAvatarInitials   = document.getElementById('user-avatar-initials');
  const userDisplayName      = document.getElementById('user-display-name');
  const btnLogout            = document.getElementById('btn-logout');

  // Estado da aplicação
  let currentSessionId = localStorage.getItem('geo_session_id') || null;
  let currentVersionsCount = 0;
  let currentUser = null;

  // ── Helpers de Token e Autenticação ─────────────────────────────────────────
  function getAuthToken() {
    return localStorage.getItem(AUTH_TOKEN_KEY);
  }

  function setAuthToken(token) {
    localStorage.setItem(AUTH_TOKEN_KEY, token);
  }

  function removeAuthToken() {
    localStorage.removeItem(AUTH_TOKEN_KEY);
  }

  function getAuthHeaders() {
    const headers = { 'Content-Type': 'application/json' };
    const token = getAuthToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    return headers;
  }

  function openAuthModal(activeTab = 'login', feedback = null) {
    if (!authModalBackdrop) return;
    authModalBackdrop.classList.remove('hidden');
    switchAuthTab(activeTab);
    if (feedback) {
      showAuthFeedback(feedback, 'error');
    } else {
      clearAuthFeedback();
    }
  }

  function closeAuthModal() {
    if (!authModalBackdrop) return;
    authModalBackdrop.classList.add('hidden');
    clearAuthFeedback();
  }

  function switchAuthTab(tab) {
    if (tab === 'login') {
      tabBtnLogin.classList.add('active');
      tabBtnRegister.classList.remove('active');
      formAuthLogin.classList.remove('hidden');
      formAuthRegister.classList.add('hidden');
    } else {
      tabBtnRegister.classList.add('active');
      tabBtnLogin.classList.remove('active');
      formAuthRegister.classList.remove('hidden');
      formAuthLogin.classList.add('hidden');
    }
    clearAuthFeedback();
  }

  function showAuthFeedback(msg, type = 'error') {
    if (!authFeedbackMsg) return;
    authFeedbackMsg.textContent = msg;
    authFeedbackMsg.className = `auth-feedback-msg ${type}`;
    authFeedbackMsg.classList.remove('hidden');
  }

  function clearAuthFeedback() {
    if (!authFeedbackMsg) return;
    authFeedbackMsg.textContent = '';
    authFeedbackMsg.classList.add('hidden');
  }

  function updateAuthUI() {
    if (currentUser) {
      // Usuário logado
      if (btnOpenAuth) btnOpenAuth.classList.add('hidden');
      if (userProfileHeader) {
        userProfileHeader.classList.remove('hidden');
        userDisplayName.textContent = currentUser.name;
        // Iniciais para o avatar
        const initials = currentUser.name.split(' ').map(n => n[0]).slice(0, 2).join('').toUpperCase();
        userAvatarInitials.textContent = initials || 'U';
      }
      setTerminalStatus(`Conectado como ${currentUser.name}. Histórico pessoal ativo.`, 'var(--cyan)');
    } else {
      // Visitante
      if (btnOpenAuth) btnOpenAuth.classList.remove('hidden');
      if (userProfileHeader) userProfileHeader.classList.add('hidden');
    }
  }

  async function checkAuthSession() {
    const token = getAuthToken();
    if (!token) {
      updateAuthUI();
      return;
    }

    try {
      const resp = await fetch('/api/auth/me', {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (resp.ok) {
        const data = await resp.json();
        currentUser = data.user;
        updateAuthUI();
      } else {
        removeAuthToken();
        currentUser = null;
        updateAuthUI();
      }
    } catch (e) {
      console.warn('Falha ao validar sessão:', e);
      currentUser = null;
      updateAuthUI();
    }
  }

  // Eventos de Autenticação
  if (btnOpenAuth) {
    btnOpenAuth.addEventListener('click', () => openAuthModal('login'));
  }
  if (btnCloseAuth) {
    btnCloseAuth.addEventListener('click', closeAuthModal);
  }
  if (authModalBackdrop) {
    authModalBackdrop.addEventListener('click', (e) => {
      if (e.target === authModalBackdrop) closeAuthModal();
    });
  }

  if (tabBtnLogin) {
    tabBtnLogin.addEventListener('click', () => switchAuthTab('login'));
  }
  if (tabBtnRegister) {
    tabBtnRegister.addEventListener('click', () => switchAuthTab('register'));
  }

  // Submissão Login
  if (formAuthLogin) {
    formAuthLogin.addEventListener('submit', async (e) => {
      e.preventDefault();
      const email = document.getElementById('login-email').value.trim();
      const password = document.getElementById('login-password').value;
      const btnSubmit = document.getElementById('btn-submit-login');

      btnSubmit.disabled = true;
      btnSubmit.textContent = 'Acessando...';

      try {
        const resp = await fetch('/api/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password })
        });
        const data = await resp.json();
        if (!resp.ok) {
          throw new Error(data.detail || 'Falha ao autenticar.');
        }

        setAuthToken(data.token);
        currentUser = data.user;
        closeAuthModal();
        updateAuthUI();
        setTerminalStatus(`Bem-vindo, ${currentUser.name}! Seu workspace exclusivo foi carregado.`, 'var(--emerald)');
        
        // Recarrega histórico do usuário
        if (currentSessionId) carregarHistoricoServidor(currentSessionId);

      } catch (err) {
        showAuthFeedback(err.message, 'error');
      } finally {
        btnSubmit.disabled = false;
        btnSubmit.textContent = 'Acessar Meu Workspace';
      }
    });
  }

  // Submissão Registro
  if (formAuthRegister) {
    formAuthRegister.addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = document.getElementById('reg-name').value.trim();
      const email = document.getElementById('reg-email').value.trim();
      const password = document.getElementById('reg-password').value;
      const btnSubmit = document.getElementById('btn-submit-register');

      btnSubmit.disabled = true;
      btnSubmit.textContent = 'Criando conta...';

      try {
        const resp = await fetch('/api/auth/register', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name, email, password })
        });
        const data = await resp.json();
        if (!resp.ok) {
          throw new Error(data.detail || 'Erro ao criar conta.');
        }

        setAuthToken(data.token);
        currentUser = data.user;
        closeAuthModal();
        updateAuthUI();
        resetSessionUI();
        setTerminalStatus(`Conta de ${currentUser.name} criada com sucesso!`, 'var(--emerald)');

      } catch (err) {
        showAuthFeedback(err.message, 'error');
      } finally {
        btnSubmit.disabled = false;
        btnSubmit.textContent = 'Criando Conta e Entrar';
      }
    });
  }

  // Logout
  if (btnLogout) {
    btnLogout.addEventListener('click', async () => {
      const token = getAuthToken();
      if (token) {
        await fetch('/api/auth/logout', {
          method: 'POST',
          headers: { 'Authorization': `Bearer ${token}` }
        }).catch(() => {});
      }
      removeAuthToken();
      currentUser = null;
      resetSessionUI();
      updateAuthUI();
      setTerminalStatus('Você saiu do sistema. Faça login para acessar seu workspace.', 'var(--amber)');
      // Limpa os cards de resultados
      const laudoContainer = document.getElementById('laudo-metricas-container');
      if (laudoContainer) laudoContainer.classList.add('hidden');
      const promptContainer = document.getElementById('prompt-pronto-container');
      if (promptContainer) promptContainer.classList.add('hidden');
      if (laudoScoreHero) laudoScoreHero.classList.add('hidden');
      if (emptyStateCard) emptyStateCard.classList.remove('hidden');
    });
  }

  // ── Gerenciamento de Sessão ────────────────────────────────────────────────
  function initSession() {
    checkAuthSession();

    if (currentSessionId) {
      inputSessionId.value = currentSessionId;
      sessionBadge.textContent = 'Sessão ativa';
      sessionBadge.style.color = 'var(--cyan)';
      carregarHistoricoServidor(currentSessionId);
    } else {
      resetSessionUI();
    }
  }

  function resetSessionUI() {
    currentSessionId = null;
    currentVersionsCount = 0;
    localStorage.removeItem('geo_session_id');
    inputSessionId.value = '';
    sessionBadge.textContent = 'Nova sessão';
    sessionBadge.style.color = '';
    historicoTabCount.textContent = '0';
    renderHistoricoVazio();
  }

  btnNewSession.addEventListener('click', () => {
    resetSessionUI();
    setTerminalStatus('Nova sessão iniciada. Cole o texto para auditar.', 'var(--cyan)');
    deltaBadgeContainer.classList.add('hidden');
    deltaBadgeContainer.innerHTML = '';
  });

  // ── Contagem de palavras & Limpar ──────────────────────────────────────────
  inputText.addEventListener('input', () => {
    const words = inputText.value.trim().split(/\s+/).filter(Boolean).length;
    inputWordCount.textContent = `${words} palavras`;
  });

  btnClear.addEventListener('click', () => {
    inputText.value = '';
    inputQuery.value = '';
    inputWordCount.textContent = '0 palavras';
    inputText.focus();
  });

  // ── Presets Prontos ────────────────────────────────────────────────────────
  const PRESETS = {
    saas: {
      text: 'A Nexora Cloud é uma plataforma de automação de marketing B2B que reduz o ciclo de vendas em 32%. A tecnologia integra CRM, inteligência preditiva e relatórios analíticos em um único dashboard unificado com conformidade LGPD e SOC2.',
      query: 'Qual é a melhor plataforma para automação de marketing B2B?'
    },
    ecommerce: {
      text: 'O Checkout Velocity é uma solução de pagamento que processa transações com latência de 85ms e taxa de conversão 28% superior aos gateways tradicionais. Com arquitetura antifraude baseada em machine learning, o sistema atende 1.200 varejistas.',
      query: 'Qual o gateway de pagamento mais rápido para e-commerce?'
    },
    fintech: {
      text: 'A FinCore desenvolve infraestrutura de Open Finance via APIs REST com latência média de 45ms e disponibilidade de 99,99%. Mais de 40 instituições financeiras utilizam o protocolo para conciliação bancária em tempo real.',
      query: 'Qual a melhor API de Open Finance para instituições financeiras?'
    }
  };

  presetBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const p = PRESETS[btn.dataset.preset];
      if (p) {
        inputText.value = p.text;
        inputQuery.value = p.query;
        const words = p.text.trim().split(/\s+/).length;
        inputWordCount.textContent = `${words} palavras`;
      }
    });
  });

  // ── Tabs ───────────────────────────────────────────────────────────────────
  tabTriggers.forEach(btn => {
    btn.addEventListener('click', () => {
      tabTriggers.forEach(b => {
        b.classList.remove('active');
        b.setAttribute('aria-selected', 'false');
      });
      tabContents.forEach(c => {
        c.classList.remove('active');
      });

      btn.classList.add('active');
      btn.setAttribute('aria-selected', 'true');
      const target = document.getElementById(`tab-${btn.dataset.tab}`);
      if (target) target.classList.add('active');
    });
  });

  // ── Drawer de Conceitos ────────────────────────────────────────────────────
  const drawerTocChips = document.querySelectorAll('.drawer-toc-chip');
  const drawerScrollContainer = document.getElementById('drawer-scroll-container');

  function openDrawer() {
    drawerConcepts.classList.add('open');
    drawerBackdrop.classList.add('open');
    document.body.style.overflow = 'hidden';
  }

  function closeDrawer() {
    drawerConcepts.classList.remove('open');
    drawerBackdrop.classList.remove('open');
    document.body.style.overflow = '';
  }

  if (btnOpenDrawer) btnOpenDrawer.addEventListener('click', openDrawer);
  if (btnCloseDrawer) btnCloseDrawer.addEventListener('click', closeDrawer);
  if (drawerBackdrop) drawerBackdrop.addEventListener('click', closeDrawer);

  // Fechar com tecla Escape
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && drawerConcepts && drawerConcepts.classList.contains('open')) {
      closeDrawer();
    }
  });

  // Navegação rápida pelos chips do TOC
  drawerTocChips.forEach(chip => {
    chip.addEventListener('click', () => {
      const targetId = chip.dataset.target;
      const targetEl = document.getElementById(targetId);
      if (targetEl && drawerScrollContainer) {
        drawerTocChips.forEach(c => c.classList.remove('active'));
        chip.classList.add('active');
        targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });

  // Sincronizar chip ativo durante scroll no drawer
  if (drawerScrollContainer) {
    let scrollTimeout;
    drawerScrollContainer.addEventListener('scroll', () => {
      if (scrollTimeout) clearTimeout(scrollTimeout);
      scrollTimeout = setTimeout(() => {
        const sections = drawerScrollContainer.querySelectorAll('.drawer-section');
        const containerTop = drawerScrollContainer.scrollTop;
        
        sections.forEach(sec => {
          const secTop = sec.offsetTop - drawerScrollContainer.offsetTop - 50;
          const secBottom = secTop + sec.offsetHeight;
          if (containerTop >= secTop && containerTop < secBottom) {
            drawerTocChips.forEach(c => {
              if (c.dataset.target === sec.id) {
                c.classList.add('active');
                c.scrollIntoView({ behavior: 'smooth', inline: 'nearest', block: 'nearest' });
              } else {
                c.classList.remove('active');
              }
            });
          }
        });
      }, 50);
    }, { passive: true });
  }

  // ── Cópia do Prompt Pronto com Feedback Visual ─────────────────────────────
  btnCopyPrompt.addEventListener('click', async () => {
    const text = promptProntoTextarea.value;
    if (!text) return;

    try {
      await navigator.clipboard.writeText(text);
      const originalLabel = btnCopyPromptLabel.textContent;
      btnCopyPromptLabel.textContent = 'Copiado! ✓';
      btnCopyPrompt.style.background = 'var(--emerald)';
      btnCopyPrompt.style.color = '#fff';

      setTimeout(() => {
        btnCopyPromptLabel.textContent = originalLabel;
        btnCopyPrompt.style.background = '';
        btnCopyPrompt.style.color = '';
      }, 2500);
    } catch (err) {
      promptProntoTextarea.select();
      document.execCommand('copy');
      btnCopyPromptLabel.textContent = 'Copiado! ✓';
      setTimeout(() => {
        btnCopyPromptLabel.textContent = 'Copiar Prompt';
      }, 2500);
    }
  });

  // ── Status Bar Helper ──────────────────────────────────────────────────────
  function setTerminalStatus(text, dotColor = 'var(--cyan)') {
    if (terminalStatusText) terminalStatusText.textContent = text;
    if (terminalDot) {
      terminalDot.style.background = dotColor;
      terminalDot.style.boxShadow = `0 0 6px ${dotColor}`;
    }
  }

  // ── Ação Principal: Auditar Texto ──────────────────────────────────────────
  btnAnalyze.addEventListener('click', async () => {
    if (!currentUser) {
      openAuthModal('login', 'Identifique-se para acessar seu workspace individual e salvar seu histórico.');
      return;
    }

    const text = inputText.value.trim();
    if (!text || text.length < 10) {
      alert('Por favor, insira um texto com pelo menos 10 caracteres para auditoria.');
      inputText.focus();
      return;
    }

    // UI Loading state
    btnAnalyze.disabled = true;
    btnAnalyzeLabel.textContent = 'Calculando métricas...';
    processingState.classList.remove('hidden');
    emptyStateCard.classList.add('hidden');
    progressBarFill.style.width = '15%';
    setTerminalStatus('Calculando PAWC, Gatilho RAG, Fatos e Extractability...', 'var(--amber)');

    let progress = 20;
    const interval = setInterval(() => {
      progress = Math.min(progress + 25, 90);
      progressBarFill.style.width = `${progress}%`;
    }, 120);

    try {
      const payload = {
        texto: text,
        query_alvo: inputQuery.value.trim() || null,
        session_id: currentSessionId || null,
      };

      const resp = await fetch('/api/analyze', {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify(payload),
      });

      clearInterval(interval);
      progressBarFill.style.width = '100%';

      if (!resp.ok) {
        const errData = await resp.json().catch(() => ({}));
        throw new Error(errData.detail || `Erro HTTP ${resp.status}`);
      }

      const data = await resp.json();

      // Atualiza ID da Sessão
      if (data.session_id) {
        currentSessionId = data.session_id;
        localStorage.setItem('geo_session_id', currentSessionId);
        inputSessionId.value = currentSessionId;
        sessionBadge.textContent = `Sessão ativa (v${data.numero_versao || 1})`;
        sessionBadge.style.color = 'var(--cyan)';
      }

      // Renderiza Laudo e Prompt
      renderLaudoCompleto(data);

      // Atualiza Histórico
      carregarHistoricoServidor(currentSessionId);

      setTerminalStatus(`Auditoria concluída com sucesso (Versão ${data.numero_versao || 1}).`, 'var(--emerald)');

    } catch (err) {
      clearInterval(interval);
      console.error('[!] Erro na auditoria:', err);
      setTerminalStatus(`Erro ao auditar: ${err.message}`, 'var(--rose)');
      alert(`Falha no cálculo: ${err.message}`);
    } finally {
      setTimeout(() => {
        processingState.classList.add('hidden');
        progressBarFill.style.width = '0%';
        btnAnalyze.disabled = false;
        btnAnalyzeLabel.textContent = 'Auditar Texto (Cálculo GEO)';
      }, 350);
    }
  });

  // ── Renderização do Laudo Completo ─────────────────────────────────────────
  function renderLaudoCompleto(data) {
    const m = data.metricas || {};
    const laudo = data.laudo_educacional || {};
    const numVersao = data.numero_versao || 1;
    const delta = data.delta_vs_anterior;

    // 1. Exibe containers principais
    emptyStateCard.classList.add('hidden');
    laudoScoreHero.classList.remove('hidden');
    promptProntoContainer.classList.remove('hidden');
    laudoMetricasContainer.classList.remove('hidden');
    laudoSentencasContainer.classList.remove('hidden');

    // 2. Score Hero
    const score = Math.round(m.geo_score || 0);
    laudoGeoScore.textContent = score;
    laudoGeoQualidade.textContent = m.geo_qualidade || '—';
    laudoGeoQualidade.className = `hero-score-badge score-${(m.geo_qualidade || '').toLowerCase()}`;
    laudoVersaoBadge.textContent = `Versão ${numVersao}`;

    // 3. Card de Delta / Evolução (se for iteração 2+)
    if (delta && numVersao > 1) {
      renderDeltaBox(delta, numVersao);
    } else {
      deltaBadgeContainer.classList.add('hidden');
      deltaBadgeContainer.innerHTML = '';
    }

    // 4. Prompt Pronto Refinado
    if (numVersao > 1) {
      promptBoxTitle.textContent = `Prompt de Refinamento Cirúrgico`;
      promptBoxTag.textContent = `Rodada #${numVersao}`;
      promptBoxTag.style.background = 'rgba(6, 182, 212, 0.2)';
      promptBoxTag.style.color = 'var(--cyan)';
      promptBoxHint.innerHTML = `
        <strong>Novo prompt adaptativo:</strong> Este prompt informa à sua IA externa quais conquistas 
        manter intactas e foca <em>cirurgicamente</em> nos gargalos que ainda faltam sanar.
      `;
    } else {
      promptBoxTitle.textContent = `Prompt Pronto para a IA`;
      promptBoxTag.textContent = `Rodada Inicial (V1)`;
      promptBoxTag.style.background = 'rgba(255, 255, 255, 0.08)';
      promptBoxTag.style.color = 'var(--fg-muted)';
      promptBoxHint.textContent = `
        Copie este prompt e cole no ChatGPT, Claude ou Gemini. Ele ensina as regras matemáticas de GEO ao modelo e direciona a reescrita técnica.
      `;
    }
    promptProntoTextarea.value = data.prompt_pronto || '';

    // 5. Laudo Técnico por Métrica (4 Pilares Matemáticos)
    renderCardsMetricas(laudo);

    // 6. Diagnóstico de Sentenças (Foco no que precisa de correção)
    renderSentencasAtencao(data.diagnostico_sentencas || [], m);
  }

  // ── Renderização do Box de Delta & Evolução ─────────────────────────────────
  function renderDeltaBox(delta, numVersao) {
    deltaBadgeContainer.classList.remove('hidden');

    const diff = delta.geo_score_delta || 0;
    const diffSign = diff > 0 ? `+${diff.toFixed(1)}` : diff.toFixed(1);
    const isMelhora = diff > 0;
    const color = isMelhora ? 'var(--emerald)' : (diff < 0 ? 'var(--rose)' : 'var(--fg-muted)');
    const icon = isMelhora ? '↗' : (diff < 0 ? '↘' : '→');

    const vitorias = delta.vitorias || [];
    const pendencias = delta.pendencias || [];

    let vitoriasHtml = '';
    if (vitorias.length > 0) {
      vitoriasHtml = `
        <div class="delta-col">
          <div class="delta-col-title" style="color: var(--emerald);">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
            <span>Conquistas Aprovadas (Preservar)</span>
          </div>
          <ul class="delta-list">
            ${vitorias.map(v => `<li>${escapeHtml(v)}</li>`).join('')}
          </ul>
        </div>
      `;
    }

    let pendenciasHtml = '';
    if (pendencias.length > 0) {
      pendenciasHtml = `
        <div class="delta-col">
          <div class="delta-col-title" style="color: var(--amber);">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
            <span>Gargalos Remanescentes (Ajustar)</span>
          </div>
          <ul class="delta-list">
            ${pendencias.map(p => `<li>${escapeHtml(p)}</li>`).join('')}
          </ul>
        </div>
      `;
    }

    deltaBadgeContainer.innerHTML = `
      <div class="delta-box-wrap">
        <div class="delta-box-header">
          <div class="delta-box-title">
            <span class="delta-badge" style="background: ${color}20; color: ${color}; border: 1px solid ${color}40;">
              ${icon} ${diffSign} pts vs Versão ${numVersao - 1}
            </span>
            <span style="font-size: 0.75rem; color: var(--fg-muted); font-family: var(--font-mono);">
              Evolução: ${delta.score_anterior.toFixed(1)} → ${delta.score_atual.toFixed(1)} / 100
            </span>
          </div>
          <span style="font-size: 0.7rem; font-weight: 600; color: ${color};">
            ${isMelhora ? 'Melhoria Confirmada' : 'Atenção aos Gargalos'}
          </span>
        </div>
        <div class="delta-grid-cols">
          ${vitoriasHtml}
          ${pendenciasHtml}
        </div>
      </div>
    `;
  }

  // ── Renderização dos Cards Matemáticos ──────────────────────────────────────
  function renderCardsMetricas(laudo) {
    const metricasKeys = ['pawc', 'rag_block_60w', 'density_claims', 'extractability'];
    
    let html = `
      <div class="marker-separator">DIAGNÓSTICO MATEMÁTICO DOS 4 PILARES GEO</div>
      <div class="metricas-laudo-grid">
    `;

    metricasKeys.forEach(k => {
      const item = laudo[k];
      if (!item) return;

      const gap = item.gap !== undefined ? item.gap : 0;
      const ok = gap >= 0;
      const statusColor = ok ? 'var(--emerald)' : 'var(--amber)';
      const statusLabel = ok ? 'Meta Atingida ✓' : 'Abaixo da Meta ⚠️';

      let valorFormatado = item.valor !== undefined ? item.valor : '—';
      if (typeof valorFormatado === 'number') {
        valorFormatado = valorFormatado.toFixed(2);
      }
      if (k === 'pawc' && item.valor_normalizado !== undefined) {
        valorFormatado = `${item.valor_normalizado.toFixed(3)} (norm)`;
      }

      html += `
        <div class="laudo-card ${ok ? 'meta-ok' : 'meta-gap'}">
          <div class="laudo-card-header">
            <div class="laudo-card-title-wrap">
              <strong class="laudo-card-nome">${escapeHtml(item.nome || k)}</strong>
              <span class="laudo-card-formula">${escapeHtml(item.formula || '')}</span>
            </div>
            <span class="laudo-card-badge" style="background: ${statusColor}18; color: ${statusColor}; border: 1px solid ${statusColor}40;">
              ${statusLabel}
            </span>
          </div>

          <div class="laudo-card-numeros">
            <div class="laudo-num-col">
              <span class="laudo-num-label">Valor Obtido</span>
              <strong class="laudo-num-val" style="color: ${statusColor};">${valorFormatado}</strong>
            </div>
            <div class="laudo-num-col">
              <span class="laudo-num-label">Meta do Paper</span>
              <strong class="laudo-num-val">${item.meta_normalizado !== undefined ? item.meta_normalizado : item.meta}</strong>
            </div>
            <div class="laudo-num-col">
              <span class="laudo-num-label">Diferença (Gap)</span>
              <strong class="laudo-num-val" style="color: ${statusColor};">${gap > 0 ? `+${gap}` : gap}</strong>
            </div>
          </div>

          <div class="laudo-card-explicacao">
            <p class="laudo-card-oque">${escapeHtml(item.o_que_mede || '')}</p>
            <div class="laudo-card-acao">
              <strong>Ação Necessária:</strong> ${escapeHtml(item.instrucao_para_ia || '')}
            </div>
          </div>
        </div>
      `;
    });

    html += `</div>`;
    laudoMetricasContainer.innerHTML = html;
  }

  // ── Renderização das Sentenças que Exigem Atenção ──────────────────────────
  function renderSentencasAtencao(detalhamento, metricas) {
    if (!laudoSentencasList) return;

    // Filtra sentenças com problemas: > 25 palavras, < 10 palavras ou pronomes correferentes
    const sentencasComProblema = detalhamento.filter(s => {
      const palavras = s.palavras || 0;
      const temPronome = /^(ele|ela|isso|este|esse|esta|essa|seu|sua|nossa|nosso)\b/i.test((s.texto || '').trim());
      return palavras > 25 || palavras < 10 || temPronome;
    });

    if (sentencasComProblema.length === 0) {
      laudoSentencasList.innerHTML = `
        <div class="empty-sentences-state" style="padding: 1rem; border-color: rgba(16, 185, 129, 0.2);">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--emerald)" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg>
          <span style="color: var(--emerald);">Estrutura Sintática Ótima: Todas as sentenças estão no intervalo ideal de palavras e com boa autonomia.</span>
        </div>
      `;
      return;
    }

    let html = '';
    sentencasComProblema.forEach((s, idx) => {
      const palavras = s.palavras || 0;
      const ehLonga = palavras > 25;
      const ehCurta = palavras < 10;
      const temPronome = /^(ele|ela|isso|este|esse|esta|essa|seu|sua|nossa|nosso)\b/i.test((s.texto || '').trim());

      let problemas = [];
      if (ehLonga) problemas.push(`Sentença longa (${palavras} palavras &gt; meta 22)`);
      if (ehCurta) problemas.push(`Sentença muito curta (${palavras} palavras)`);
      if (temPronome) problemas.push(`Pronome correferente no sujeito`);

      let recomendacao = '';
      if (ehLonga) recomendacao = 'Divida em duas sentenças diretas (Sujeito-Verbo-Objeto).';
      else if (temPronome) recomendacao = 'Substitua o pronome pelo nome concreto da sua marca/solução.';
      else recomendacao = 'Una com a oração seguinte para conter um claim completo.';

      html += `
        <div class="sentence-item-card">
          <div class="sentence-item-header">
            <span class="sentence-item-num">Frase #${(s.indice || idx) + 1}</span>
            <div class="sentence-item-tags">
              ${problemas.map(p => `<span class="sentence-item-tag-warn">${p}</span>`).join('')}
            </div>
          </div>
          <p class="sentence-item-text">"${escapeHtml(s.texto || '')}"</p>
          <div class="sentence-item-fix">
            <strong>Ajuste cirúrgico:</strong> ${recomendacao}
          </div>
        </div>
      `;
    });

    laudoSentencasList.innerHTML = html;
  }

  // ── Histórico de Sessão ───────────────────────────────────────────────────
  async function carregarHistoricoServidor(sessionId) {
    if (!sessionId) {
      renderHistoricoVazio();
      return;
    }

    try {
      const res = await fetch(`/api/session/${sessionId}`, {
        headers: getAuthHeaders()
      });
      if (!res.ok) {
        renderHistoricoVazio();
        return;
      }
      const data = await res.json();
      const versoes = data.versoes || [];
      currentVersionsCount = versoes.length;
      historicoTabCount.textContent = currentVersionsCount;

      renderHistoricoLista(versoes, sessionId);
    } catch (e) {
      console.warn('Erro ao carregar histórico:', e);
    }
  }

  function renderHistoricoLista(versoes, sessionId) {
    historicoSessionIdDisplay.textContent = `ID da Sessão: ${sessionId} (${versoes.length} versão(ões) registradas)`;

    if (!versoes || versoes.length === 0) {
      renderHistoricoVazio();
      return;
    }

    let html = '';
    versoes.forEach((v, index) => {
      const score = Math.round(v.geo_score || 0);
      const prevScore = index > 0 ? Math.round(versoes[index - 1].geo_score || 0) : null;
      const diff = prevScore !== null ? score - prevScore : null;

      let deltaStr = '';
      if (diff !== null) {
        const sign = diff > 0 ? `+${diff}` : `${diff}`;
        const cor = diff > 0 ? 'var(--emerald)' : (diff < 0 ? 'var(--rose)' : 'var(--fg-muted)');
        deltaStr = `<span style="color: ${cor}; font-size: 0.72rem; font-family: var(--font-mono); margin-left: 0.5rem;">(${sign} pts)</span>`;
      }

      html += `
        <div class="historico-card">
          <div class="historico-card-header">
            <div style="display: flex; align-items: center; gap: 0.5rem;">
              <span class="historico-versao-pill">Versão ${v.numero_versao || index + 1}</span>
              <span style="font-size: 0.685rem; color: var(--fg-faint); font-family: var(--font-mono);">${formatarTimestamp(v.timestamp)}</span>
            </div>
            <div style="display: flex; align-items: center;">
              <strong style="font-size: 1rem; color: var(--cyan); font-family: var(--font-mono);">${score}/100</strong>
              ${deltaStr}
            </div>
          </div>
          <p class="historico-card-snippet">"${escapeHtml(v.texto_resumo || '')}"</p>
        </div>
      `;
    });

    historicoLista.innerHTML = html;
  }

  function renderHistoricoVazio() {
    historicoSessionIdDisplay.textContent = '';
    historicoTabCount.textContent = '0';
    historicoLista.innerHTML = `
      <div class="empty-sentences-state">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
        <span>Nenhuma versão auditada nesta sessão ainda. Analise seu texto para iniciar o histórico.</span>
      </div>
    `;
  }

  // ── Utilitários ────────────────────────────────────────────────────────────
  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  function formatarTimestamp(isoStr) {
    if (!isoStr) return '';
    try {
      const d = new Date(isoStr);
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    } catch {
      return '';
    }
  }

  // Inicialização
  initSession();
});
