#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CONVERTISSEUR PLUVIOMÉTRIQUE POUR ABIDJAN - VERSION ÉTENDUE
==========================================================

conversion des cumuls de pluie (3h, 6h, 9h, 12h) en scénarios hydrologiques 
d'intensité 1h. Intègre les coefficients de Montana locaux d'Abidjan et les facteurs 
de conversion empiriques pour la zone tropicale côtière.

Données basées sur les études IRD et SODEXAM pour le district d'Abidjan
Période de référence : 1961-2014 (station Port-Bouët)

"""

import argparse
import json
import sys
from datetime import datetime
import math
import numpy as np

class ConvertisseurPluvioAbidjan:
    
    def __init__(self):
        # Coefficients de Montana optimisés pour Abidjan (Dongo et al., 2007)
        # Station Port-Bouët - Études IRD/SODEXAM 1958-2001
        self.coefficients_montana = {
            2: {'a': 628, 'b': 0.57},    # Période 2 ans
            5: {'a': 835, 'b': 0.57},    # Période 5 ans
            10: {'a': 982, 'b': 0.57},   # Période 10 ans
            25: {'a': 1181, 'b': 0.58}, # Période 25 ans
            50: {'a': 1334, 'b': 0.59}, # Période 50 ans
            100: {'a': 1492, 'b': 0.60} # Période 100 ans
        }
        
        # Scénarios hydrologiques spécifiques au district d'Abidjan
        # Basés sur les études de gestion des inondations urbaines
        self.scenarios_hydrologiques = {
            15: "Seuil d'alerte précoce",
            30: "Risque d'inondation modéré",
            60: "Alerte inondation",
            90: "Alerte rouge - évacuation zones sensibles"
        }
        
        # Zones à risque spécifiques d'Abidjan par scénario
        self.zones_inondables = {
            15: ["Quelques points bas - surveillance"],
            30: ["Adjamé centre", "Abobo quartiers précaires", "Yopougon zones basses"],
            60: ["Cocody Riviera", "Marcory Zone 4", "Treichville", "Koumassi", "Port-Bouët"],
            90: ["Tout le district", "Évacuation Plateau", "Fermeture autoroute du Nord"]
        }
        
        # Facteurs de conversion empiriques pour zone tropicale côtière Abidjan
        # Basés sur l'analyse des données historiques SODEXAM
        self.facteurs_conversion = {
            3:  {'empirique': 1.85, 'poids_montana': 0.75},   # 3h vers 1h
            6:  {'empirique': 2.25, 'poids_montana': 0.60},   # 6h vers 1h  
            9:  {'empirique': 2.60, 'poids_montana': 0.45},   # 9h vers 1h
            12: {'empirique': 2.85, 'poids_montana': 0.30},   # 12h vers 1h
            24: {'empirique': 3.50, 'poids_montana': 0.15},   # 24h vers 1h (empirique tropical côtier)
        }
        
        # Coefficients de correction pour zone urbaine dense d'Abidjan
        self.correction_urbaine = 1.15  # +15% due à l'effet d'îlot de chaleur urbain
        
    def montana_intensite(self, duree_min, periode_retour=10):
        """
        Calcule l'intensité selon la formule de Montana optimisée pour Abidjan
        i(t) = a * t^(-b) avec coefficients locaux IRD/SODEXAM
        """
        # Interpolation logarithmique pour périodes non définies
        if periode_retour not in self.coefficients_montana:
            periodes = sorted(self.coefficients_montana.keys())
            if periode_retour <= min(periodes):
                coeff = self.coefficients_montana[min(periodes)]
            elif periode_retour >= max(periodes):
                coeff = self.coefficients_montana[max(periodes)]
            else:
                # Interpolation logarithmique (plus adaptée pour Montana)
                p1 = max([p for p in periodes if p <= periode_retour])
                p2 = min([p for p in periodes if p >= periode_retour])
                
                log_ratio = math.log(periode_retour/p1) / math.log(p2/p1)
                
                a1, b1 = self.coefficients_montana[p1]['a'], self.coefficients_montana[p1]['b']
                a2, b2 = self.coefficients_montana[p2]['a'], self.coefficients_montana[p2]['b']
                
                a = a1 * ((a2/a1) ** log_ratio)
                b = b1 + log_ratio * (b2 - b1)
                coeff = {'a': a, 'b': b}
        else:
            coeff = self.coefficients_montana[periode_retour]
        
        # Application correction urbaine Abidjan
        intensite = coeff['a'] * (duree_min ** (-coeff['b'])) * self.correction_urbaine
        return intensite
    
    def conversion_cumul_vers_intensite_max(self, cumul_pluie, duree_heures, periode_retour):
        """
        Convertit un cumul de pluie sur durée donnée en intensité maximale 1h
        Méthode hybride adaptée aux conditions d'Abidjan
        """
        if duree_heures not in self.facteurs_conversion:
            raise ValueError(f"Durée {duree_heures}h non supportée. Utilisez 3, 6, 9 ou 12h")
        
        intensite_moyenne = cumul_pluie / duree_heures
        facteurs = self.facteurs_conversion[duree_heures]
        
        # Méthode 1: Facteur empirique local
        intensite_empirique = intensite_moyenne * facteurs['empirique']
        
        # Méthode 2: Coefficients de Montana Abidjan
        intensite_1h_montana = self.montana_intensite(60, periode_retour)
        intensite_duree_montana = self.montana_intensite(duree_heures * 60, periode_retour)
        
        # Correction basée sur le cumul observé vs théorique
        ratio_correction = cumul_pluie / (intensite_duree_montana * duree_heures)
        intensite_montana_corrigee = intensite_1h_montana * ratio_correction
        
        # Méthode 3: Hybride avec pondération adaptative
        poids_empirique = 1 - facteurs['poids_montana']
        intensite_finale = (poids_empirique * intensite_empirique + 
                          facteurs['poids_montana'] * intensite_montana_corrigee)
        
        return {
            'intensite_finale': intensite_finale,
            'empirique': intensite_empirique,
            'montana_corrigee': intensite_montana_corrigee,
            'ratio_correction': ratio_correction,
            'periode_retour': periode_retour
        }
    
    def classifier_scenario_abidjan(self, intensite_max_1h):
        """
        Classification selon les scénarios hydrologiques spécifiques d'Abidjan
        Basée sur les seuils opérationnels SODEXAM et retours d'expérience
        """
        seuils = sorted(self.scenarios_hydrologiques.keys())
        
        for seuil in seuils:
            if intensite_max_1h <= seuil:
                return {
                    'seuil_mm_h': seuil,
                    'scenario': self.scenarios_hydrologiques[seuil],
                    'zones_concernees': self.zones_inondables[seuil],
                    'niveau_alerte': self._get_niveau_alerte(seuil),
                    'recommandations': self._get_recommandations(seuil)
                }
        
        # Dépassement du seuil maximum
        return {
            'seuil_mm_h': f">{max(seuils)}",
            'scenario': "Situation exceptionnelle - Inondations majeures",
            'zones_concernees': ["Tout le district", "Paralysie totale", "État d'urgence"],
            'niveau_alerte': "CRITIQUE",
            'recommandations': ["Évacuation générale", "Fermeture totale circulation", 
                              "Activation cellule de crise"]
        }
    
    def _get_niveau_alerte(self, seuil):
        """Détermine le niveau d'alerte selon les protocoles SODEXAM"""
        if seuil <= 15:
            return "VIGILANCE VERTE"
        elif seuil <= 30:
            return "VIGILANCE JAUNE"
        elif seuil <= 60:
            return "VIGILANCE ORANGE"
        elif seuil <= 90:
            return "VIGILANCE ROUGE"
        else:
            return "CRITIQUE"
    
    def _get_recommandations(self, seuil):
        """Recommandations opérationnelles par niveau"""
        recommandations = {
            15: ["Surveillance renforcée", "Prépositionnement équipes"],
            30: ["Dégagement voies d'eau", "Alerte populations zones sensibles"],
            60: ["Évacuation zones à risque", "Fermeture axes inondables",
                 "Mobilisation pompiers"],
            90: ["Évacuation immédiate", "Fermeture écoles/bureaux",
                 "Interdiction circulation", "Centres d'hébergement"]
        }
        return recommandations.get(seuil, ["Mesures d'urgence exceptionnelles"])
    
    def estimer_periode_retour_locale(self, intensite_1h):
        """
        Estime la période de retour selon les données historiques Abidjan
        Basé sur l'analyse fréquentielle des pluies extrêmes (Kouassi et al., 2018)
        """
        # Ajustement loi de Gumbel pour Abidjan (paramètres Port-Bouët)
        # u = 109.58 mm (paramètre de position), α = 35.94 mm (paramètre d'échelle)
        u, alpha = 109.58, 35.94
        
        if intensite_1h <= 0:
            return 1
        
        # Calcul période de retour via loi de Gumbel
        try:
            y = -math.log(-math.log(1 - 1/intensite_1h)) if intensite_1h > 1 else 0
            periode = 1 / (1 - math.exp(-math.exp(-(intensite_1h - u)/alpha)))
            return min(max(periode, 1), 1000)  # Borné entre 1 et 1000 ans
        except:
            return 1
    
    def traiter_conversion_complete(self, cumul_pluie, duree_heures, periode_retour):
        """
        Traitement complet d'une conversion pluviométrique pour Abidjan
        """
        if cumul_pluie < 0:
            raise ValueError("Le cumul de pluie ne peut pas être négatif")
        if duree_heures not in [3, 6, 9, 12, 24]:
            raise ValueError("Durée doit être 3, 6, 9, 12 ou 24 heures")
        if periode_retour < 1:
            raise ValueError("Période de retour doit être ≥ 1 an")
        
        # Conversion principale
        conversion = self.conversion_cumul_vers_intensite_max(cumul_pluie, duree_heures, periode_retour)
        
        # Classification scenario Abidjan
        classification = self.classifier_scenario_abidjan(conversion['intensite_finale'])
        
        # Estimation période de retour observée
        periode_estimee = self.estimer_periode_retour_locale(conversion['intensite_finale'])
        
        return {
            'donnees_entree': {
                'cumul_mm': cumul_pluie,
                'duree_h': duree_heures,
                'periode_retour_an': periode_retour
            },
            'conversion': {
                'intensite_max_1h': round(conversion['intensite_finale'], 2),
                'intensite_empirique': round(conversion['empirique'], 2),
                'intensite_montana': round(conversion['montana_corrigee'], 2),
                'ratio_correction': round(conversion['ratio_correction'], 3)
            },
            'scenario_abidjan': classification,
            'analyse_frequentielle': {
                'periode_retour_estimee': round(periode_estimee, 1),
                'classification_evenement': self._classifier_evenement(periode_estimee)
            },
            'metadonnees': {
                'station_reference': 'Abidjan Port-Bouët',
                'source_donnees': 'IRD/SODEXAM (1961-2014)',
                'coefficients_montana': 'Dongo et al. (2007)',
                'loi_ajustement': 'Gumbel (Kouassi et al. 2018)' + (' / Facteur 24h empirique' if duree_heures == 24 else ''),
                'timestamp': datetime.now().isoformat()
            }
        }
    
    def _classifier_evenement(self, periode_retour):
        """Classification de l'événement selon sa rareté"""
        if periode_retour < 2:
            return "Très fréquent"
        elif periode_retour < 5:
            return "Fréquent" 
        elif periode_retour < 10:
            return "Modéré"
        elif periode_retour < 25:
            return "Rare"
        elif periode_retour < 50:
            return "Très rare"
        elif periode_retour < 100:
            return "Exceptionnel"
        else:
            return "Très exceptionnel"

