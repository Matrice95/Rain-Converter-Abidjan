#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Interface Web Flask pour le Convertisseur Pluviométrique Abidjan
"""

from flask import Flask, request, jsonify, render_template_string
import sys
import os
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
from scenarios import ConvertisseurPluvioAbidjan, ProcesseurGrib2

app = Flask(__name__)

SHAPEFILE_COMMUNES = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    'limite Abj', 'Commune Abidjan.shp'
)

HTML_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Convertisseur Pluviométrique – Abidjan</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap"/>
    <style>
        :root {
            --bg: #0f1117;
            --surface: #1a1d27;
            --surface2: #21253a;
            --border: #2e3250;
            --accent: #4f8ef7;
            --accent2: #7c5ce9;
            --green: #00c58e;
            --yellow: #f5c518;
            --orange: #ff8c42;
            --red: #e84545;
            --critical: #b500ff;
            --text: #e2e8f0;
            --muted: #7a829e;
            --radius: 12px;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: 'Inter', sans-serif;
            background: var(--bg);
            color: var(--text);
            min-height: 100vh;
        }

        /* ── HEADER ── */
        header {
            background: linear-gradient(135deg, #1a1d27 0%, #12152b 100%);
            border-bottom: 1px solid var(--border);
            padding: 20px 40px;
            display: flex;
            align-items: center;
            gap: 18px;
        }
        .logo-icon {
            width: 46px; height: 46px;
            background: linear-gradient(135deg, var(--accent), var(--accent2));
            border-radius: 12px;
            display: flex; align-items: center; justify-content: center;
            font-size: 22px;
        }
        header h1 { font-size: 1.35rem; font-weight: 700; letter-spacing: -0.3px; }
        header p  { font-size: 0.78rem; color: var(--muted); margin-top: 2px; }
        .badge {
            margin-left: auto;
            background: rgba(79,142,247,0.12);
            border: 1px solid rgba(79,142,247,0.3);
            color: var(--accent);
            padding: 5px 14px;
            border-radius: 20px;
            font-size: 0.73rem;
            font-weight: 600;
            letter-spacing: 0.5px;
        }

        /* ── LAYOUT ── */
        .main { display: grid; grid-template-columns: 380px 1fr; gap: 0; height: calc(100vh - 87px); }

        /* ── SIDEBAR ── */
        aside {
            background: var(--surface);
            border-right: 1px solid var(--border);
            padding: 28px 24px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 22px;
        }
        .section-title {
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 1.2px;
            text-transform: uppercase;
            color: var(--muted);
            margin-bottom: 12px;
        }
        .form-group { display: flex; flex-direction: column; gap: 7px; }
        .form-group label { font-size: 0.82rem; font-weight: 500; color: var(--text); }
        .form-group small { font-size: 0.72rem; color: var(--muted); }
        input[type=number], select {
            background: var(--surface2);
            border: 1px solid var(--border);
            border-radius: 8px;
            color: var(--text);
            padding: 10px 14px;
            font-size: 0.88rem;
            font-family: 'Inter', sans-serif;
            transition: border 0.2s;
            width: 100%;
        }
        input[type=number]:focus, select:focus {
            outline: none;
            border-color: var(--accent);
        }
        .btn-run {
            background: linear-gradient(135deg, var(--accent), var(--accent2));
            border: none;
            border-radius: 10px;
            color: #fff;
            font-weight: 700;
            font-size: 0.95rem;
            padding: 14px;
            cursor: pointer;
            transition: opacity 0.2s, transform 0.1s;
            letter-spacing: 0.3px;
        }
        .btn-run:hover { opacity: 0.88; transform: translateY(-1px); }
        .btn-run:active { transform: translateY(0); }
        .btn-run:disabled { opacity: 0.45; cursor: not-allowed; }

        /* ── RIGHT PANEL ── */
        .right {
            display: grid;
            grid-template-rows: auto 1fr;
            overflow: hidden;
        }

        /* ── RESULTS ── */
        .results-bar {
            background: var(--surface);
            border-bottom: 1px solid var(--border);
            padding: 20px 28px;
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 16px;
        }
        .result-card {
            background: var(--surface2);
            border: 1px solid var(--border);
            border-radius: var(--radius);
            padding: 14px 18px;
            transition: border-color 0.3s;
        }
        .result-card.highlight { border-color: var(--accent); }
        .result-card .label { font-size: 0.7rem; color: var(--muted); font-weight: 600; letter-spacing: 0.5px; text-transform: uppercase; }
        .result-card .value { font-size: 1.6rem; font-weight: 700; margin-top: 4px; line-height: 1; }
        .result-card .unit  { font-size: 0.72rem; color: var(--muted); margin-top: 3px; }

        .alert-banner {
            background: var(--surface);
            border-bottom: 1px solid var(--border);
            padding: 14px 28px;
            display: flex;
            align-items: center;
            gap: 16px;
            flex-wrap: wrap;
        }
        .alert-pill {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 7px 16px;
            border-radius: 20px;
            font-weight: 700;
            font-size: 0.82rem;
            letter-spacing: 0.3px;
        }
        .alert-pill.vert    { background: rgba(0,197,142,0.15); color: var(--green);    border: 1px solid rgba(0,197,142,0.4); }
        .alert-pill.jaune   { background: rgba(245,197,24,0.15); color: var(--yellow);  border: 1px solid rgba(245,197,24,0.4); }
        .alert-pill.orange  { background: rgba(255,140,66,0.15); color: var(--orange);  border: 1px solid rgba(255,140,66,0.4); }
        .alert-pill.rouge   { background: rgba(232,69,69,0.15);  color: var(--red);     border: 1px solid rgba(232,69,69,0.4); }
        .alert-pill.critique{ background: rgba(181,0,255,0.15);  color: var(--critical);border: 1px solid rgba(181,0,255,0.4); }

        .alert-scenario { font-size: 0.88rem; color: var(--text); }
        .alert-reco { font-size: 0.78rem; color: var(--muted); }
        .alert-zones-list { display: flex; gap: 8px; flex-wrap: wrap; }
        .zone-chip {
            background: rgba(79,142,247,0.1);
            border: 1px solid rgba(79,142,247,0.25);
            color: var(--accent);
            padding: 3px 10px;
            border-radius: 12px;
            font-size: 0.72rem;
            font-weight: 500;
        }

        /* ── MAP SECTION ── */
        .map-wrapper { display: grid; grid-template-rows: auto 1fr; overflow: hidden; }
        .map-header {
            padding: 10px 28px;
            background: var(--surface);
            border-bottom: 1px solid var(--border);
            display: flex;
            align-items: center;
            justify-content: space-between;
            font-size: 0.78rem;
            color: var(--muted);
        }
        .map-header strong { color: var(--text); font-size: 0.85rem; }
        #map { width: 100%; height: 100%; }

        /* ── DETAILS PANEL ── */
        .details-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
            padding: 0 0 16px 0;
        }
        .detail-block {
            background: var(--surface2);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 14px 16px;
        }
        .detail-block h4 { font-size: 0.72rem; color: var(--muted); font-weight: 600; letter-spacing: 0.5px; text-transform: uppercase; margin-bottom: 8px; }
        .detail-row { display: flex; justify-content: space-between; align-items: baseline; margin-top: 5px; }
        .detail-row .dk { font-size: 0.78rem; color: var(--muted); }
        .detail-row .dv { font-size: 0.82rem; font-weight: 600; color: var(--text); }

        .placeholder {
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            height: 100%;
            color: var(--muted);
            gap: 12px;
            font-size: 0.88rem;
        }
        .placeholder .icon { font-size: 3rem; opacity: 0.3; }

        /* ── SPINNER ── */
        .spinner {
            width: 28px; height: 28px;
            border: 3px solid rgba(79,142,247,0.2);
            border-top-color: var(--accent);
            border-radius: 50%;
            animation: spin 0.7s linear infinite;
        }
        @keyframes spin { to { transform: rotate(360deg); } }

        /* ── METADATA ── */
        .meta-row { display: flex; justify-content: space-between; font-size: 0.76rem; color: var(--muted); padding: 4px 0; border-bottom: 1px solid var(--border); }
        .meta-row:last-child { border: none; }
        .meta-row span:last-child { color: var(--text); font-weight: 500; text-align: right; max-width: 60%; }

        /* ── SCROLL ── */
        aside::-webkit-scrollbar { width: 5px; }
        aside::-webkit-scrollbar-track { background: transparent; }
        aside::-webkit-scrollbar-thumb { background: var(--border); border-radius: 4px; }

        /* ── MODE TABS ── */
        .mode-tabs {
            display: flex;
            gap: 0;
            background: var(--surface2);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 4px;
            margin-bottom: 4px;
        }
        .tab-btn {
            flex: 1;
            background: transparent;
            border: none;
            border-radius: 7px;
            color: var(--muted);
            font-size: 0.78rem;
            font-weight: 600;
            padding: 8px 6px;
            cursor: pointer;
            transition: all 0.2s;
            font-family: 'Inter', sans-serif;
            letter-spacing: 0.3px;
        }
        .tab-btn.active {
            background: var(--accent);
            color: #fff;
        }
        .tab-btn:hover:not(.active) { color: var(--text); }

        /* ── UPLOAD ZONE ── */
        .upload-zone {
            border: 2px dashed var(--border);
            border-radius: var(--radius);
            padding: 22px 16px;
            text-align: center;
            cursor: pointer;
            transition: border-color 0.2s, background 0.2s;
            position: relative;
        }
        .upload-zone:hover, .upload-zone.drag-over {
            border-color: var(--accent);
            background: rgba(79,142,247,0.05);
        }
        .upload-zone input[type=file] {
            position: absolute; inset: 0; opacity: 0; cursor: pointer; width: 100%; height: 100%;
        }
        .upload-zone .upload-icon { font-size: 2rem; opacity: 0.5; display: block; margin-bottom: 8px; }
        .upload-zone .upload-label { font-size: 0.82rem; color: var(--muted); }
        .upload-zone .file-chosen { font-size: 0.78rem; color: var(--accent); margin-top: 6px; font-weight: 600; }

        /* ── HEATMAP LEGEND ── */
        .heatmap-legend {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            padding: 10px 28px;
            background: var(--surface);
            border-bottom: 1px solid var(--border);
            font-size: 0.72rem;
            align-items: center;
        }
        .legend-label { color: var(--muted); font-weight: 600; margin-right: 4px; }
        .legend-item {
            display: flex; align-items: center; gap: 5px;
        }
        .legend-dot {
            width: 12px; height: 12px; border-radius: 50%;
        }

        /* ── COMMUNE LABELS ── */
        .commune-label {
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: #fff;
            font-size: 0.62rem;
            font-weight: 800;
            letter-spacing: 0.8px;
            text-transform: uppercase;
            text-shadow: 0 0 5px rgba(0,0,0,1), 0 0 5px rgba(0,0,0,1);
            pointer-events: none;
            white-space: nowrap;
        }
        .commune-label::before { display: none !important; }

        /* ── RESPONSIVE ── */
        @media (max-width: 900px) {
            .main { grid-template-columns: 1fr; grid-template-rows: auto 1fr; }
            .results-bar { grid-template-columns: repeat(2, 1fr); }
            aside { border-right: none; border-bottom: 1px solid var(--border); }
        }
    </style>
</head>
<body>

<header>
    <div class="logo-icon">🌧</div>
    <div>
        <h1>Convertisseur Pluviométrique – Abidjan</h1>
        <p>Données IRD / SODEXAM · Station Port-Bouët · 1961–2014</p>
    </div>
    <span class="badge">Côte d'Ivoire · Hydrométéorologie</span>
</header>

<div class="main">
    <!-- ─── SIDEBAR ─── -->
    <aside>
        <!-- Mode tabs -->
        <div>
            <p class="section-title">Mode d'analyse</p>
            <div class="mode-tabs">
                <button class="tab-btn active" id="tabPoint" onclick="switchTab('point')">📍 Point unique</button>
                <button class="tab-btn" id="tabGrid" onclick="switchTab('grid')">🗺 Grille GRIB2</button>
            </div>
        </div>

        <!-- ── PANEL POINT UNIQUE ── -->
        <div id="panelPoint">
            <p class="section-title">Paramètres d'entrée</p>
            <div style="display:flex;flex-direction:column;gap:16px;">
                <div class="form-group">
                    <label>Cumul de pluie (mm)</label>
                    <input type="number" id="cumul" value="80" min="0" step="0.1" placeholder="ex: 80"/>
                    <small>Précipitation totale observée</small>
                </div>
                <div class="form-group">
                    <label>Durée d'observation</label>
                    <select id="duree">
                        <option value="3">3 heures</option>
                        <option value="6" selected>6 heures</option>
                        <option value="9">9 heures</option>
                        <option value="12">12 heures</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Période de retour (ans)</label>
                    <input type="number" id="periode" value="10" min="1" max="1000" step="1" placeholder="ex: 10"/>
                    <small>1 à 1000 ans (interpolation logarithmique)</small>
                </div>
            </div>
            <button class="btn-run" id="btnRun" onclick="runConversion()" style="margin-top:16px;">
                ⚡ Lancer l'analyse
            </button>
        </div>

        <!-- ── PANEL GRIB2 ── -->
        <div id="panelGrid" style="display:none;">
            <p class="section-title">Paramètres grille</p>
            <div style="display:flex;flex-direction:column;gap:16px;">
                <div class="form-group">
                    <label>Fichier GRIB2</label>
                    <div class="upload-zone" id="uploadZone">
                        <input type="file" id="gribFile" accept=".grib,.grib2,.grb,.grb2,*" onchange="onFileChosen(this)"/>
                        <span class="upload-icon">📂</span>
                        <div class="upload-label">Glisser-déposer ou cliquer pour choisir<br/><small style="font-size:0.68rem">.grib / .grib2 (ex: gfs.t18z.pgrb2.*)</small></div>
                        <div class="file-chosen" id="fileChosen" style="display:none;"></div>
                    </div>
                </div>
                <div class="form-group">
                    <label>Cumul temporel du fichier</label>
                    <select id="dureeGrid">
                        <option value="3">3 heures</option>
                        <option value="6" selected>6 heures</option>
                        <option value="9">9 heures</option>
                        <option value="12">12 heures</option>
                    </select>
                    <small>Durée de cumul que représente le champ de précipitation</small>
                </div>
                <div class="form-group">
                    <label>Période de retour de référence (ans)</label>
                    <input type="number" id="periodeGrid" value="10" min="1" max="1000" step="1" placeholder="ex: 10"/>
                </div>
            </div>
            <button class="btn-run" id="btnGrib" onclick="runGrib()" style="margin-top:16px;">
                🌐 Calculer la grille
            </button>
            <!-- Stats grille -->
            <div id="gribStats" style="display:none;margin-top:18px;">
                <p class="section-title">Résumé grille</p>
                <div id="gribStatsContent"></div>
            </div>
        </div>

        <!-- Details techniques (si résultat) -->
        <div id="detailsPanel" style="display:none;">
            <p class="section-title">Détails techniques</p>
            <div class="details-grid" id="detailsGrid"></div>
        </div>

        <!-- Metadata -->
        <div id="metaPanel" style="display:none;">
            <p class="section-title">Métadonnées</p>
            <div id="metaGrid"></div>
        </div>
    </aside>

    <!-- ─── RIGHT PANEL ─── -->
    <div class="right">
        <!-- Résultats en cards -->
        <div id="resultsBar" style="display:none;">
            <div class="results-bar" id="cardsRow"></div>
            <div class="alert-banner" id="alertBanner"></div>
        </div>

        <!-- Légende heatmap grille (masquée par défaut) -->
        <div id="heatmapLegend" class="heatmap-legend" style="display:none;">
            <span class="legend-label">Niveau d'alerte :</span>
            <div class="legend-item"><div class="legend-dot" style="background:#00c58e"></div><span style="color:#00c58e">Vigilance verte (≤30 mm/h)</span></div>
            <div class="legend-item"><div class="legend-dot" style="background:#f5c518"></div><span style="color:#f5c518">Vigilance jaune (≤50 mm/h)</span></div>
            <div class="legend-item"><div class="legend-dot" style="background:#ff8c42"></div><span style="color:#ff8c42">Vigilance orange (≤80 mm/h)</span></div>
            <div class="legend-item"><div class="legend-dot" style="background:#e84545"></div><span style="color:#e84545">Vigilance rouge (≤120 mm/h)</span></div>
            <div class="legend-item"><div class="legend-dot" style="background:#b500ff"></div><span style="color:#b500ff">Critique (&gt;120 mm/h)</span></div>
        </div>

        <!-- Placeholder initial -->
        <div id="placeholder" class="placeholder">
            <div class="icon">🗺</div>
            <div>Entrez vos paramètres et lancez l'analyse pour afficher la carte et les résultats.</div>
        </div>

        <!-- Map wrapper -->
        <div id="mapWrapper" class="map-wrapper" style="display:none;">
            <div class="map-header">
                <strong>Carte des zones à risque – Côte d'Ivoire / District d'Abidjan</strong>
                <span id="mapSubtitle">—</span>
            </div>
            <div id="map"></div>
        </div>
    </div>
</div>

<!-- Leaflet JS -->
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
// ── MAP INIT ──
let map = null;
let layerGroup = null;
let currentMode = 'point';  // 'point' or 'grid'
let communesLayer = null;
let communeLevels = {};     // { commune_name: niveau_alerte }
let communeStatsMap = {};   // { commune_name: full stats object }

function communeStyle(feature) {
    const nom = feature.properties.name;
    const niveau = communeLevels[nom];
    const col = niveau ? niveauColor(niveau) : 'transparent';
    return {
        fillColor: col,
        fillOpacity: niveau ? 0.38 : 0,
        color: '#ffffff',
        weight: 1.8,
        dashArray: '5,4'
    };
}

async function initCommunes() {
    if (communesLayer) return;
    try {
        const resp = await fetch('/api/communes');
        const geojson = await resp.json();
        communesLayer = L.geoJSON(geojson, {
            style: communeStyle,
            onEachFeature: function(feature, layer) {
                const props = feature.properties;
                const shortName = props.short_name || props.name;
                // Nom en label permanent centré
                layer.bindTooltip(shortName, {
                    permanent: true,
                    direction: 'center',
                    className: 'commune-label'
                }).openTooltip();
                // Clic → popup avec les stats
                layer.on('click', function(e) {
                    const nom = feature.properties.name;
                    const s = communeStatsMap[nom];
                    const niveau = communeLevels[nom];
                    if (!niveau && !s) return;
                    const col = niveau ? niveauColor(niveau) : '#7a829e';
                    const content = `
                        <div style="font-family:Inter,sans-serif;min-width:180px">
                            <div style="font-weight:700;margin-bottom:6px;font-size:0.88rem">${nom}</div>
                            ${niveau ? `<div style="color:${col};font-weight:600;margin-bottom:4px">${niveau}</div>` : ''}
                            ${s ? `<div style="font-size:0.78rem;color:#999">Intensité max : <b style="color:#e2e8f0">${s.intensite_max} mm/h</b></div>` : ''}
                            ${s ? `<div style="font-size:0.78rem;color:#999">Cumul max : <b style="color:#e2e8f0">${s.cumul_max_mm} mm</b></div>` : ''}
                            ${s ? `<div style="font-size:0.78rem;color:#999">Points de grille : <b style="color:#e2e8f0">${s.n_points}</b></div>` : ''}
                        </div>`;
                    L.popup({ maxWidth: 260 })
                     .setLatLng(e.latlng)
                     .setContent(content)
                     .openOn(map);
                });
            }
        }).addTo(map);
    } catch(e) {
        console.warn('Communes non disponibles:', e);
    }
}

function updateCommunesStyle(communesStats, uniformNiveau) {
    communeLevels = {};
    communeStatsMap = {};
    if (uniformNiveau && communesLayer) {
        // Mode point : même niveau pour toutes les communes
        communesLayer.eachLayer(function(layer) {
            communeLevels[layer.feature.properties.name] = uniformNiveau;
        });
    } else if (communesStats) {
        communesStats.forEach(c => {
            communeLevels[c.name] = c.niveau_alerte;
            communeStatsMap[c.name] = c;
        });
    }
    if (communesLayer) {
        communesLayer.setStyle(communeStyle);
        // Rouvrir les tooltips permanents (setStyle peut les fermer)
        communesLayer.eachLayer(l => { if (l.getTooltip && l.getTooltip()) l.openTooltip(); });
    }
}

function initMap() {
    if (map) return;
    map = L.map('map', { zoomControl: true, attributionControl: true });
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '© OpenStreetMap contributors © CARTO',
        maxZoom: 19
    }).addTo(map);
    map.setView([7.539989, -5.547080], 6.5); // Côte d'Ivoire
    layerGroup = L.layerGroup().addTo(map);
    initCommunes();
}

// ── TAB SWITCH ──
function switchTab(mode) {
    currentMode = mode;
    document.getElementById('panelPoint').style.display = mode === 'point' ? '' : 'none';
    document.getElementById('panelGrid').style.display  = mode === 'grid'  ? '' : 'none';
    document.getElementById('tabPoint').classList.toggle('active', mode === 'point');
    document.getElementById('tabGrid').classList.toggle('active', mode === 'grid');
    // Reset results
    document.getElementById('resultsBar').style.display = 'none';
    document.getElementById('heatmapLegend').style.display = 'none';
    document.getElementById('detailsPanel').style.display = 'none';
    document.getElementById('metaPanel').style.display = 'none';
    document.getElementById('placeholder').style.display = '';
    document.getElementById('mapWrapper').style.display = 'none';
    // Réinitialiser les couleurs des communes
    communeLevels = {};
    communeStatsMap = {};
    if (communesLayer) {
        communesLayer.setStyle(communeStyle);
        communesLayer.eachLayer(l => { if (l.getTooltip && l.getTooltip()) l.openTooltip(); });
    }
}

// ── FILE CHOSEN ──
function onFileChosen(input) {
    const el = document.getElementById('fileChosen');
    if (input.files && input.files[0]) {
        el.textContent = '✅ ' + input.files[0].name;
        el.style.display = 'block';
    }
}

// Drag & drop styling
const uz = document.getElementById('uploadZone');
if (uz) {
    uz.addEventListener('dragover', e => { e.preventDefault(); uz.classList.add('drag-over'); });
    uz.addEventListener('dragleave', () => uz.classList.remove('drag-over'));
    uz.addEventListener('drop', e => {
        e.preventDefault(); uz.classList.remove('drag-over');
        const inp = document.getElementById('gribFile');
        inp.files = e.dataTransfer.files;
        onFileChosen(inp);
    });
}

// ── ZONE DATA ──
// Coordonnées géographiques des zones inondables d'Abidjan et alentours
const ZONES = {
    "Adjamé centre":               { latlng: [5.3700, -4.0200], color: '#f5c518', r: 1400 },
    "Abobo quartiers précaires":   { latlng: [5.4200, -4.0300], color: '#f5c518', r: 2000 },
    "Yopougon zones basses":       { latlng: [5.3450, -4.0800], color: '#f5c518', r: 2200 },
    "Cocody Riviera":              { latlng: [5.3800, -3.9600], color: '#ff8c42', r: 1800 },
    "Marcory Zone 4":              { latlng: [5.3000, -3.9950], color: '#ff8c42', r: 1200 },
    "Treichville":                 { latlng: [5.2980, -4.0100], color: '#ff8c42', r: 1100 },
    "Koumassi":                    { latlng: [5.3050, -3.9750], color: '#ff8c42', r: 1300 },
    "Port-Bouët":                  { latlng: [5.2550, -3.9500], color: '#ff8c42', r: 1400 },
    "Tout le district":            { latlng: [5.3400, -4.0200], color: '#e84545', r: 5000 },
    "Évacuation Plateau":          { latlng: [5.3194, -4.0200], color: '#e84545', r: 1000 },
    "Fermeture autoroute du Nord": { latlng: [5.4700, -4.0000], color: '#e84545', r: 800  },
    "Quelques points bas - surveillance": { latlng: [5.3300, -4.0150], color: '#00c58e', r: 600 },
};

// Zones hors Abidjan (niveau état d'urgence)
const ZONES_NATIONALES = {
    "Paralysie totale":  { latlng: [5.3400, -4.0200], color: '#b500ff', r: 8000 },
    "État d'urgence":   { latlng: [5.3400, -4.0200], color: '#b500ff', r: 12000 },
};

function clearZones() {
    if (layerGroup) layerGroup.clearLayers();
}

function drawZones(zoneNames, niveau) {
    clearZones();
    const colors = {
        'VIGILANCE VERTE':  '#00c58e',
        'VIGILANCE JAUNE':  '#f5c518',
        'VIGILANCE ORANGE': '#ff8c42',
        'VIGILANCE ROUGE':  '#e84545',
        'CRITIQUE':         '#b500ff',
    };
    const col = colors[niveau] || '#4f8ef7';
    const allZones = {...ZONES, ...ZONES_NATIONALES};
    let bounds = [];

    zoneNames.forEach(name => {
        const z = allZones[name];
        if (!z) return;
        const circle = L.circle(z.latlng, {
            color: col,
            fillColor: col,
            fillOpacity: 0.25,
            weight: 2,
            radius: z.r
        }).addTo(layerGroup);

        const dot = L.circleMarker(z.latlng, {
            radius: 7,
            color: col,
            fillColor: col,
            fillOpacity: 0.9,
            weight: 2
        }).addTo(layerGroup);

        dot.bindTooltip(`<strong>${name}</strong><br/><span style="color:${col}">${niveau}</span>`, {
            permanent: false,
            className: 'leaflet-tooltip-dark'
        });

        bounds.push(z.latlng);
    });

    // Abidjan marker
    L.marker([5.3194, -4.0200], {
        icon: L.divIcon({
            html: `<div style="background:rgba(79,142,247,0.9);border:2px solid #fff;border-radius:50%;width:12px;height:12px;"></div>`,
            className: '',
            iconSize: [12,12],
            iconAnchor: [6,6]
        })
    }).addTo(layerGroup)
     .bindTooltip('Abidjan – Station Port-Bouët', {permanent: false});

    // Fit to bounds : zoom sur Abidjan d'abord, puis on recule si national
    if (niveau === 'CRITIQUE') {
        map.setView([5.3400, -4.0200], 8);
    } else if (bounds.length) {
        const lBounds = L.latLngBounds(bounds.map(b => L.latLng(b)));
        map.fitBounds(lBounds.pad(0.5));
    }
}

// ── ALERT COLOR CLASS ──
function alertClass(niveau) {
    if (!niveau) return '';
    const n = niveau.toUpperCase();
    if (n.includes('VERTE'))   return 'vert';
    if (n.includes('JAUNE'))   return 'jaune';
    if (n.includes('ORANGE'))  return 'orange';
    if (n.includes('ROUGE'))   return 'rouge';
    if (n.includes('CRITIQUE')) return 'critique';
    return 'vert';
}

function alertIcon(niveau) {
    if (!niveau) return '🟢';
    const n = niveau.toUpperCase();
    if (n.includes('VERTE'))    return '🟢';
    if (n.includes('JAUNE'))    return '🟡';
    if (n.includes('ORANGE'))   return '🟠';
    if (n.includes('ROUGE'))    return '🔴';
    if (n.includes('CRITIQUE')) return '🟣';
    return '🟢';
}

// ── VALUE COLOR ──
function valueColor(niveau) {
    const map = {
        'VIGILANCE VERTE':  'var(--green)',
        'VIGILANCE JAUNE':  'var(--yellow)',
        'VIGILANCE ORANGE': 'var(--orange)',
        'VIGILANCE ROUGE':  'var(--red)',
        'CRITIQUE':         'var(--critical)',
    };
    return map[niveau] || 'var(--accent)';
}

// ── GRIB HEATMAP COLORS ──
const NIVEAU_COLORS = {
    'VIGILANCE VERTE':  '#00c58e',
    'VIGILANCE JAUNE':  '#f5c518',
    'VIGILANCE ORANGE': '#ff8c42',
    'VIGILANCE ROUGE':  '#e84545',
    'CRITIQUE':         '#b500ff',
};
function niveauColor(n) { return NIVEAU_COLORS[n] || '#4f8ef7'; }

// ── GRIB HEATMAP RENDER ──
// Lerp between two hex colors
function lerpColor(a, b, t) {
    const ah = parseInt(a.slice(1), 16), bh = parseInt(b.slice(1), 16);
    const ar = (ah >> 16) & 0xff, ag = (ah >> 8) & 0xff, ab = ah & 0xff;
    const br = (bh >> 16) & 0xff, bg = (bh >> 8) & 0xff, bb = bh & 0xff;
    const rr = Math.round(ar + (br-ar)*t), rg = Math.round(ag + (bg-ag)*t), rb = Math.round(ab + (bb-ab)*t);
    return '#' + [rr,rg,rb].map(v => v.toString(16).padStart(2,'0')).join('');
}

// Color scale based on intensity (mm/h)
function intensiteToColor(i) {
    if (i <= 30)  return lerpColor('#00c58e','#f5c518', Math.max(0, i)/30);
    if (i <= 50)  return lerpColor('#f5c518','#ff8c42', (i-30)/20);
    if (i <= 80)  return lerpColor('#ff8c42','#e84545', (i-50)/30);
    if (i <= 120) return lerpColor('#e84545','#b500ff', (i-80)/40);
    return '#b500ff';
}

function drawHeatmapGrid(points) {
    clearZones();
    if (!points || points.length === 0) return;

    // Auto-detect grid spacing from unique lat/lon values
    const uniqLats = [...new Set(points.map(p => p.lat))].sort((a, b) => a - b);
    const uniqLons = [...new Set(points.map(p => p.lon))].sort((a, b) => a - b);

    let dLat = 0.25, dLon = 0.25; // default GFS 0.25°
    if (uniqLats.length > 1) {
        const diffs = uniqLats.slice(1).map((v, i) => v - uniqLats[i]);
        dLat = Math.min(...diffs);
    }
    if (uniqLons.length > 1) {
        const diffs = uniqLons.slice(1).map((v, i) => v - uniqLons[i]);
        dLon = Math.min(...diffs);
    }
    const hLat = dLat / 2;
    const hLon = dLon / 2;

    points.forEach(p => {
        const col = intensiteToColor(p.intensite_max_1h);
        // Rectangle couvrant exactement la cellule de grille (sans trou)
        const bounds = [
            [p.lat - hLat, p.lon - hLon],
            [p.lat + hLat, p.lon + hLon]
        ];
        const rect = L.rectangle(bounds, {
            fillColor: col,
            fillOpacity: 0.78,
            stroke: false
        }).addTo(layerGroup);

        rect.bindTooltip(
            `<b>${p.niveau_alerte}</b><br/>` +
            `Intensité : <b>${p.intensite_max_1h} mm/h</b><br/>` +
            `Cumul : ${p.cumul_mm} mm<br/>` +
            `(${p.lat.toFixed(2)}°N, ${p.lon.toFixed(2)}°E)`,
            { className: 'leaflet-tooltip-dark', sticky: true }
        );
    });

    // Zoom sur les données + petite marge
    const latlngs = points.map(p => [p.lat, p.lon]);
    map.fitBounds(L.latLngBounds(latlngs).pad(0.4));
}

// ── RUN GRIB ──
async function runGrib() {
    const fileInput = document.getElementById('gribFile');
    if (!fileInput.files || fileInput.files.length === 0) {
        alert('Veuillez choisir un fichier GRIB2');
        return;
    }
    const duree = document.getElementById('dureeGrid').value;
    const periode = document.getElementById('periodeGrid').value;

    const btn = document.getElementById('btnGrib');
    btn.disabled = true;
    btn.innerHTML = '<div class="spinner" style="display:inline-block;vertical-align:middle;margin-right:8px;"></div> Traitement en cours…';

    try {
        const fd = new FormData();
        fd.append('file', fileInput.files[0]);
        fd.append('duree', duree);
        fd.append('periode_retour', periode);

        const resp = await fetch('/api/grib', { method: 'POST', body: fd });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || 'Erreur serveur');
        renderGribResults(data);
    } catch(e) {
        alert('Erreur : ' + e.message);
    } finally {
        btn.disabled = false;
        btn.innerHTML = '🌐 Calculer la grille';
    }
}

function renderGribResults(r) {
    const stats = r.stats;

    // Hide point results bar, show heatmap legend
    document.getElementById('resultsBar').style.display = 'none';
    document.getElementById('heatmapLegend').style.display = 'flex';
    document.getElementById('detailsPanel').style.display = 'none';
    document.getElementById('metaPanel').style.display = 'none';
    document.getElementById('placeholder').style.display = 'none';
    document.getElementById('mapWrapper').style.display = 'grid';
    document.getElementById('mapSubtitle').textContent =
        `Grille GRIB2 · ${stats.n_points} points · Cumul max: ${stats.cumul_max_mm} mm · Intensité max: ${stats.intensite_max} mm/h`;

    // GRIB stats in sidebar
    document.getElementById('gribStats').style.display = 'block';
    document.getElementById('gribStatsContent').innerHTML = `
        <div class="meta-row"><span>Points CIV</span><span>${stats.n_points}</span></div>
        <div class="meta-row"><span>Cumul max</span><span>${stats.cumul_max_mm} mm</span></div>
        <div class="meta-row"><span>Cumul moyen</span><span>${stats.cumul_mean_mm} mm</span></div>
        <div class="meta-row"><span>Intensité max 1h</span><span style="color:${intensiteToColor(stats.intensite_max)}">${stats.intensite_max} mm/h</span></div>
        <div class="meta-row"><span>Durée cumul</span><span>${stats.duree_h} h</span></div>
        ${r.worst ? `<div class="meta-row"><span>Pire point</span><span>${r.worst.lat}°N, ${r.worst.lon}°E</span></div>
        <div class="meta-row"><span>Alerte pire point</span><span style="color:${niveauColor(r.worst.niveau_alerte)}">${r.worst.niveau_alerte}</span></div>` : ''}
    `;

    initMap();
    setTimeout(() => {
        map.invalidateSize();
        drawHeatmapGrid(r.points);
        if (r.communes) updateCommunesStyle(r.communes);
    }, 120);
}

// ── MAIN FUNCTION ──
async function runConversion() {    const cumul   = parseFloat(document.getElementById('cumul').value);
    const duree   = parseInt(document.getElementById('duree').value);
    const periode = parseInt(document.getElementById('periode').value);

    if (isNaN(cumul) || cumul < 0) { alert('Veuillez entrer un cumul valide (≥ 0 mm)'); return; }
    if (isNaN(periode) || periode < 1) { alert('Période de retour doit être ≥ 1 an'); return; }

    const btn = document.getElementById('btnRun');
    btn.disabled = true;
    btn.innerHTML = '<div class="spinner" style="display:inline-block;vertical-align:middle;margin-right:8px;"></div> Calcul en cours…';

    try {
        const resp = await fetch('/api/convert', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ cumul, duree, periode_retour: periode })
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || 'Erreur serveur');
        renderResults(data);
    } catch(e) {
        alert('Erreur : ' + e.message);
    } finally {
        btn.disabled = false;
        btn.innerHTML = '⚡ Lancer l\'analyse';
    }
}

function renderResults(r) {
    const conv   = r.conversion;
    const scen   = r.scenario_abidjan;
    const freq   = r.analyse_frequentielle;
    const meta   = r.metadonnees;
    const entree = r.donnees_entree;
    const niveau = scen.niveau_alerte;
    const col    = valueColor(niveau);

    // ── CARDS ──
    document.getElementById('resultsBar').style.display = 'block';
    document.getElementById('placeholder').style.display = 'none';

    document.getElementById('cardsRow').innerHTML = `
        <div class="result-card highlight">
            <div class="label">Intensité max 1h</div>
            <div class="value" style="color:${col}">${conv.intensite_max_1h}</div>
            <div class="unit">mm/h — Méthode hybride</div>
        </div>
        <div class="result-card">
            <div class="label">Méthode empirique</div>
            <div class="value">${conv.intensite_empirique}</div>
            <div class="unit">mm/h</div>
        </div>
        <div class="result-card">
            <div class="label">Méthode Montana</div>
            <div class="value">${conv.intensite_montana}</div>
            <div class="unit">mm/h · Dongo et al. 2007</div>
        </div>
        <div class="result-card">
            <div class="label">Période de retour estimée</div>
            <div class="value" style="color:${col}">${freq.periode_retour_estimee}</div>
            <div class="unit">ans · ${freq.classification_evenement}</div>
        </div>
    `;

    // ── ALERT BANNER ──
    const zonesHtml = scen.zones_concernees.map(z =>
        `<span class="zone-chip">${z}</span>`
    ).join('');
    const recoHtml = scen.recommandations.join(' · ');

    document.getElementById('alertBanner').innerHTML = `
        <span class="alert-pill ${alertClass(niveau)}">${alertIcon(niveau)} ${niveau}</span>
        <div>
            <div class="alert-scenario">Seuil : ${scen.seuil_mm_h} mm/h — ${scen.scenario}</div>
            <div class="alert-reco" style="margin-top:4px;">${recoHtml}</div>
        </div>
        <div style="margin-left:auto;" class="alert-zones-list">${zonesHtml}</div>
    `;

    // ── DETAILS PANEL ──
    document.getElementById('detailsPanel').style.display = 'block';
    document.getElementById('detailsGrid').innerHTML = `
        <div class="detail-block">
            <h4>Données d'entrée</h4>
            <div class="detail-row"><span class="dk">Cumul</span><span class="dv">${entree.cumul_mm} mm</span></div>
            <div class="detail-row"><span class="dk">Durée</span><span class="dv">${entree.duree_h} h</span></div>
            <div class="detail-row"><span class="dk">Période de retour</span><span class="dv">${entree.periode_retour_an} ans</span></div>
            <div class="detail-row"><span class="dk">Intensité moyenne</span><span class="dv">${(entree.cumul_mm / entree.duree_h).toFixed(2)} mm/h</span></div>
        </div>
        <div class="detail-block">
            <h4>Facteurs de conversion</h4>
            <div class="detail-row"><span class="dk">Ratio correction</span><span class="dv">${conv.ratio_correction}</span></div>
            <div class="detail-row"><span class="dk">Correction urbaine</span><span class="dv">+15 % (ICU Abidjan)</span></div>
            <div class="detail-row"><span class="dk">Loi ajustement</span><span class="dv">Gumbel</span></div>
            <div class="detail-row"><span class="dk">Classification</span><span class="dv" style="color:${col}">${freq.classification_evenement}</span></div>
        </div>
    `;

    // ── METADATA ──
    document.getElementById('metaPanel').style.display = 'block';
    document.getElementById('metaGrid').innerHTML = `
        <div class="meta-row"><span>Station</span><span>${meta.station_reference}</span></div>
        <div class="meta-row"><span>Source</span><span>${meta.source_donnees}</span></div>
        <div class="meta-row"><span>Coefficients</span><span>${meta.coefficients_montana}</span></div>
        <div class="meta-row"><span>Loi</span><span>${meta.loi_ajustement}</span></div>
        <div class="meta-row"><span>Calcul effectué le</span><span>${new Date(meta.timestamp).toLocaleString('fr-FR')}</span></div>
    `;

    // ── MAP ──
    document.getElementById('mapWrapper').style.display = 'grid';
    document.getElementById('mapSubtitle').textContent =
        `Niveau : ${niveau}  ·  Seuil : ${scen.seuil_mm_h} mm/h`;

    initMap();
    setTimeout(() => {
        map.invalidateSize();
        drawZones(scen.zones_concernees, niveau);
        updateCommunesStyle(null, niveau);
    }, 120);
}

// Enter key trigger
document.addEventListener('keydown', e => {
    if (e.key === 'Enter') runConversion();
});
</script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route('/api/convert', methods=['POST'])
def convert():
    data = request.get_json(force=True)
    try:
        cumul         = float(data['cumul'])
        duree         = int(data['duree'])
        periode_retour = int(data['periode_retour'])
    except (KeyError, ValueError, TypeError) as e:
        return jsonify({'error': f'Paramètres invalides : {e}'}), 400

    try:
        conv = ConvertisseurPluvioAbidjan()
        result = conv.traiter_conversion_complete(cumul, duree, periode_retour)
        return jsonify(result)
    except ValueError as e:
        return jsonify({'error': str(e)}), 422
    except Exception as e:
        return jsonify({'error': 'Erreur interne du serveur'}), 500


@app.route('/api/grib', methods=['POST'])
def grib_upload():
    """
    Reçoit un fichier GRIB2 uploadé + duree + periode_retour,
    calcule la grille d'intensité spatialisée sur la CIV et renvoie le JSON.
    """
    if 'file' not in request.files:
        return jsonify({'error': 'Aucun fichier GRIB2 fourni (champ "file" manquant)'}), 400
    f = request.files['file']
    if f.filename == '':
        return jsonify({'error': 'Nom de fichier vide'}), 400

    try:
        duree = int(request.form.get('duree', 6))
        periode_retour = int(request.form.get('periode_retour', 10))
    except (ValueError, TypeError) as e:
        return jsonify({'error': f'Paramètres invalides : {e}'}), 400

    if duree not in [3, 6, 9, 12]:
        return jsonify({'error': 'Durée doit être 3, 6, 9 ou 12 heures'}), 422

    # Sauvegarde temporaire sécurisée
    suffix = '.grib2'
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        f.save(tmp.name)
        tmp_path = tmp.name

    try:
        proc = ProcesseurGrib2(periode_retour=periode_retour)
        result = proc.calculer_grille_intensite(tmp_path, duree)
        # Jointure spatiale avec les communes d'Abidjan
        if os.path.exists(SHAPEFILE_COMMUNES):
            try:
                result['communes'] = proc.calculer_communes_stats(
                    result['points'], SHAPEFILE_COMMUNES
                )
            except Exception:
                result['communes'] = []
        return jsonify(result)
    except ValueError as e:
        return jsonify({'error': str(e)}), 422
    except Exception as e:
        return jsonify({'error': f'Erreur traitement GRIB2 : {str(e)}'}), 500
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


@app.route('/api/communes')
def get_communes():
    """Retourne le GeoJSON des communes d'Abidjan (contours + métadonnées)."""
    if not os.path.exists(SHAPEFILE_COMMUNES):
        return jsonify({'error': 'Shapefile communes introuvable'}), 404
    try:
        import geopandas as gpd
        import json as json_lib
        gdf = gpd.read_file(SHAPEFILE_COMMUNES).to_crs(epsg=4326)
        # Centroïdes précis via UTM 30N
        gdf_proj = gdf.to_crs(epsg=32630)
        centroids_wgs84 = gpd.GeoSeries(
            gdf_proj.geometry.centroid, crs='epsg:32630'
        ).to_crs('epsg:4326')
        gdf['centroid_lat'] = centroids_wgs84.y
        gdf['centroid_lon'] = centroids_wgs84.x
        # Nom court (sans "COMMUNE DE/D'/DU ")
        def short_name(n):
            for prefix in ["COMMUNE D'", "COMMUNE DE ", "COMMUNE DU "]:
                if n.upper().startswith(prefix.upper()):
                    return n[len(prefix):]
            return n
        gdf['short_name'] = gdf['name'].apply(short_name)
        geojson = json_lib.loads(
            gdf[['name', 'short_name', 'centroid_lat', 'centroid_lon', 'geometry']].to_json()
        )
        return jsonify(geojson)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
