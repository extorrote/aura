/* Aura Beach Club: menú, videos, visor de fotos y formularios. Sin librerías. */
(function () {
    'use strict';
    var script = document.currentScript;
    var es = document.documentElement.lang.indexOf('es') === 0;
    var t = function (en, esp) { return es ? esp : en; };
    var todos = function (sel, raiz) { return Array.prototype.slice.call((raiz || document).querySelectorAll(sel)); };

    /* ── Cabecera sólida al bajar ── */
    var cabecera = document.getElementById('cabecera');
    var portada = document.querySelector('.portada, .encabezado');
    if (cabecera && portada && 'IntersectionObserver' in window) {
        new IntersectionObserver(function (e) {
            cabecera.classList.toggle('solida', !e[0].isIntersecting);
        }, { rootMargin: '-90px 0px 0px 0px' }).observe(portada);
    }

    /* ── Logo grande arriba; se reduce al empezar a bajar para no tapar el contenido ── */
    if (cabecera && 'IntersectionObserver' in window) {
        var marcaInicio = document.createElement('div');
        marcaInicio.className = 'marca-inicio';
        marcaInicio.setAttribute('aria-hidden', 'true');
        document.body.insertBefore(marcaInicio, document.body.firstChild);
        new IntersectionObserver(function (e) {
            cabecera.classList.toggle('chica', !e[0].isIntersecting);
        }).observe(marcaInicio);
    }

    /* ── Diálogos: <dialog> ya encierra el foco y cierra con Escape ── */
    function abrir(d) { d.showModal(); document.body.classList.add('con-dialogo'); }
    function prepararDialogo(d, alCerrar) {
        d.addEventListener('click', function (e) { if (e.target === d) d.close(); });
        d.addEventListener('close', function () {
            document.body.classList.remove('con-dialogo');
            if (alCerrar) alCerrar();
        });
    }

    var cajon = document.getElementById('cajon');
    var abrirMenu = document.getElementById('abrir-menu');
    if (cajon && abrirMenu) {
        prepararDialogo(cajon, function () { abrirMenu.setAttribute('aria-expanded', 'false'); });
        abrirMenu.addEventListener('click', function () { abrir(cajon); abrirMenu.setAttribute('aria-expanded', 'true'); });
        document.getElementById('cerrar-menu').addEventListener('click', function () { cajon.close(); });
        // Al volver con "atrás" el navegador puede restaurar la página con el menú abierto
        window.addEventListener('pagehide', function () { if (cajon.open) cajon.close(); });
    }

    /* ── Videos de fondo: solo cuando se ven, y nunca con "reducir movimiento" o ahorro de datos ── */
    var red = navigator.connection || {};
    var sinVideo = matchMedia('(prefers-reduced-motion: reduce)').matches || red.saveData || /(^|-)2g|3g/.test(red.effectiveType || '');
    function iniciarVideos() {
        if (sinVideo || !('IntersectionObserver' in window)) return;
        todos('video[data-video]').forEach(function (v) {
            var boton = v.parentNode.querySelector('[data-pausa]');
            var pausado = false;
            v.muted = true;
            v.addEventListener('playing', function () { v.classList.add('listo'); boton.hidden = false; });
            boton.addEventListener('click', function () {
                pausado = !pausado;
                boton.setAttribute('aria-pressed', String(pausado));
                if (pausado) v.pause(); else reproducir();
            });
            function reproducir() { var p = v.play(); if (p) p.catch(function () {}); }
            new IntersectionObserver(function (e) {
                if (e[0].isIntersecting) {
                    if (!v.src) v.src = v.dataset.src;
                    if (!pausado) reproducir();
                } else if (v.src) { v.pause(); }
            }, { rootMargin: '100px' }).observe(v);
        });
    }
    // Después de "load" para no competir con la imagen principal
    if (document.readyState === 'complete') iniciarVideos();
    else window.addEventListener('load', function () { setTimeout(iniciarVideos, 200); });

    /* ── Visor de fotos ── */
    var enlaces = todos('[data-galeria] a');
    if (enlaces.length && window.HTMLDialogElement) {
        var actual = 0;
        var visor = document.createElement('dialog');
        visor.className = 'visor';
        visor.setAttribute('aria-label', t('Photo viewer', 'Visor de fotos'));
        var img = document.createElement('img');
        visor.appendChild(img);
        var boton = function (clase, signo, texto, accion) {
            var b = document.createElement('button');
            b.type = 'button'; b.className = clase; b.textContent = signo; b.setAttribute('aria-label', texto);
            b.addEventListener('click', accion);
            visor.appendChild(b);
        };
        var mostrar = function (i) {
            actual = (i + enlaces.length) % enlaces.length;
            img.src = enlaces[actual].href;
            img.alt = enlaces[actual].querySelector('img').alt;
        };
        boton('v-cerrar', '\u00d7', t('Close', 'Cerrar'), function () { visor.close(); });
        boton('v-antes', '\u2039', t('Previous photo', 'Foto anterior'), function () { mostrar(actual - 1); });
        boton('v-sigue', '\u203a', t('Next photo', 'Foto siguiente'), function () { mostrar(actual + 1); });
        document.body.appendChild(visor);
        prepararDialogo(visor);
        visor.addEventListener('keydown', function (e) {
            if (e.key === 'ArrowLeft') mostrar(actual - 1);
            if (e.key === 'ArrowRight') mostrar(actual + 1);
        });
        enlaces.forEach(function (a, i) {
            a.addEventListener('click', function (e) {
                if (e.ctrlKey || e.metaKey || e.shiftKey) return;
                e.preventDefault(); mostrar(i); abrir(visor);
            });
        });
    }

    /* ── Botones − y + ── */
    todos('.contador').forEach(function (c) {
        var input = c.querySelector('input');
        c.addEventListener('click', function (e) {
            var b = e.target.closest('[data-paso]');
            if (!b) return;
            var min = Number(input.min || 1), max = Number(input.max || 999);
            var n = (parseInt(input.value, 10) || 0) + Number(b.dataset.paso);
            input.value = Math.min(max, Math.max(min, n));
            input.dispatchEvent(new Event('input', { bubbles: true }));
        });
    });

    /* ── Total de boletos ── */
    todos('form[data-precio]').forEach(function (f) {
        var precio = Number(f.dataset.precio), cant = f.elements.cantidad, total = f.querySelector('[data-total]');
        var pintar = function () {
            var suma = precio * Math.max(1, parseInt(cant.value, 10) || 1);
            total.textContent = '$' + suma.toLocaleString('en-US', { minimumFractionDigits: suma % 1 ? 2 : 0, maximumFractionDigits: 2 });
        };
        cant.addEventListener('input', pintar); pintar();
    });

    /* ── Contacto: fecha, hora y personas solo cuando hacen falta ── */
    todos('form[data-form=contact]').forEach(function (f) {
        var ajustar = function () {
            var general = f.elements.motivo.value === 'general';
            todos('[data-reserva]', f).forEach(function (c) {
                c.hidden = general;
                c.querySelector('input').disabled = general;
            });
        };
        f.addEventListener('change', ajustar); ajustar();
    });

    /* ── Evita doble envío ── */
    todos('form[method=post]').forEach(function (f) {
        f.addEventListener('submit', function (e) {
            if (f.dataset.enviado) { e.preventDefault(); return; }
            f.dataset.enviado = '1';
        });
    });
    window.addEventListener('pageshow', function (e) {
        if (e.persisted) todos('form[data-enviado]').forEach(function (f) { delete f.dataset.enviado; delete f.dataset.captcha; });
    });

    /* ── reCAPTCHA v3: se descarga solo cuando alguien entra a un formulario ── */
    var clave = script && script.dataset.recaptcha;
    if (clave) {
        var carga;
        var cargar = function () {
            carga = carga || new Promise(function (ok, mal) {
                var s = document.createElement('script');
                s.src = 'https://www.google.com/recaptcha/api.js?render=' + encodeURIComponent(clave);
                s.onload = function () { window.grecaptcha.ready(ok); };
                s.onerror = mal;
                document.head.appendChild(s);
            });
            return carga;
        };
        todos('form[data-form]').forEach(function (f) {
            f.addEventListener('focusin', function () { cargar().catch(function () {}); }, { once: true });
            f.addEventListener('submit', function (e) {
                if (f.dataset.captcha) return;
                e.preventDefault();
                f.dataset.captcha = '1';
                cargar().then(function () { return window.grecaptcha.execute(clave, { action: f.dataset.form }); })
                    .then(function (token) { f.elements.captcha.value = token; })
                    .catch(function () {})
                    .then(function () { f.submit(); });
            });
        });
    }
})();