def main():
    """Interface en ligne de commande pour le convertisseur Abidjan"""
    parser = argparse.ArgumentParser(
        description='Convertisseur pluviométrique spécialisé pour Abidjan (IRD/SODEXAM)',
        epilog='Exemple: python convertisseur_abidjan.py 80 6 10'
    )
    parser.add_argument('cumul', type=float, 
                       help='Cumul de pluie en mm')
    parser.add_argument('duree', type=int, choices=[3, 6, 9, 12, 24],
                       help='Durée en heures (3, 6, 9, 12 ou 24)')
    parser.add_argument('periode_retour', type=int,
                       help='Période de retour en années')
    parser.add_argument('--format', choices=['texte', 'json'], default='texte',
                       help='Format de sortie (défaut: texte)')
    parser.add_argument('--sauvegarde', type=str,
                       help='Fichier de sauvegarde des résultats')
    parser.add_argument('--verbose', action='store_true',
                       help='Affichage détaillé des calculs')
    
    args = parser.parse_args()
    
    try:
        convertisseur = ConvertisseurPluvioAbidjan()
        resultat = convertisseur.traiter_conversion_complete(
            args.cumul, args.duree, args.periode_retour
        )
        
        if args.format == 'json':
            output = json.dumps(resultat, indent=2, ensure_ascii=False)
        else:
            # Format texte lisible
            r = resultat
            output = f"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    CONVERTISSEUR PLUVIOMÉTRIQUE ABIDJAN                     ║
