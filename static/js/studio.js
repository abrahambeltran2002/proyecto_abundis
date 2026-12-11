document.addEventListener('DOMContentLoaded', () => {
  const splash = document.getElementById('splashScreen');
  const btnIniciar = document.getElementById('btnIniciar');
  const btnReabrirPortada = document.getElementById('btnReabrirPortada');
  const btnFooterPortada = document.getElementById('btnFooterPortada');
  const btnLimpiarResultados = document.getElementById('btnLimpiarResultados');
  const loadingOverlay = document.getElementById('loadingOverlay');
  const hasState = document.body.dataset.hasState === '1';

  function aplicarTema(theme) {
    const nextTheme = theme === 'twilight' ? 'twilight' : 'parchment';
    document.documentElement.setAttribute('data-theme', nextTheme);
    try {
      localStorage.setItem('gutenberg_theme', nextTheme);
    } catch (e) {}

    const labelText = nextTheme === 'twilight' ? 'Modo: Velada' : 'Modo: Imprenta';
    document.querySelectorAll('.js-theme-label').forEach((el) => {
      el.textContent = labelText;
    });
  }

  function abrirPortada() {
    if (!splash) return;
    splash.classList.remove('is-instant-hide', 'is-hidden', 'is-opening');
    splash.classList.add('is-entering');

    void splash.offsetWidth;

    requestAnimationFrame(() => {
      splash.classList.remove('is-entering');
    });
  }

  aplicarTema(document.documentElement.getAttribute('data-theme') || 'parchment');

  document.querySelectorAll('.js-theme-toggle').forEach((btn) => {
    btn.addEventListener('click', () => {
      const current = document.documentElement.getAttribute('data-theme');
      aplicarTema(current === 'twilight' ? 'parchment' : 'twilight');
    });
  });

  if (hasState && splash) {
    splash.classList.add('is-instant-hide');
  }

  if (btnIniciar && splash) {
    btnIniciar.addEventListener('click', () => {
      btnIniciar.disabled = true;
      splash.classList.remove('is-entering');
      splash.classList.add('is-opening');

      setTimeout(() => {
        splash.classList.add('is-hidden');
      }, 650);

      setTimeout(() => {
        splash.classList.add('is-instant-hide');
        btnIniciar.disabled = false;
      }, 1300);
    });
  }

  [btnReabrirPortada, btnFooterPortada].forEach((btn) => {
    if (btn) btn.addEventListener('click', abrirPortada);
  });

  if (btnLimpiarResultados) {
    btnLimpiarResultados.addEventListener('click', () => {
      const wrapper = document.getElementById('resultadosWrapper');
      if (wrapper) wrapper.style.display = 'none';
    });
  }

  async function copiarTextoLista(selectorItems, btnEl) {
    const lines = Array.from(document.querySelectorAll(selectorItems))
      .map((el) => el.getAttribute('data-copy-text'))
      .filter(Boolean);
    if (!lines.length || !btnEl) return;

    try {
      await navigator.clipboard.writeText(lines.join('\n'));
      const prev = btnEl.textContent;
      btnEl.textContent = '✓ Copiado';
      setTimeout(() => {
        btnEl.textContent = prev;
      }, 1600);
    } catch (e) {}
  }

  const btnCopiarPalabras = document.getElementById('btnCopiarPalabras');
  if (btnCopiarPalabras) {
    btnCopiarPalabras.addEventListener('click', () => {
      copiarTextoLista('#listaPalabrasClave .kw-item', btnCopiarPalabras);
    });
  }

  const btnCopiarRecomendaciones = document.getElementById('btnCopiarRecomendaciones');
  if (btnCopiarRecomendaciones) {
    btnCopiarRecomendaciones.addEventListener('click', () => {
      copiarTextoLista('#listaRecomendaciones .rec-item', btnCopiarRecomendaciones);
    });
  }

  document.querySelectorAll('.js-use-as-base').forEach((btn) => {
    btn.addEventListener('click', () => {
      const bookVal = btn.getAttribute('data-book');
      const selectRec = document.getElementById('libro_recomendar');
      const formRec = document.getElementById('formRecomendar');
      if (!bookVal || !selectRec || !formRec) return;

      selectRec.value = bookVal;
      if (typeof formRec.requestSubmit === 'function') {
        formRec.requestSubmit();
      } else {
        formRec.submit();
      }
    });
  });

  document.querySelectorAll('.js-select-filter').forEach((input) => {
    const targetId = input.getAttribute('data-target');
    const selectEl = document.getElementById(targetId);
    if (!selectEl) return;

    const originalOptions = Array.from(selectEl.options).map((opt) => ({
      value: opt.value,
      text: opt.text,
      title: opt.title,
      selected: opt.selected
    }));

    input.addEventListener('input', () => {
      const term = input.value.trim().toLowerCase();
      const prevSelected = selectEl.value;
      selectEl.innerHTML = '';

      const filtered = originalOptions.filter(
        (o) => !term || o.text.toLowerCase().includes(term) || o.value.toLowerCase().includes(term)
      );

      if (filtered.length === 0) {
        const emptyOpt = document.createElement('option');
        emptyOpt.value = '';
        emptyOpt.textContent = 'Sin coincidencias';
        emptyOpt.disabled = true;
        selectEl.appendChild(emptyOpt);
        return;
      }

      filtered.forEach((o) => {
        const opt = document.createElement('option');
        opt.value = o.value;
        opt.textContent = o.text;
        if (o.title) opt.title = o.title;
        if (o.value === prevSelected) opt.selected = true;
        selectEl.appendChild(opt);
      });
    });
  });

  document.querySelectorAll('form[data-loading]').forEach((form) => {
    form.addEventListener('submit', () => {
      const msg = form.getAttribute('data-loading') || 'Procesando solicitud...';
      const sub = form.getAttribute('data-loading-sub') || 'Esto puede tomar unos segundos según el volumen de libros.';
      const textEl = document.getElementById('loadingText');
      const subEl = document.getElementById('loadingSub');

      if (textEl) textEl.textContent = msg;
      if (subEl) subEl.textContent = sub;
      if (loadingOverlay) loadingOverlay.classList.add('active');

      setTimeout(() => {
        document.querySelectorAll('form button[type="submit"]').forEach((btn) => {
          btn.disabled = true;
        });
      }, 0);
    });
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && loadingOverlay && loadingOverlay.classList.contains('active')) {
      loadingOverlay.classList.remove('active');
      document.querySelectorAll('form button[type="submit"]').forEach((btn) => {
        btn.disabled = false;
      });
    }
  });

  const resultados = document.getElementById('resultadosWrapper');
  if (resultados) {
    resultados.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }
});