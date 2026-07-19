    /* ==============================================================
       CONFIGURACIÓN DE MOLINOS
       Medidas nominales de cada máquina papelera (PM).
       Largo en cm, ancho nominal en cm.
       ============================================================== */
    const MILLS = {
      PM2: {
        name: 'Molino #2',
        largoPulg: 153,
        largoCm: 388.62,
        anchoPulg: 5,
        anchoCm: 12.70,
      },
      PM3: {
        name: 'Molino #3',
        largoPulg: 161,
        largoCm: 408.94,
        anchoPulg: 5,
        anchoCm: 12.70,
      },
      PM4: {
        name: 'Molino #4',
        largoPulg: 158,
        largoCm: 401.32,
        anchoPulg: 5,
        anchoCm: 12.00,
      },
      PM5: {
        name: 'Molino #5',
        largoPulg: 162,
        largoCm: 411.48,
        anchoPulg: 5,
        anchoCm: 12.00,
      },
    };

    /* ==============================================================
       UMBRALES DE ALERTA
       - MAX_VARIATION_MM: Variación máxima tolerable entre puntos A/B/C
       - MAX_WEAR_PCT: Porcentaje máximo de desgaste antes de descarte
       ============================================================== */
    const THRESHOLDS = {
      MAX_VARIATION_MM: 1.0,   // ±1 mm entre el mayor y menor punto medido
      MAX_WEAR_PCT: 15,         // 15% del ancho nominal = descarte
    };

    /* ==============================================================
       ESTADO GLOBAL DE LA APLICACIÓN
       - currentMill: Molino seleccionado actualmente
       - data: Objeto con arrays de cuchillas por molino (persiste en localStorage)
       ============================================================== */
    let currentMill = 'PM2';
    let data = loadFromStorage();

    /* ==============================================================
       FUNCIÓN: loadFromStorage
       Carga el historial de cuchillas desde localStorage.
       Si no existe aún, devuelve un objeto vacío por molino.
       ============================================================== */
    function loadFromStorage() {
      try {
        const raw = localStorage.getItem('crepcalc_data');
        if (raw) return JSON.parse(raw);
      } catch (e) {
        console.warn('Error al leer localStorage:', e);
      }
      // Estructura inicial: un array vacío por molino
      return { PM2: [], PM3: [], PM4: [], PM5: [] };
    }

    /* ==============================================================
       FUNCIÓN: saveToStorage
       Persiste el estado actual en localStorage.
       ============================================================== */
    function saveToStorage() {
      try {
        localStorage.setItem('crepcalc_data', JSON.stringify(data));
      } catch (e) {
        console.warn('Error al guardar en localStorage:', e);
      }
    }

    function getTodayInputValue() {
      return new Date().toISOString().slice(0, 10);
    }

    function formatDateForDisplay(isoDate) {
      const [year, month, day] = isoDate.split('-');
      return `${day}/${month}/${year}`;
    }

    function getRecordDateIso(record) {
      if (record.dateIso) return record.dateIso;

      // Soporte para fecha almacenada como DD/MM/YYYY
      const parts = /^([0-3]\d)\/([0-1]\d)\/(\d{4})$/.exec(record.date);
      if (parts) {
        const [, day, month, year] = parts;
        return `${year}-${month}-${day}`;
      }

      const parsed = new Date(record.date);
      if (!isNaN(parsed)) return parsed.toISOString().slice(0, 10);
      return record.date;
    }

    function sortBladesByDate(blades) {
      return blades.slice().sort((a, b) => getRecordDateIso(a).localeCompare(getRecordDateIso(b)));
    }

    /* ==============================================================
       FUNCIÓN: selectMill
       Cambia el molino activo y actualiza toda la UI.
       @param {string} millKey — clave del molino, ej: 'PM2'
       ============================================================== */
    function selectMill(millKey) {
      currentMill = millKey;

      // Actualizar estado visual de los botones de tab
      document.querySelectorAll('.mill-btn').forEach(btn => {
        const isActive = btn.dataset.mill === millKey;
        btn.classList.toggle('active', isActive);
        btn.setAttribute('aria-selected', isActive);
      });

      // Actualizar label de la tabla
      document.getElementById('table-mill-label').textContent = millKey;

      // Re-renderizar todas las secciones dinámicas
      renderMillSpecs();
      renderSummary();
      renderTable();
      renderChart();
    }

    /* ==============================================================
       FUNCIÓN: renderMillSpecs
       Muestra las especificaciones nominales del molino activo.
       ============================================================== */
    function renderMillSpecs() {
      const mill = MILLS[currentMill];
      const grid = document.getElementById('mill-specs-grid');

      grid.innerHTML = `
        <div class="spec-cell">
          <label>Molino</label>
          <div class="spec-value">${currentMill}</div>
          <div class="spec-sub">${mill.name}</div>
        </div>
        <div class="spec-cell">
          <label>Largo</label>
          <div class="spec-value">${mill.largoPulg}"</div>
          <div class="spec-sub">${mill.largoCm} cm</div>
        </div>
        <div class="spec-cell">
          <label>Ancho Nominal</label>
          <div class="spec-value">${mill.anchoPulg}"</div>
          <div class="spec-sub">${mill.anchoCm} cm · ${(mill.anchoCm * 10).toFixed(1)} mm</div>
        </div>
        <div class="spec-cell">
          <label>Descarte si desgaste</label>
          <div class="spec-value">&gt;${THRESHOLDS.MAX_WEAR_PCT}%</div>
          <div class="spec-sub">${((mill.anchoCm * THRESHOLDS.MAX_WEAR_PCT) / 100 * 10).toFixed(2)} mm</div>
        </div>
        <div class="spec-cell">
          <label>Alerta Variación</label>
          <div class="spec-value">±${THRESHOLDS.MAX_VARIATION_MM} mm</div>
          <div class="spec-sub">Entre puntos A–B–C</div>
        </div>
      `;
    }

    /* ==============================================================
       FUNCIÓN: calcBlade
       Calcula todos los parámetros de desgaste para una cuchilla.
       @param {number} a, b, c — Medidas en cm de los 3 puntos
       @param {number} nominalCm — Ancho nominal del molino en cm
       @returns {object} — Resultados del cálculo
       ============================================================== */
    function calcBlade(a, b, c, nominalCm) {
      const avg = (a + b + c) / 3;               // Promedio de los 3 puntos (cm)
      const avgMm = avg * 10;                     // Promedio en mm
      const nominalMm = nominalCm * 10;           // Nominal en mm

      // Desgaste por punto (diferencia respecto al nominal, en mm)
      const wearA = (nominalCm - a) * 10;
      const wearB = (nominalCm - b) * 10;
      const wearC = (nominalCm - c) * 10;

      // Desgaste promedio total en mm
      const wearAvgMm = (wearA + wearB + wearC) / 3;

      // Variación entre puntos: diferencia entre el máximo y el mínimo medido
      const variation = (Math.max(a, b, c) - Math.min(a, b, c)) * 10;

      // Porcentaje de desgaste respecto al nominal
      const wearPct = (wearAvgMm / nominalMm) * 100;

      // Determinación del estado de la cuchilla
      let status;
      if (wearPct >= THRESHOLDS.MAX_WEAR_PCT) {
        status = 'danger';   // Descarte: desgaste excesivo
      } else if (variation > THRESHOLDS.MAX_VARIATION_MM) {
        status = 'warn';     // Advertencia: desgaste irregular
      } else {
        status = 'ok';       // Cuchilla dentro de parámetros
      }

      return { avg, avgMm, wearA, wearB, wearC, wearAvgMm, variation, wearPct, status };
    }

    /* ==============================================================
       FUNCIÓN: addBlade
       Lee los inputs del formulario, valida, calcula y guarda la cuchilla.
       ============================================================== */
    function addBlade() {
      const idInput   = document.getElementById('input-id');
      const dateInput = document.getElementById('input-date');
      const aInput    = document.getElementById('input-a');
      const bInput    = document.getElementById('input-b');
      const cInput    = document.getElementById('input-c');

      const id = idInput.value.trim() || `C-${String(data[currentMill].length + 1).padStart(3, '0')}`;
      const dateValue = dateInput.value || getTodayInputValue();
      const a  = parseFloat(aInput.value);
      const b  = parseFloat(bInput.value);
      const c  = parseFloat(cInput.value);

      // Validación básica: todos los campos numéricos obligatorios
      if (isNaN(a) || isNaN(b) || isNaN(c)) {
        showToast('Por favor ingresa los 3 puntos de medición (A, B y C).', 'error');
        return;
      }

      // Validación: los valores deben ser positivos y razonables
      const mill = MILLS[currentMill];
      const maxAllowed = mill.anchoCm + 2; // Tolerancia de 2 cm sobre el nominal
      if (a <= 0 || b <= 0 || c <= 0 || a > maxAllowed || b > maxAllowed || c > maxAllowed) {
        showToast(`Valores fuera de rango. El ancho nominal es ${mill.anchoCm} cm.`, 'error');
        return;
      }

      // Validación: límite de 30 cuchillas por molino
      if (data[currentMill].length >= 30) {
        showToast('Límite de 30 cuchillas por molino alcanzado.', 'error');
        return;
      }

      // Calcular desgaste
      const calc = calcBlade(a, b, c, mill.anchoCm);

      // Construir objeto de registro
      const record = {
        id,
        date: formatDateForDisplay(dateValue),
        dateIso: dateValue,
        a, b, c,
        ...calc,
      };

      // Guardar en el array del molino actual
      data[currentMill].push(record);
      saveToStorage();

      // Limpiar formulario
      idInput.value = '';
      aInput.value  = '';
      bInput.value  = '';
      cInput.value  = '';
      idInput.focus();

      // Mantener el orden cronológico y renderizar UI
      data[currentMill] = sortBladesByDate(data[currentMill]);
      renderSummary();
      renderTable();
      renderChart();

      // Mensaje de confirmación
      const statusMsg = calc.status === 'danger'
        ? '⚠️ DESCARTE — Desgaste excesivo detectado.'
        : calc.status === 'warn'
          ? '⚡ Advertencia: Desgaste irregular entre puntos.'
          : '✓ Cuchilla registrada correctamente.';
      showToast(statusMsg, calc.status === 'ok' ? 'ok' : 'error');
    }

    /* ==============================================================
       FUNCIÓN: deleteBlade
       Elimina una cuchilla del registro por su índice.
       @param {number} index — Posición en el array del molino
       ============================================================== */
    function deleteBlade(index) {
      if (!confirm(`¿Eliminar la cuchilla "${data[currentMill][index].id}"?`)) return;
      data[currentMill].splice(index, 1);
      saveToStorage();
      renderSummary();
      renderTable();
      renderChart();
    }

    /* ==============================================================
       FUNCIÓN: renderTable
       Genera las filas de la tabla con todos los registros del molino activo.
       ============================================================== */
    function renderTable() {
      const tbody      = document.getElementById('blade-table-body');
      const emptyState = document.getElementById('empty-state');
      const blades     = sortBladesByDate(data[currentMill]);

      if (blades.length === 0) {
        tbody.innerHTML = '';
        emptyState.style.display = 'block';
        return;
      }

      emptyState.style.display = 'none';

      // Mapeo de estado a etiqueta de badge
      const statusLabel = { ok: 'OK', warn: 'Irregular', danger: 'Descarte' };

      tbody.innerHTML = blades.map((b, i) => `
        <tr>
          <td style="color:var(--text-muted)">${i + 1}</td>
          <td style="color:var(--accent);font-weight:500">${b.id}</td>
          <td style="color:var(--text-muted)">${b.date}</td>
          <td>${b.a.toFixed(2)}</td>
          <td>${b.b.toFixed(2)}</td>
          <td>${b.c.toFixed(2)}</td>
          <td>${b.avg.toFixed(3)}</td>
          <td style="color:var(--text-primary)">${b.avgMm.toFixed(2)}</td>
          <td style="color:${b.wearAvgMm > 0 ? 'var(--danger)' : 'var(--ok)'}">${b.wearAvgMm.toFixed(2)}</td>
          <td style="color:${b.variation > THRESHOLDS.MAX_VARIATION_MM ? '#ffc340' : 'var(--ok)'}">${b.variation.toFixed(2)}</td>
          <td><span class="badge ${b.status}">${statusLabel[b.status]}</span></td>
          <td>
            <button class="btn-del" onclick="deleteBlade(${i})" title="Eliminar cuchilla" aria-label="Eliminar ${b.id}">✕</button>
          </td>
        </tr>
      `).join('');
    }

    /* ==============================================================
       FUNCIÓN: renderSummary
       Calcula y muestra el panel de resumen estadístico de la sesión.
       ============================================================== */
    function renderSummary() {
      const blades  = sortBladesByDate(data[currentMill]);
      const grid    = document.getElementById('summary-grid');
      const mill    = MILLS[currentMill];

      if (blades.length === 0) {
        grid.innerHTML = `
          <div class="summary-card"><div class="s-label">Total registradas</div><div class="s-value neutral">0</div></div>
          <div class="summary-card"><div class="s-label">Desgaste prom. general</div><div class="s-value neutral">—</div></div>
          <div class="summary-card"><div class="s-label">Mayor desgaste</div><div class="s-value neutral">—</div></div>
          <div class="summary-card"><div class="s-label">En descarte</div><div class="s-value neutral">—</div></div>
          <div class="summary-card"><div class="s-label">Con irregularidad</div><div class="s-value neutral">—</div></div>
        `;
        return;
      }

      const total    = blades.length;
      const avgWear  = blades.reduce((s, b) => s + b.wearAvgMm, 0) / total;
      const maxWear  = Math.max(...blades.map(b => b.wearAvgMm));
      const nDanger  = blades.filter(b => b.status === 'danger').length;
      const nWarn    = blades.filter(b => b.status === 'warn').length;

      // Clase de color para el desgaste promedio
      const avgClass = avgWear > (mill.anchoCm * 10 * THRESHOLDS.MAX_WEAR_PCT / 100 * 0.75)
        ? 'danger' : avgWear > 0 ? 'warn' : 'ok';

      grid.innerHTML = `
        <div class="summary-card">
          <div class="s-label">Total registradas</div>
          <div class="s-value neutral">${total}<span style="font-size:.8rem;color:var(--text-muted)"> / 30</span></div>
        </div>
        <div class="summary-card">
          <div class="s-label">Desgaste prom. general</div>
          <div class="s-value ${avgClass}">${avgWear.toFixed(2)}</div>
          <div class="s-sub">mm promedio entre todas</div>
        </div>
        <div class="summary-card">
          <div class="s-label">Mayor desgaste</div>
          <div class="s-value danger">${maxWear.toFixed(2)}</div>
          <div class="s-sub">mm en una cuchilla</div>
        </div>
        <div class="summary-card">
          <div class="s-label">En descarte</div>
          <div class="s-value ${nDanger > 0 ? 'danger' : 'ok'}">${nDanger}</div>
          <div class="s-sub">cuchilla${nDanger !== 1 ? 's' : ''} con desgaste &gt;${THRESHOLDS.MAX_WEAR_PCT}%</div>
        </div>
        <div class="summary-card">
          <div class="s-label">Con irregularidad</div>
          <div class="s-value ${nWarn > 0 ? 'warn' : 'ok'}">${nWarn}</div>
          <div class="s-sub">variación &gt;${THRESHOLDS.MAX_VARIATION_MM} mm</div>
        </div>
      `;
    }

    /* ==============================================================
       FUNCIÓN: renderChart
       Genera un gráfico de barras SVG con el desgaste promedio
       de cada cuchilla registrada en el molino activo.
       ============================================================== */
    function renderChart() {
      const svg    = document.getElementById('chart-svg');
      const blades = sortBladesByDate(data[currentMill]);
      const mill   = MILLS[currentMill];

      if (blades.length === 0) {
        svg.innerHTML = `<text x="50%" y="50%" text-anchor="middle" fill="#3e4455" font-family="monospace" font-size="12">Sin datos para graficar</text>`;
        svg.setAttribute('height', '80');
        return;
      }

      // Dimensiones del gráfico
      const paddingLeft = 50;
      const paddingRight = 20;
      const paddingTop = 20;
      const paddingBottom = 40;
      const barWidth = Math.max(24, Math.min(60, (Math.max(600, blades.length * 60) - paddingLeft - paddingRight) / blades.length - 8));
      const chartWidth = Math.max(600, blades.length * (barWidth + 10) + paddingLeft + paddingRight);
      const chartHeight = 180;
      const plotHeight = chartHeight - paddingTop - paddingBottom;

      // Límite de descarte en mm
      const discardMm = mill.anchoCm * 10 * THRESHOLDS.MAX_WEAR_PCT / 100;
      const maxVal = Math.max(discardMm * 1.2, Math.max(...blades.map(b => b.wearAvgMm)) * 1.2, 2);

      svg.setAttribute('width', chartWidth);
      svg.setAttribute('height', chartHeight);
      svg.setAttribute('viewBox', `0 0 ${chartWidth} ${chartHeight}`);

      let bars = '';

      blades.forEach((b, i) => {
        const x = paddingLeft + i * (barWidth + 10);
        const barH = Math.max(2, (b.wearAvgMm / maxVal) * plotHeight);
        const y = paddingTop + plotHeight - barH;

        // Color de barra según estado
        const fillColor = b.status === 'danger' ? '#e84040'
          : b.status === 'warn' ? '#f0a500' : '#2ec97e';

        bars += `
          <!-- Barra de desgaste para cuchilla ${b.id} -->
          <rect
            x="${x}" y="${y}"
            width="${barWidth}" height="${barH}"
            fill="${fillColor}" rx="2" opacity="0.85"
          />
          <!-- Valor numérico encima de la barra -->
          <text
            x="${x + barWidth / 2}" y="${y - 4}"
            text-anchor="middle"
            fill="${fillColor}"
            font-size="9"
            font-family="monospace"
          >${b.wearAvgMm.toFixed(1)}</text>
          <!-- Etiqueta ID de la cuchilla -->
          <text
            x="${x + barWidth / 2}" y="${chartHeight - paddingBottom + 14}"
            text-anchor="middle"
            fill="#6b7285"
            font-size="9"
            font-family="monospace"
          >${b.id}</text>
        `;
      });

      // Línea de descarte horizontal
      const discardY = paddingTop + plotHeight - (discardMm / maxVal) * plotHeight;
      const axisLabels = [0, 0.25, 0.5, 0.75, 1].map(f => {
        const val = (maxVal * f).toFixed(1);
        const y = paddingTop + plotHeight - f * plotHeight;
        return `
          <line x1="${paddingLeft - 5}" y1="${y}" x2="${chartWidth - paddingRight}" y2="${y}" stroke="#2a2f3a" stroke-width="0.5"/>
          <text x="${paddingLeft - 8}" y="${y + 3}" text-anchor="end" fill="#3e4455" font-size="8" font-family="monospace">${val}</text>
        `;
      }).join('');

      svg.innerHTML = `
        ${axisLabels}
        <!-- Línea de descarte -->
        <line x1="${paddingLeft}" y1="${discardY}" x2="${chartWidth - paddingRight}" y2="${discardY}"
          stroke="#e84040" stroke-width="1" stroke-dasharray="5,3"/>
        <text x="${paddingLeft + 4}" y="${discardY - 4}" fill="#e84040" font-size="8" font-family="monospace">Descarte (${discardMm.toFixed(1)}mm)</text>
        <!-- Barras -->
        ${bars}
        <!-- Eje Y: etiqueta -->
        <text x="10" y="${paddingTop + plotHeight / 2}" text-anchor="middle" fill="#3e4455" font-size="8" font-family="monospace"
          transform="rotate(-90 10 ${paddingTop + plotHeight / 2})">Desgaste (mm)</text>
      `;
    }

    /* ==============================================================
       FUNCIÓN: exportCSV
       Genera y descarga un archivo CSV con todos los registros
       del molino activo.
       ============================================================== */
    function exportCSV() {
      const blades = sortBladesByDate(data[currentMill]);

      if (blades.length === 0) {
        showToast('No hay datos para exportar.', 'error');
        return;
      }

      // Encabezados del CSV
      const headers = [
        'N°', 'ID', 'Fecha', 'Molino',
        'Pto.A (cm)', 'Pto.B (cm)', 'Pto.C (cm)',
        'Promedio (cm)', 'Promedio (mm)',
        'Desgaste prom. (mm)', 'Variación (mm)',
        'Desgaste (%)', 'Estado'
      ];

      const statusLabel = { ok: 'OK', warn: 'Irregular', danger: 'Descarte' };

      // Filas de datos
      const rows = blades.map((b, i) => [
        i + 1, b.id, b.date, currentMill,
        b.a.toFixed(2), b.b.toFixed(2), b.c.toFixed(2),
        b.avg.toFixed(3), b.avgMm.toFixed(2),
        b.wearAvgMm.toFixed(2), b.variation.toFixed(2),
        b.wearPct.toFixed(1), statusLabel[b.status]
      ]);

      const csvContent = [headers, ...rows]
        .map(row => row.join(','))
        .join('\n');

      // Crear y descargar el archivo
      const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
      const url  = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href     = url;
      link.download = `CrepCalc_${currentMill}_${new Date().toISOString().slice(0,10)}.csv`;
      link.click();
      URL.revokeObjectURL(url);

      showToast(`CSV exportado: ${blades.length} cuchilla${blades.length !== 1 ? 's' : ''}.`, 'ok');
    }

    /* ==============================================================
       FUNCIÓN: showToast
       Muestra una notificación temporal en la esquina inferior derecha.
       @param {string} msg     — Mensaje a mostrar
       @param {string} type    — 'ok' | 'error' | 'warn'
       ============================================================== */
    let toastTimer = null;

    function showToast(msg, type = 'ok') {
      const toast = document.getElementById('toast');
      toast.textContent = msg;
      toast.className = `show ${type === 'ok' ? 'toast-ok' : type === 'error' ? 'toast-error' : ''}`;

      if (toastTimer) clearTimeout(toastTimer);
      toastTimer = setTimeout(() => {
        toast.classList.remove('show');
      }, 3500);
    }

    /* ==============================================================
       INICIALIZACIÓN
       Registra los event listeners de los botones de molino
       y renderiza la UI inicial con el molino por defecto (PM2).
       ============================================================== */
    document.querySelectorAll('.mill-btn').forEach(btn => {
      btn.addEventListener('click', () => selectMill(btn.dataset.mill));
    });

    // Permitir agregar cuchilla con Enter en los inputs
    ['input-date', 'input-a', 'input-b', 'input-c', 'input-id'].forEach(id => {
      document.getElementById(id).addEventListener('keydown', e => {
        if (e.key === 'Enter') addBlade();
      });
    });

    document.getElementById('input-date').value = getTodayInputValue();

    // Render inicial
    selectMill('PM2');