║                        Données IRD/SODEXAM 1961-2014                        ║
╚══════════════════════════════════════════════════════════════════════════════╝

📊 DONNÉES D'ENTRÉE
   Cumul de pluie    : {r['donnees_entree']['cumul_mm']} mm
   Durée observée    : {r['donnees_entree']['duree_h']} heures  
   Période de retour : {r['donnees_entree']['periode_retour_an']} ans

🔄 RÉSULTATS DE CONVERSION
   Intensité max 1h  : {r['conversion']['intensite_max_1h']} mm/h
   • Méthode empirique : {r['conversion']['intensite_empirique']} mm/h
   • Méthode Montana   : {r['conversion']['intensite_montana']} mm/h
   • Ratio correction  : {r['conversion']['ratio_correction']}

🚨 SCÉNARIO HYDROLOGIQUE ABIDJAN
   Seuil atteint     : {r['scenario_abidjan']['seuil_mm_h']} mm/h
   Scenario          : {r['scenario_abidjan']['scenario']}
   Niveau d'alerte   : {r['scenario_abidjan']['niveau_alerte']}
   
   Zones concernées  : {', '.join(r['scenario_abidjan']['zones_concernees'])}
   
   Recommandations   : {', '.join(r['scenario_abidjan']['recommandations'])}

