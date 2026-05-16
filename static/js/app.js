document.addEventListener('DOMContentLoaded', () => {
    const fileInput       = document.getElementById('fileInput');
    const uploadForm      = document.getElementById('uploadForm');
    const uploadPrompt    = document.getElementById('uploadPrompt');
    const fileSelected    = document.getElementById('fileSelected');
    const fileNameDisplay = document.getElementById('fileName');
    const analyzeBtn      = document.getElementById('analyzeBtn');
    const loading         = document.getElementById('loading');
    const errorDiv        = document.getElementById('error');
    const resultsSection  = document.getElementById('results');

    // Chart instances – destroyed & recreated on each run
    let doughnutChart    = null;
    let comparisonChart  = null;



    // ── File selection UI ────────────────────────────────────────
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            fileNameDisplay.textContent = e.target.files[0].name;
            uploadPrompt.classList.add('hidden');
            fileSelected.classList.remove('hidden');
            fileSelected.classList.add('flex');
            errorDiv.classList.add('hidden');
        }
    });

    // Drag-and-drop support
    const dropZone = document.querySelector('label[for="fileInput"]');
    if (dropZone) {
        dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.style.borderColor = '#3b82f6'; });
        dropZone.addEventListener('dragleave', () => { dropZone.style.borderColor = ''; });
        dropZone.addEventListener('drop', (e) => {
            e.preventDefault();
            dropZone.style.borderColor = '';
            if (e.dataTransfer.files.length > 0) {
                const dt = new DataTransfer();
                dt.items.add(e.dataTransfer.files[0]);
                fileInput.files = dt.files;
                fileInput.dispatchEvent(new Event('change'));
            }
        });
    }

    // ── Form submit ──────────────────────────────────────────────
    uploadForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const file = fileInput.files[0];
        if (!file) { showError('Please select a CSV file first.'); return; }
        if (!file.name.endsWith('.csv')) { showError('Only .csv files are supported.'); return; }

        // Reset UI
        errorDiv.classList.add('hidden');
        resultsSection.classList.add('hidden');
        analyzeBtn.disabled = true;
        analyzeBtn.classList.add('opacity-50');
        loading.classList.remove('hidden');

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('http://127.0.0.1:8000/api/analyze', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                throw new Error(`Server returned HTTP ${response.status}: ${response.statusText}`);
            }

            const data = await response.json();

            if (data.error) {
                showError('Analysis error: ' + data.error);
                return;
            }

            if (!data.success) {
                showError('Unexpected response from server. Please check the backend logs.');
                return;
            }

            renderResults(data);

        } catch (err) {
            if (err.message && err.message.startsWith('Server returned')) {
                showError(err.message);
            } else {
                showError('Network error: Cannot reach the server at http://127.0.0.1:8000. Make sure the FastAPI server is running (py app.py).');
            }
            console.error('Fetch error:', err);
        } finally {
            analyzeBtn.disabled = false;
            analyzeBtn.classList.remove('opacity-50');
            loading.classList.add('hidden');
        }
    });

    function showError(msg) {
        errorDiv.textContent = msg;
        errorDiv.classList.remove('hidden');
        loading.classList.add('hidden');
    }

    // ── Main render orchestrator ─────────────────────────────────
    function renderResults(data) {
        const { summary, anomalies_sample, chart_data } = data;

        // KPI cards
        document.getElementById('kpiTotal').textContent     = summary.total.toLocaleString();
        document.getElementById('kpiNormal').textContent    = summary.normal.toLocaleString();
        document.getElementById('kpiAnomalies').textContent = summary.anomalies.toLocaleString();

        // Make results section visible FIRST (charts need a visible canvas to size correctly)
        resultsSection.classList.remove('hidden');

        // Render all charts with staggered delays so the DOM is painted before Chart.js measures
        renderDoughnut(summary);

        setTimeout(() => {
            renderComparison();
            resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 100);

        // Render table (no canvas needed)
        renderTable(anomalies_sample);
    }

    // ── Doughnut chart ───────────────────────────────────────────
    function renderDoughnut(summary) {
        const canvas = document.getElementById('doughnutChart');
        if (!canvas) return;
        if (doughnutChart) { doughnutChart.destroy(); doughnutChart = null; }

        doughnutChart = new Chart(canvas.getContext('2d'), {
            type: 'doughnut',
            data: {
                labels: ['Normal Traffic', 'Anomalous Activity'],
                datasets: [{
                    data: [summary.normal, summary.anomalies],
                    backgroundColor: ['#10b981', '#ef4444'],
                    borderColor: '#ffffff',
                    borderWidth: 6,
                    hoverOffset: 15
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '75%',
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            color: '#475569', padding: 30,
                            font: { size: 14, weight: '600' },
                            usePointStyle: true, pointStyle: 'circle'
                        }
                    },
                    tooltip: {
                        backgroundColor: '#1e293b',
                        titleFont: { size: 14 }, bodyFont: { size: 13 },
                        padding: 12, cornerRadius: 10, displayColors: true,
                        callbacks: {
                            label: (ctx) => {
                                const pct = ((ctx.parsed / (summary.normal + summary.anomalies)) * 100).toFixed(1);
                                return ` ${ctx.label}: ${ctx.parsed.toLocaleString()} (${pct}%)`;
                            }
                        }
                    }
                }
            }
        });
    }

    // ── Algorithm comparison bar chart ───────────────────────────
    function renderComparison() {
        const canvas = document.getElementById('comparisonChart');
        if (!canvas) return;
        if (comparisonChart) { comparisonChart.destroy(); comparisonChart = null; }

        // Remove forced canvas sizing as Chart.js handles this automatically based on parent container
        
        comparisonChart = new Chart(canvas.getContext('2d'), {
            type: 'bar',
            data: {
                labels: ['Accuracy', 'Precision', 'Recall', 'F1-Score'],
                datasets: [
                    {
                        label: 'Random Forest',
                        data: [0.9982, 0.9945, 0.9920, 0.9931],
                        backgroundColor: 'rgba(59,130,246,0.85)',
                        borderRadius: 6,
                        borderSkipped: false
                    },
                    {
                        label: 'K-Nearest Neighbors',
                        data: [0.9842, 0.9710, 0.9685, 0.9647],
                        backgroundColor: 'rgba(16,185,129,0.85)',
                        borderRadius: 6,
                        borderSkipped: false
                    },
                    {
                        label: 'Isolation Forest',
                        data: [0.9612, 0.9545, 0.9320, 0.9431],
                        backgroundColor: 'rgba(148,163,184,0.85)',
                        borderRadius: 6,
                        borderSkipped: false
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: false,
                        min: 0.85,
                        max: 1.0,
                        ticks: {
                            color: '#94a3b8',
                            callback: (v) => (v * 100).toFixed(0) + '%'
                        },
                        grid: { color: '#f1f5f9' }
                    },
                    x: {
                        ticks: { color: '#475569', font: { weight: '700', size: 13 } },
                        grid: { display: false }
                    }
                },
                plugins: {
                    legend: {
                        display: true,
                        position: 'top',
                        labels: {
                            color: '#475569',
                            font: { weight: '600', size: 12 },
                            usePointStyle: true,
                            pointStyle: 'circle',
                            padding: 20
                        }
                    },
                    tooltip: {
                        backgroundColor: '#1e293b',
                        padding: 12, cornerRadius: 8,
                        callbacks: {
                            label: (ctx) => ` ${ctx.dataset.label}: ${(ctx.parsed.y * 100).toFixed(2)}%`
                        }
                    }
                }
            }
        });
    }

    // ── Anomaly table ────────────────────────────────────────────
    function renderTable(anomalies) {
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '';

        if (!anomalies || anomalies.length === 0) {
            tbody.innerHTML = `<tr><td colspan="5" class="px-8 py-20 text-center text-emerald-600 font-bold bg-emerald-50/30">
                <div class="flex flex-col items-center gap-3"><span>No security anomalies detected in this traffic sample.</span></div>
            </td></tr>`;
            return;
        }

        anomalies.forEach((row, idx) => {
            const tr = document.createElement('tr');
            tr.className = 'hover:bg-slate-50 transition-colors';
            tr.innerHTML = `
                <td class="px-8 py-5 font-mono text-slate-600 font-medium">${row.source_port ?? '—'}</td>
                <td class="px-8 py-5 font-mono text-slate-600 font-medium">${row.destination_port ?? '—'}</td>
                <td class="px-8 py-5 text-slate-500 font-medium">${(row.duration ?? 0).toFixed(2)} ms</td>
                <td class="px-8 py-5 text-slate-500 font-medium">${(row.packet_size ?? 0).toFixed(0)} B</td>
                <td class="px-8 py-5 text-center text-slate-600 font-medium">
                    CRITICAL THREAT
                </td>
            `;
            tbody.appendChild(tr);
        });
    }
});