📈 ANALYSE FRÉQUENTIELLE
   Période de retour estimée : {r['analyse_frequentielle']['periode_retour_estimee']} ans
   Classification événement  : {r['analyse_frequentielle']['classification_evenement']}

📋 MÉTADONNÉES
   Station de référence : {r['metadonnees']['station_reference']}
   Source des données   : {r['metadonnees']['source_donnees']}
   Coefficients Montana : {r['metadonnees']['coefficients_montana']}
   Loi d'ajustement     : {r['metadonnees']['loi_ajustement']}
"""

            if args.verbose:
                output += f"""
🔍 DÉTAILS TECHNIQUES
   Facteur empirique utilisé    : {convertisseur.facteurs_conversion[args.duree]['empirique']}
   Poids méthode Montana        : {convertisseur.facteurs_conversion[args.duree]['poids_montana']}
   Correction effet urbain      : {convertisseur.correction_urbaine}
   Coefficients Montana T={args.periode_retour} : a={convertisseur.coefficients_montana.get(args.periode_retour, 'interpolé')}, 
                                    b={convertisseur.coefficients_montana.get(args.periode_retour, 'interpolé')}
"""
        
        print(output)
        
        # Sauvegarde si demandée
        if args.sauvegarde:
            with open(args.sauvegarde, 'w', encoding='utf-8') as f:
                if args.format == 'json':
                    json.dump(resultat, f, indent=2, ensure_ascii=False)
                else:
                    f.write(output)
            print(f"\n💾 Résultats sauvegardés dans : {args.sauvegarde}")
    
    except Exception as e:
        print(f"❌ Erreur : {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()


# ─────────────────────────────────────────────────────────────────────────────
# Traitement des grilles GRIB2 (GFS et compatibles)
# ─────────────────────────────────────────────────────────────────────────────

# Emprise géographique de la Côte d'Ivoire (bounding-box + masque simplifié)
CIV_BBOX = {'lat_min': 4.35, 'lat_max': 10.74, 'lon_min': -8.60, 'lon_max': -2.49}


class ProcesseurGrib2:
    """
    Lit un fichier GRIB2 (ex: GFS 0.25°) contenant des champs de précipitations,
    découpe sur l'emprise de la Côte d'Ivoire et calcule en chaque point de grille
    l'intensité spatialisée via ConvertisseurPluvioAbidjan.
    """

    # Variables de précipitation reconnues dans l'ordre de priorité
    # Priorité décroissante : cumuls cumulés d'abord, taux instantanés en dernier
    PRECIP_SHORT_NAMES = ['tp', 'acpcp', 'APCP', 'NCPCP', 'prate', 'cpr']
    PRECIP_PRIORITY    = {'tp': 0, 'acpcp': 1, 'APCP': 2, 'NCPCP': 3, 'prate': 4, 'cpr': 5}

    def __init__(self, periode_retour: int = 10):
        self.periode_retour = periode_retour
        self.conv = ConvertisseurPluvioAbidjan()

    # ------------------------------------------------------------------
    # Lecture du fichier GRIB2
    # ------------------------------------------------------------------

    def lire_grib2(self, filepath: str, duree_heures: int):
        """
        Lit le champ de précipitations totales depuis un fichier GRIB2
        et retourne un dict avec les grilles lat, lon, valeurs (mm).
        La variable GRIB 'tp' est en mètres → on convertit en mm.
        'acpcp' est généralement déjà en kg/m² == mm.
        Si duree_heures est fourni et que le fichier contient plusieurs échéances,
        on sélectionne automatiquement le champ dont stepRange correspond.
        """
        try:
            import eccodes
        except ImportError:
            raise RuntimeError("Le module 'eccodes' n'est pas installé (pip install eccodes cfgrib)")

        DUREES_SUPPORTEES = [3, 6, 9, 12, 24]

        lats_found, lons_found, vals_found, shortname_found, units_found = None, None, None, None, None

        # Collecter TOUS les champs précipitation du fichier, puis choisir le meilleur
        # On conserve aussi le stepRange pour détection automatique de durée
        candidates = []  # list of (priority, max_val, shortname, units, lats, lons, vals, step_h)

        with open(filepath, 'rb') as f:
            while True:
                msg = eccodes.codes_grib_new_from_file(f)
                if msg is None:
                    break
                released = False
                try:
                    sname = eccodes.codes_get(msg, 'shortName', ktype=str)
                    if sname in self.PRECIP_SHORT_NAMES:
                        lats_arr = eccodes.codes_get_array(msg, 'latitudes')
                        lons_arr = eccodes.codes_get_array(msg, 'longitudes')
                        vals_arr = eccodes.codes_get_values(msg)
                        try:
                            units = eccodes.codes_get(msg, 'units', ktype=str)
                        except Exception:
                            units = ''
                        # Détecter la durée depuis stepRange (ex: '0-24', '12', '0-6')
                        try:
                            step_raw = eccodes.codes_get(msg, 'stepRange', ktype=str)
                            step_h = self._parse_step_hours(step_raw)
                        except Exception:
                            step_h = None
                        priority = self.PRECIP_PRIORITY.get(sname, 99)
                        max_val  = float(np.max(vals_arr))
                        candidates.append((priority, -max_val, sname, units,
                                           lats_arr.copy(), lons_arr.copy(), vals_arr.copy(), step_h))
                        eccodes.codes_release(msg)
                        released = True
                finally:
                    if not released:
                        eccodes.codes_release(msg)

        if not candidates:
            raise ValueError(
                f"Aucune variable de précipitation trouvée dans le fichier GRIB2. "
                f"Variables cherchées : {self.PRECIP_SHORT_NAMES}"
            )

        # --- Sélection du meilleur champ ---
        # Priorité 1 : champ dont step_h == duree_heures (correspondance exacte d'échéance)
        # Priorité 2 : parmi les non-nuls, meilleure priorité de variable
        # Priorité 3 : fallback tous candidats
        matched = [c for c in candidates if c[7] == duree_heures]
        if matched:
            non_zero_m = [c for c in matched if -c[1] > 0]
            pool = non_zero_m if non_zero_m else matched
        else:
            non_zero = [c for c in candidates if -c[1] > 0]
            pool = non_zero if non_zero else candidates
        pool.sort(key=lambda c: (c[0], c[1]))  # priorité asc, puis max_val desc
        best = pool[0]
        shortname_found, units_found = best[2], best[3]
        lats_found, lons_found, vals_found = best[4], best[5], best[6]
        detected_step = best[7]

        # Si la durée détectée diffère et est supportée, on l'utilise automatiquement
        if detected_step and detected_step in DUREES_SUPPORTEES and detected_step != duree_heures:
            import warnings
            warnings.warn(
                f"stepRange détecté = {detected_step}h, diffère de la durée demandée {duree_heures}h. "
                f"Durée auto-ajustée à {detected_step}h."
            )
            duree_heures = detected_step

        # Conversion mètres → millimètres si l'unité est explicitement 'm'
        # GFS tp → kg m**-2 (= mm) ; ECMWF ERA5 tp → m
        if units_found and units_found.strip().lower() in ('m', 'metres', 'meters'):
            vals_found = vals_found * 1000.0

        # Normalisation des longitudes sur [-180, 180]
        lons_found = np.where(lons_found > 180.0, lons_found - 360.0, lons_found)

        return lats_found, lons_found, vals_found

    @staticmethod
    def _parse_step_hours(step_raw: str) -> int:
        """
        Parse le stepRange GRIB en heures entières.
        Exemples : '0-24' → 24, '0-6' → 6, '12' → 12, '0-12' → 12.
        """
        step_raw = str(step_raw).strip()
        if '-' in step_raw:
            parts = step_raw.split('-')
            return int(parts[-1]) - int(parts[0])
        return int(step_raw)

    # ------------------------------------------------------------------
    # Découpage sur la Côte d'Ivoire
    # ------------------------------------------------------------------

    def decouper_civ(self, lats: np.ndarray, lons: np.ndarray, vals: np.ndarray):
        """Filtre les points appartenant à la bbox de la Côte d'Ivoire."""
        bb = CIV_BBOX
        mask = (
            (lats >= bb['lat_min']) & (lats <= bb['lat_max']) &
            (lons >= bb['lon_min']) & (lons <= bb['lon_max'])
        )
        if mask.sum() == 0:
            raise ValueError(
                "Aucun point de grille dans l'emprise de la Côte d'Ivoire. "
                "Vérifiez que le fichier GRIB2 couvre la zone [-8.6°–-2.5°E, 4.35°–10.74°N]."
            )
        return lats[mask], lons[mask], vals[mask]

    # ------------------------------------------------------------------
    # Calcul de l'intensité spatialisée
    # ------------------------------------------------------------------

    def calculer_grille_intensite(self, filepath: str, duree_heures: int, coeff_correction: float = 1.0):
        """
        Traitement complet : lecture → découpe CIV → conversion intensité.
        coeff_correction : facteur multiplicatif appliqué aux cumuls bruts du modèle
        (ex: 2.0 pour corriger la sous-estimation ECMWF sur Abidjan).
        Retourne une liste de points avec toutes les infos pour la heatmap.
        """
        lats_all, lons_all, vals_all = self.lire_grib2(filepath, duree_heures)
        if coeff_correction != 1.0:
            vals_all = vals_all * coeff_correction
        lats, lons, cumuls = self.decouper_civ(lats_all, lons_all, vals_all)

        points = []
        for lat, lon, cumul in zip(lats, lons, cumuls):
            cumul_mm = float(cumul)
            if cumul_mm < 0:
                cumul_mm = 0.0
            try:
                res = self.conv.traiter_conversion_complete(cumul_mm, duree_heures, self.periode_retour)
                intensite = res['conversion']['intensite_max_1h']
                scenario = res['scenario_abidjan']
                niveau = scenario['niveau_alerte']
            except Exception:
                intensite = 0.0
                niveau = 'VIGILANCE VERTE'

            points.append({
                'lat': round(float(lat), 4),
                'lon': round(float(lon), 4),
                'cumul_mm': round(cumul_mm, 2),
                'intensite_max_1h': round(intensite, 2),
                'niveau_alerte': niveau,
            })

        # Résumé global (point le plus défavorable)
        if points:
            worst = max(points, key=lambda p: p['intensite_max_1h'])
            res_worst = self.conv.traiter_conversion_complete(
                worst['cumul_mm'], duree_heures, self.periode_retour
            )
        else:
            worst = None
            res_worst = None

        return {
            'points': points,
            'worst': worst,
            'worst_full': res_worst,
            'stats': {
                'coeff_correction': round(coeff_correction, 2),
                'n_points': len(points),
                'cumul_max_mm': round(float(np.max(cumuls)), 2),
                'cumul_mean_mm': round(float(np.mean(cumuls)), 2),
                'intensite_max': round(max(p['intensite_max_1h'] for p in points), 2) if points else 0,
                'duree_h': duree_heures,
                'periode_retour': self.periode_retour,
            }
        }

    def calculer_communes_stats(self, points, shapefile_path):
        """
        Jointure spatiale grille ↔ communes : pour chaque commune du shapefile,
        calcule l'intensité max des points de grille qu'elle contient.
        Si aucun point ne tombe dans la commune (grille trop grossière),
        utilise le point le plus proche (jusqu'à ~50 km).
        """
        try:
            import geopandas as gpd
            from shapely.geometry import Point
        except ImportError:
            raise RuntimeError("Le module 'geopandas' n'est pas installé")

        if not points:
            return []

        gdf = gpd.read_file(shapefile_path).to_crs(epsg=4326)

        # Centroïdes précis via projection UTM zone 30N (Abidjan)
        gdf_proj = gdf.to_crs(epsg=32630)
        centroids_wgs84 = gpd.GeoSeries(
            gdf_proj.geometry.centroid, crs='epsg:32630'
        ).to_crs('epsg:4326')
        gdf['centroid_lat'] = centroids_wgs84.y
        gdf['centroid_lon'] = centroids_wgs84.x

        result = []
        for _, commune in gdf.iterrows():
            nom = commune['name']
            geom = commune['geometry']
            centroid = geom.centroid

            # 1. Points strictement dans la commune
            commune_pts = [p for p in points if geom.contains(Point(p['lon'], p['lat']))]

            # 2. Fallback : point le plus proche si grille trop grossière (< 0.5° ≈ 55 km)
            if not commune_pts:
                nearest = min(
                    points,
                    key=lambda p: (p['lat'] - centroid.y) ** 2 + (p['lon'] - centroid.x) ** 2
                )
                dist_deg = ((nearest['lat'] - centroid.y) ** 2 + (nearest['lon'] - centroid.x) ** 2) ** 0.5
                if dist_deg < 0.5:
                    commune_pts = [nearest]

            if commune_pts:
                intensite_max = max(p['intensite_max_1h'] for p in commune_pts)
                cumul_max = max(p['cumul_mm'] for p in commune_pts)
                n = len(commune_pts)
                source = 'direct' if n > 0 else 'nearest'
            else:
                intensite_max = 0.0
                cumul_max = 0.0
                n = 0
                source = 'none'

            try:
                classification = self.conv.classifier_scenario_abidjan(intensite_max)
                niveau = classification['niveau_alerte']
            except Exception:
                niveau = 'VIGILANCE VERTE'

            result.append({
                'name': nom,
                'intensite_max': round(float(intensite_max), 2),
                'cumul_max_mm': round(float(cumul_max), 2),
                'niveau_alerte': niveau,
                'n_points': n,
                'source': source,
                'centroid_lat': round(float(commune['centroid_lat']), 4),
                'centroid_lon': round(float(commune['centroid_lon']), 4),
            })

        return result
