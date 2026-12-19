# ============================================================
# APGIV OS GESTION - V3 FINALE - CLIENTS + LIVRAISON + SUPABASE
# UN SEUL FICHIER - A COLLER EN ENTIER DANS app.py
# CORRIGE : panier + menu == + confirmer unique + Comptabilite Centrale + Rapports PDF PDG + Inventaire + Inventaire Auto
# ============================================================
import streamlit as st
import pandas as pd
import hashlib
import os
import json
import urllib.parse
import base64
import tempfile
import requests
from datetime import datetime, date

try:
    import gspread
    from google.oauth2.service_account import Credentials
    HAS_GSPREAD = True
except ImportError:
    gspread = None
    Credentials = None
    HAS_GSPREAD = False

try:
    from fpdf import FPDF
    HAS_FPDF = True
except ImportError:
    FPDF = None
    HAS_FPDF = False

LOGO_PATH = "assets/Logo.png"
VERT_FONCE = "#062914"
VERT = "#0E4D2E"
OR = "#C8A040"
FOND = "#F7F8F5"

SUPABASE_URL = st.secrets["supabase"]["url"]
SUPABASE_KEY = st.secrets["supabase"]["key"]

from fpdf import FPDF
import urllib.parse

WHATSAPP_APGIV = "22890020232"
TEL_SERVICE_CLIENT = "90 98 11 91 / 99 12 88 18"


def generer_facture_pdf_apgiv(vente, items):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    _total_f = float(vente.get("total_fcfa", vente.get("total", vente.get("montant_total", 0))) or 0)
    _avance_f = float(vente.get("avance_fcfa", vente.get("avance", vente.get("montant_avance", 0))) or 0)
    _restant_f = vente.get("restant_fcfa", vente.get("restant", vente.get("montant_restant", None)))
    if _restant_f is None:
        _restant_f = _total_f - _avance_f
    _restant_f = float(_restant_f or 0)
    _statut_f = str(vente.get("statut", "")).upper()
    _est_credit_f = (_restant_f > 0) or (_statut_f in ["PARTIEL", "CREDIT", "CRÉDIT"])
    pdf.cell(0, 12, "APGIV - FACTURE", ln=True, align="C")
    if _est_credit_f:
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 10, "FACTURE A CREDIT - RESTANT A PAYER", ln=True, align="C")
    else:
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 10, "FACTURE PAYEE", ln=True, align="C")
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 7, "Comptabilite Centrale - Lome, Togo", ln=True, align="C")
    pdf.cell(0, 7, f"WhatsApp: (+228) 90 02 02 32 | Service Client: {TEL_SERVICE_CLIENT}", ln=True, align="C")
    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, f"Facture N: {vente.get('numero_facture', '')} | Date: {vente.get('date_vente', '')}", ln=True)
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 7, f"Client: {vente.get('nom_client', '')} ({vente.get('type_client', '')})", ln=True)
    pdf.cell(0, 7, f"Telephone: {vente.get('telephone_client', vente.get('telephone', ''))}", ln=True)
    pdf.cell(0, 7, f"Vendeur: {vente.get('vendeur', '')}", ln=True)
    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(80, 8, "Produit", border=1, align="C")
    pdf.cell(30, 8, "Prix", border=1, align="C")
    pdf.cell(25, 8, "Qte", border=1, align="C")
    pdf.cell(40, 8, "Sous-total", border=1, ln=True, align="C")
    pdf.set_font("Helvetica", "", 11)
    for it in items:
        _nom_it = it.get("produit_nom", it.get("nom", it.get("produit", "")))
        _prix_it = it.get("prix_unitaire_fcfa", it.get("prix", it.get("prix_unitaire", 0)))
        _qte_it = it.get("quantite", it.get("qte", 1))
        _st_it = it.get("sous_total", float(_prix_it or 0) * float(_qte_it or 0))
        pdf.cell(80, 8, str(_nom_it), border=1)
        pdf.cell(30, 8, f"{_prix_it} FCFA", border=1, align="C")
        pdf.cell(25, 8, str(_qte_it), border=1, align="C")
        pdf.cell(40, 8, f"{_st_it} FCFA", border=1, ln=True, align="C")
    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 9, f"TOTAL: {int(_total_f)} FCFA", ln=True)
    pdf.set_font("Helvetica", "", 12)
    pdf.cell(0, 8, f"AVANCE PAYEE: {int(_avance_f)} FCFA", ln=True)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, f"RESTANT A PAYER: {int(_restant_f)} FCFA", ln=True)
    pdf.set_font("Helvetica", "B", 12)
    if _est_credit_f:
        pdf.cell(0, 8, "STATUT: CREDIT - PARTIEL - A SOLDER", ln=True)
    else:
        pdf.cell(0, 8, "STATUT: PAYEE - SOLDEE", ln=True)
    if _restant_f > 0:
        pdf.set_font("Helvetica", "I", 10)
        pdf.cell(0, 7, "Merci de regler le restant. APGIV vous remercie.", ln=True)
    else:
        pdf.set_font("Helvetica", "I", 10)
        pdf.cell(0, 7, "Facture soldee. Merci pour votre achat. APGIV vous remercie.", ln=True)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    tmp.close()
    pdf.output(tmp.name)
    with open(tmp.name, "rb") as _f:
        _data = _f.read()
    try:
        os.remove(tmp.name)
    except Exception:
        pass
    return _data

def generer_numero_facture():
    """Numéro auto, séquentiel par jour, jamais répété. Ignore les anciens numéros heure type 102126."""
    from datetime import datetime
    today_str = datetime.now().strftime("%Y%m%d")
    prefix = f"APGIV-{today_str}-"
    try:
        rows = supa_get("ventes") or []
        max_num = 0
        for r in rows:
            num = str(r.get("numero_facture", ""))
            if num.startswith(prefix):
                try:
                    suffix = num.replace(prefix, "").strip()
                    n = int(suffix.split("-")[-1])
                    # Si n > 9999, c'est un ancien numéro heure 102126, on l'ignore
                    if n > 9999:
                        continue
                    if n > max_num:
                        max_num = n
                except:
                    pass
        nouveau = max_num + 1
        return f"{prefix}{nouveau:04d}"
    except Exception:
        return f"APGIV-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"


# --- CODE URGENCE : chargement après les fonctions supa_ ---

def _supa_headers():
    return {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation"
    }

def supa_get(table):
    r = requests.get(f"{SUPABASE_URL}/{table}?select=*", headers=_supa_headers(), timeout=15)
    if r.status_code >= 400:
        return []
    try:
        return r.json() or []
    except Exception:
        return []

def supa_get_where(table, col, val):
    import urllib.parse as _up
    _enc = _up.quote(str(val), safe='')
    r = requests.get(f"{SUPABASE_URL}/{table}?{col}=eq.{_enc}&select=*", headers=_supa_headers(), timeout=15)
    if r.status_code >= 400:
        return []
    try:
        return r.json() or []
    except Exception:
        return []


def supa_insert(table, data):
    _h = _supa_headers()
    _h["Prefer"] = "return=representation"
    r = requests.post(f"{SUPABASE_URL}/{table}?select=*", json=data, headers=_h, timeout=15)
    if r.status_code >= 400:
        try:
            st.error(f"Supabase {table} : {r.status_code} - {r.text[:1000]}")
        except Exception:
            pass
        try:
            st.write("Données envoyées :", data)
        except Exception:
            pass
        return None
    try:
        j = r.json()
        return j[0] if isinstance(j, list) and j else j
    except Exception:
        return None

def supa_update(table, id_col, id_val, data):
    # CORRECTION : encoder id_val pour le filtre eq. (ex: cle avec caracteres speciaux)
    id_val_enc = urllib.parse.quote(str(id_val), safe='')
    r = requests.patch(f"{SUPABASE_URL}/{table}?{id_col}=eq.{id_val_enc}", json=data, headers=_supa_headers(), timeout=15)
    r.raise_for_status()
    return r.json()

def supa_delete(table, id_col, id_val):
    import urllib.parse as _up
    _enc = _up.quote(str(id_val), safe='')
    r = requests.delete(f"{SUPABASE_URL}/{table}?{id_col}=eq.{_enc}", headers=_supa_headers(), timeout=30)
    return r.status_code in (200, 204)

def supa_update_stock(pid, stock):
    return supa_update("produits", "id", pid, {"stock_actuel": stock})

def supa_delete_all(table):
    r = requests.delete(f"{SUPABASE_URL}/{table}?id=neq.0&apikey={SUPABASE_KEY}", headers=_supa_headers())
    r.raise_for_status()
    return True

def supa_delete_where_nom_not(table, nom_garde):
    nom_enc = urllib.parse.quote(str(nom_garde), safe="")
    r = requests.delete(f"{SUPABASE_URL}/{table}?nom=neq.{nom_enc}&apikey={SUPABASE_KEY}", headers=_supa_headers())
    r.raise_for_status()
    return True

# --- CHARGEMENT CODE URGENCE DEPUIS SUPABASE ---
if "CODE_URGENCE_PDG" not in st.session_state:
    st.session_state["CODE_URGENCE_PDG"] = "URG-pdg-2026"
    try:
        _rows = supa_get("parametres")
        for _r in _rows:
            if _r.get("cle") == "CODE_URGENCE_PDG":
                st.session_state["CODE_URGENCE_PDG"] = _r.get("valeur")
                break
    except Exception:
        pass
CODE_URGENCE_PDG = st.session_state["CODE_URGENCE_PDG"]


# --- VÉRIFICATION UNIVERSELLE : PDG OU URGENCE ---
def verifier_acces(code_saisi, nom_agent=""):
    # 1. C'est le PDG ?
    if code_saisi == st.secrets.get("PDG_PASSWORD", "") and code_saisi != "":
        return True, "PDG", False
    # 2. C'est le Code Urgence + Nom agent ?
    if code_saisi == st.session_state.get("CODE_URGENCE_PDG", "") and code_saisi != "" and nom_agent.strip() != "":
        return True, f"🚨 {nom_agent} EN URGENCE", True
    return False, "", False


def charger_produits_supabase():
    try:
        rows = supa_get("produits")
        out = []
        for p in rows:
            out.append({"id": p.get("id"), "Produit": p.get("nom",""), "Prix Unitaire": p.get("prix_fcfa",0), "Prix Gros": p.get("prix_gros_fcfa", 0), "Stock": p.get("stock_actuel") or 0, "Lot": p.get("lot") or "-", "Peremption": p.get("peremption") or "-", "Famille": p.get("famille") or ""})
        if out:
            return out
    except Exception as e:
        st.warning(f"Supabase injoignable : {e}")
    return [{"Produit": "Ango Power", "Prix Unitaire": 14000, "Prix Gros": 12000, "Stock": 65, "Lot": "AP-25-01", "Peremption": "01/2027"}]

def charger_agents_supabase():
    try:
        rows = supa_get("agents")
        out = []
        for a in rows:
            out.append({"id": a.get("id"), "Nom": a.get("nom",""), "Code": a.get("code",""), "Type": a.get("type_agent") or "MLM", "Niveau": a.get("niveau","Starter"), "Parrain": a.get("parrain","PDG"), "Telephone": a.get("telephone",""), "Boutique": a.get("boutique","—"), "Commission": a.get("commission_fcfa") or 0})
        return out
    except Exception:
        return []

def supa_delete(table, id_col, id_val):
    id_val_enc = urllib.parse.quote(str(id_val), safe='')
    r = requests.delete(f"{SUPABASE_URL}/{table}?{id_col}=eq.{id_val_enc}&apikey={SUPABASE_KEY}", headers=_supa_headers(), timeout=15)
    r.raise_for_status()
    return True
import json

def charger_ventes():
    # UNE SEULE SOURCE : Supabase ventes + ventes_items. Plus de parametres / ventes_json.
    try:
        ventes_db = supa_get("ventes") or []
        items_db = supa_get("ventes_items") or []
    except Exception:
        return []

    by_vente = {}
    for it in items_db:
        by_vente.setdefault(it.get("vente_id"), []).append(it)

    out = []
    for v in ventes_db:
        its = by_vente.get(v.get("id"), [])
        sous_total = sum([float(x.get("sous_total", 0) or 0) for x in its])
        livraison = float(v.get("livraison_fcfa", 0) or 0)
        total = float(v.get("total_fcfa", 0) or 0)
        if total == 0:
            total = sous_total + livraison
        noms = ", ".join([f"{x.get('produit_nom','')} x{x.get('quantite',1)}" for x in its])
        qte_tot = sum([int(float(x.get("quantite", 0) or 0)) for x in its])
        out.append({
            "Date": str(v.get("date_vente",""))[:16].replace("T"," "),
            "Produit": noms,
            "Qte": qte_tot,
            "SousTotal": int(sous_total),
            "Livraison": int(livraison),
            "Zone": v.get("zone","") or "",
            "Total": int(total),
            "Paiement": v.get("paiement","Espèces") or "Espèces",
            "Agent": v.get("vendeur","") or "",
            "Code": v.get("numero_facture","") or "",
            "Lot": ", ".join([str(x.get("lot","-")) for x in its]) if its else "-",
            "Client": v.get("nom_client","") or "",
            "Telephone": v.get("telephone_client","") or "",
        })
    out.sort(key=lambda x: x["Date"], reverse=True)
    return out



def sauvegarder_ventes():
    try:
        data = json.dumps(st.session_state.get("ventes", []), default=str)
        rows = supa_get("parametres")
        existe = any(r.get("cle") == "ventes_json" for r in rows)
        if existe:
            supa_update("parametres", "cle", "ventes_json", {"valeur": data})
        else:
            supa_insert("parametres", {"cle": "ventes_json", "valeur": data})
    except Exception:
        pass

# ============================================================
# JOURNAL + ALERTE PDG - Transparence totale
# ============================================================
def charger_journal():
    try:
        rows = supa_get("parametres")
        for r in rows:
            if r.get("cle") == "journal_modifications":
                return json.loads(r.get("valeur") or "[]")
    except Exception:
        pass
    return []

def sauvegarder_journal(journal):
    try:
        data = json.dumps(journal, default=str)
        rows = supa_get("parametres")
        existe = any(r.get("cle") == "journal_modifications" for r in rows)
        if existe:
            supa_update("parametres", "cle", "journal_modifications", {"valeur": data})
        else:
            supa_insert("parametres", {"cle": "journal_modifications", "valeur": data})
    except Exception:
        pass

def alerter_pdg(message, vente_code):
    journal = charger_journal()
    journal.insert(0, {
        "date": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "qui": st.session_state.get("user", st.session_state.get("nom", "Inconnu")),
        "vente": vente_code,
        "message": message,
        "lu": False
    })
    sauvegarder_journal(journal[:200])

def page_historique_ventes():
    st.header("🧾 Historique des Ventes - Modifier / Annuler / Retélécharger")
    try:
        _prods = charger_produits_supabase()
        if _prods:
            st.session_state["produits"] = _prods
    except Exception:
        pass
    if not st.session_state.get("produits"):
        try:
            _rows = supa_get("produits") or []
            _out = [{"id": _p.get("id"), "Produit": _p.get("nom", ""), "Prix Unitaire": _p.get("prix_fcfa", 0), "Stock": _p.get("stock_actuel", 0)} for _p in _rows]
            if _out:
                st.session_state["produits"] = _out
        except Exception:
            pass

    # ===== ALERTE PDG =====
    journal = charger_journal()
    non_lus = [j for j in journal if not j.get("lu")]
    if non_lus:
        st.warning(f"🔔 {len(non_lus)} modification(s) / annulation(s) à vérifier par le PDG !")
        with st.expander("📋 Voir le journal des modifications et annulations"):
            for j in journal[:30]:
                icone = "✅ Lu" if j.get("lu") else "🔴 Non lu"
                st.write(f"{icone} | 📅 {j.get('date', '')} | 👤 {j.get('qui', '')} | Vente {j.get('vente', '')} | {j.get('message', '')}")
            if st.button("✅ Marquer tout comme lu (PDG)"):
                for j in journal:
                    j["lu"] = True
                sauvegarder_journal(journal)
                st.rerun()

    # ===== CHARGEMENT - UNE SEULE SOURCE : ventes + ventes_items =====
    ventes = []
    try:
        _rows = supa_get("ventes") or []
        # REGLE CREDIT : Historique = seulement Paye / Solde. Credit en cours reste dans Credit en cours
        def _est_credit_en_cours_h(v):
            _s = str(v.get("statut", v.get("Statut", "")) or "").upper()
            _r = float(v.get("restant_fcfa", v.get("restant", v.get("reste_a_payer", 0))) or 0)
            if "CREDIT" in _s or "PARTIEL" in _s:
                return True
            if _r > 0:
                return True
            return False
        _rows = [v for v in _rows if not _est_credit_en_cours_h(v)]
        _by_vente = {}
        _all_items = supa_get("ventes_items") or []
        for _v_tmp in _rows:
            _vid = str(_v_tmp.get("id"))
            _items = []
            try:
                _items = supa_get_where("ventes_items", "vente_id", _vid) or []
            except Exception:
                _items = []
            if not _items:
                # Filet : si par vente ça ne marche pas, on filtre dans le tout
                _items = [it for it in _all_items if str(it.get("vente_id")) == _vid]
            _by_vente[_v_tmp.get("id")] = _items
            _by_vente[_vid] = _items
        _vus = set()
        for _v in _rows:
            _vid = _v.get("id")
            if _vid in _vus:
                continue
            _vus.add(_vid)
            _lignes = []
            for _it in _by_vente.get(_vid, []):
                _prix = float(_it.get("prix_unitaire_fcfa", 0) or 0)
                _qte = int(float(_it.get("quantite", 1) or 1))
                _sous = float(_it.get("sous_total", 0) or 0) or (_prix * _qte)
                _lignes.append({"Produit": _it.get("produit_nom", ""), "Prix": _prix, "Qte": _qte, "sous_total": _sous})

            # FILET FINAL : si ventes_items est vide, on reconstruit depuis ventes elle-même
            if not _lignes:
                _prod = _v.get("Produit") or _v.get("produit") or ""
                _qte2 = int(float(_v.get("Qte") or _v.get("qte") or 1))
                _sous_v = float(_v.get("SousTotal") or _v.get("sous_total") or 0)
                if _prod:
                    _prix2 = int(_sous_v / _qte2) if _qte2 and _sous_v else 0
                    _lignes = [{"Produit": _prod, "Prix": _prix2, "Qte": _qte2, "sous_total": int(_sous_v)}]

            _liv = float(_v.get("livraison_fcfa", _v.get("livraison", 0)) or 0)
            _sous_calc = sum(l["sous_total"] for l in _lignes)
            _total_db = float(_v.get("total_fcfa", _v.get("total", 0)) or 0)
            # FIX LIVRAISON
            if _liv == 0 and _total_db != 0 and _sous_calc != 0 and _total_db > _sous_calc:
                _liv = _total_db - _sous_calc
            _total = int(_total_db) if _total_db else int(_sous_calc + _liv)
            ventes.append({
                "id": _vid, "Code": _v.get("numero_facture", ""), "numero_facture": _v.get("numero_facture", ""),
                "Client": _v.get("nom_client", "") or "", "Telephone": _v.get("telephone_client", _v.get("telephone", "")) or "",
                "Date": _v.get("date_vente", "") or "", "Agent": _v.get("vendeur", _v.get("agent", "")) or "",
                "Zone": _v.get("zone", "") or "", "Livraison": int(_liv), "Total": _total,
                "Paiement": _v.get("paiement", "Espèces") or "Espèces",
                "Restant": int(float(_v.get("restant_fcfa", _v.get("restant", _v.get("montant_restant", 0))) or 0)),
                "Statut": _v.get("statut", "VALIDEE") or "VALIDEE",
                "Motif_annulation": _v.get("motif_annulation", "") or "", "Annulee_le": _v.get("annulee_le", "") or "",
                "Annulee_par": _v.get("annulee_par", "") or "", "Total_avant_annulation": _v.get("total_avant_annulation", "") or "",
                "Lignes": _lignes,
            })
    except Exception as e:
        st.error(f"Impossible de charger l'Historique depuis Supabase : {e}")
        return

    if not ventes:
        st.info("Aucune vente pour le moment.")
        return

    # ===== FILTRES =====
    recherche = st.text_input("🔍 Rechercher (client, téléphone, N° facture)")
    ventes_filtrees = ventes
    if recherche:
        ventes_filtrees = [v for v in ventes_filtrees if recherche.lower() in str(v).lower()]
    filtre = st.selectbox("Afficher :", ["Toutes les ventes", "✅ Ventes payées (Restant = 0)", "💳 Ventes à crédit (Restant > 0)"], key="filtre_paiement_historique")
    if filtre == "✅ Ventes payées (Restant = 0)":
        ventes_filtrees = [v for v in ventes_filtrees if v.get("Restant", 0) == 0]
    elif filtre == "💳 Ventes à crédit (Restant > 0)":
        ventes_filtrees = [v for v in ventes_filtrees if v.get("Restant", 0) > 0]
    if not ventes_filtrees:
        st.info("Aucune vente trouvée pour cette recherche.")
        return

    for vrai_idx, vente in enumerate(reversed(ventes_filtrees)):
        est_annulee = vente.get("Statut") == "ANNULEE"
        titre = f"{'❌ ANNULÉE' if est_annulee else '✅'} 📄 {vente.get('Code', '')} | {vente.get('Client', '')}"
        if est_annulee:
            titre += f" | Motif: {vente.get('Motif_annulation', '')}"
        with st.expander(titre):
            st.write(f"**Client :** {vente.get('Client', '')} - {vente.get('Telephone', '')}")
            st.write(f"**Vendeur :** {vente.get('Agent', '')} | **Zone :** {vente.get('Zone', '')}")
            if est_annulee:
                st.error(f"Vente annulée le {vente.get('Annulee_le', '')} par {vente.get('Annulee_par', '')} - Motif : {vente.get('Motif_annulation', '')} - Total avant annulation : {vente.get('Total_avant_annulation', '')} F")
            st.write("**Produits :**")
            lignes = vente.get("Lignes", []) or []
            if not lignes:
                st.write("- ⚠ Produits perdus : vente sauvée sans lignes dans ventes_items. Total en base conservé.")
            for li in lignes:
                st.write(f"- {li.get('Produit', '')} | Lot: {li.get('Lot', '-')} | Qte: {li.get('Qte', 1)} | {int(float(li.get('Prix', 0) or 0))} F | Total ligne: {int(float(li.get('sous_total', 0) or 0))} F")
            _liv_aff = int(vente.get("Livraison", 0) or 0)
            _tot_aff = int(vente.get("Total", 0) or 0)
            if _tot_aff == 0 and lignes:
                _tot_aff = sum(int(l.get("sous_total", 0) or 0) for l in lignes) + _liv_aff
                vente["Total"] = _tot_aff
            st.write(f"**Livraison :** {_liv_aff} F | **TOTAL : {_tot_aff} F CFA**")
            if est_annulee:
                pdf_path = generer_facture_pdf(vente)
                if pdf_path:
                    with open(pdf_path, "rb") as f:
                        st.download_button("📄 Retélécharger PDF (Annulée)", f, file_name=f"Facture_ANNULEE_{vente.get('Code', '')}.pdf", key=f"pdf_ann_{vente.get('id', '')}_{vrai_idx}")
                continue
            col1, col2, col3 = st.columns(3)
            with col1:
                pdf_path = generer_facture_pdf(vente)
                if pdf_path:
                    with open(pdf_path, "rb") as f:
                        st.download_button("📄 Retélécharger PDF", f, file_name=f"Facture_{vente.get('Code', '')}.pdf", key=f"pdf_{vente.get('id', '')}_{vrai_idx}")
            with col2:
                if st.button("✏ Modifier", key=f"mod_{vente.get('id', '')}_{vrai_idx}"):
                    st.session_state[f"edit_{vrai_idx}"] = True
                    st.session_state[f"annuler_{vrai_idx}"] = False
            with col3:
                if st.button("🗑 Annuler Vente", key=f"ann_{vente.get('id', '')}_{vrai_idx}"):
                    st.session_state[f"annuler_{vrai_idx}"] = True
                    st.session_state[f"edit_{vrai_idx}"] = False

            # ===== MODIFIER =====
            if st.session_state.get(f"edit_{vrai_idx}"):
                st.markdown("---")
                st.subheader(f"✏ Modifier la vente {vente.get('Code', '')}")
                ancien_total = int(vente.get("Total", 0) or 0)
                ancien_resume = ", ".join([f"{l.get('Produit')} x{l.get('Qte')}" for l in lignes])
                nouveau_client = st.text_input("Client", vente.get("Client", ""), key=f"cli_{vrai_idx}")
                nouveau_tel = st.text_input("Téléphone", vente.get("Telephone", ""), key=f"tel_{vrai_idx}")
                nouveau_paiement = st.selectbox("Mode de paiement", ["Espèces", "Orange Money", "MTN MoMo", "Virement", "Autre"], index=0, key=f"pay_{vrai_idx}")
                st.write("**1. Modifier quantités / Supprimer un produit :**")
                nouvelles_lignes = []
                for li_idx, li in enumerate(lignes):
                    c1, c2, c3 = st.columns([3, 1, 1])
                    with c1:
                        st.write(f"{li.get('Produit', '')} (Lot {li.get('Lot', '-')}) - {int(float(li.get('Prix', 0) or 0))} F")
                    with c2:
                        nq = st.number_input("Qte", min_value=0, value=int(li.get("Qte", 1)), key=f"q_{vrai_idx}_{li_idx}")
                    with c3:
                        sup = st.checkbox("Suppr.", key=f"s_{vrai_idx}_{li_idx}")
                    if not sup and nq > 0:
                        _copie = dict(li)
                        _copie["Qte"] = nq
                        _copie["sous_total"] = int(nq * float(_copie.get("Prix", 0) or 0))
                        _copie["Total"] = _copie["sous_total"]
                        nouvelles_lignes.append(_copie)
                st.write("**2. ➕ Ajouter un produit :**")
                noms_produits = []
                for p in st.session_state.get("produits", []):
                    _np = p.get("Produit") or p.get("nom") or p.get("Nom") or ""
                    if _np and _np not in noms_produits:
                        noms_produits.append(_np)
                liste_choix = ["-- Choisir --"] + sorted(noms_produits)
                choix_prod = st.selectbox("Produit à ajouter", liste_choix, key=f"ajout_prod_{vrai_idx}")
                qte_ajout = 1
                prod_info = None
                if choix_prod != "-- Choisir --":
                    prod_info = next((p for p in st.session_state.get("produits", []) if (p.get("Produit") or p.get("nom") or p.get("Nom")) == choix_prod), None)
                    if prod_info:
                        st.info(f"💰 Prix : {prod_info.get('Prix Unitaire', 0)} F CFA | 📦 Stock dispo : {prod_info.get('Stock', 0)}")
                        qte_ajout = st.number_input("Quantité à ajouter", min_value=1, value=1, key=f"ajout_qte_{vrai_idx}")
                st.markdown("**🔐 Qui modifie ? - Obligatoire**")
                type_modif = st.selectbox("Qui modifie ?", ["👑 PDG", "👤 Agent vendeur"], key=f"type_modif_{vrai_idx}")
                nom_modif = ""
                code_modif = ""
                if type_modif == "👑 PDG":
                    code_modif = st.text_input("Code PDG / Code Urgence", type="password", key=f"code_pdg_modif_{vrai_idx}")
                    nom_modif = st.text_input("Si PDG absent - Ton nom d'agent :", key=f"nom_urg_modif_{vrai_idx}", placeholder="Ex: Diane")
                else:
                    nom_modif = st.text_input("Nom de l'agent vendeur", key=f"nom_modif_{vrai_idx}")
                    code_modif = st.text_input("Code agent vendeur", key=f"code_modif_{vrai_idx}")
                if st.button("💾 Enregistrer les modifications", key=f"save_{vrai_idx}"):
                    if type_modif == "👑 PDG":
                        est_pin = hashlib.sha256(code_modif.encode()).hexdigest() == hashlib.sha256(st.session_state.pin.encode()).hexdigest()
                        est_urg = (code_modif == st.session_state.get("CODE_URGENCE_PDG", "") and code_modif != "" and nom_modif.strip() != "")
                        if not est_pin and not est_urg:
                            st.error("❌ Code PDG incorrect.")
                            st.stop()
                        qui_modifie = f"🚨 {nom_modif.strip()} (URGENCE - PDG absent)" if est_urg else "PDG"
                    else:
                        if not nom_modif.strip() or not code_modif.strip():
                            st.warning("⛔ Entrez Nom + Code.")
                            st.stop()
                        qui_modifie = f"{nom_modif.strip()} (Code: {code_modif.strip()})"
                    if type_modif == "👤 Agent vendeur":
                        from datetime import datetime as _dt
                        _dv = str(vente.get("Date", ""))[:10]
                        _today = _dt.now().strftime("%d/%m/%Y")
                        _dv_n = _dv
                        if "-" in _dv and len(_dv) == 10:
                            try:
                                _dv_n = _dt.strptime(_dv, "%Y-%m-%d").strftime("%d/%m/%Y")
                            except Exception:
                                pass
                        if _dv_n != _today:
                            st.warning(f"⛔ Agent : seulement les ventes d'aujourd'hui ({_today}). Cette vente est du {_dv_n}.")
                            st.stop()
                    if prod_info and choix_prod != "-- Choisir --":
                        _trouve = False
                        # --- Type pour LE produit qu'on ajoute maintenant dans la modification ---
                        type_vente_ajout = st.segmented_control(
                            "Type de Vente - pour ce produit ajouté",
                            ["Détail - Prix Unitaire", "Gros - Prix Gros"],
                            default="Détail - Prix Unitaire",
                            key=f"type_ajout_{vente.get('id')}"
                        )

                        for nl in nouvelles_lignes:
                            if nl.get("Produit") == choix_prod:
                                # Règle 1 : on garde le Prix déjà dans la ligne, on ne le recalcule pas
                                _nouvelle_qte = int(nl.get("Qte", 0)) + int(qte_ajout)
                                _prix_existant = float(nl.get("Prix", 0) or 0)
                                nl["Qte"] = _nouvelle_qte
                                nl["sous_total"] = int(_nouvelle_qte * _prix_existant)
                                nl["Total"] = nl["sous_total"]
                                _trouve = True

                        if not _trouve:
                            # Règle 2 : nouveau produit -> on prend le Type choisi juste au-dessus
                            if "Gros" in str(type_vente_ajout):
                                _pa = float(prod_info.get("Prix Gros") or prod_info.get("Prix Unitaire") or 0)
                            else:
                                _pa = float(prod_info.get("Prix Unitaire", 0) or 0)
                            _q = int(qte_ajout)
                            nouvelles_lignes.append({"Produit": choix_prod, "Qte": _q, "Prix": _pa, "Lot": prod_info.get("Lot", "-"), "sous_total": int(_q * _pa), "Total": int(_q * _pa)})

                    for li in lignes:
                        for p in st.session_state.get("produits", []):
                            if (p.get("Produit") or p.get("nom")) == li.get("Produit"):
                                p["Stock"] = int(float(p.get("Stock", 0) or 0)) + int(li.get("Qte", 1))
                    for nl in nouvelles_lignes:
                        for p in st.session_state.get("produits", []):
                            if (p.get("Produit") or p.get("nom")) == nl.get("Produit"):
                                p["Stock"] = int(float(p.get("Stock", 0) or 0)) - int(nl.get("Qte", 1))
                    nouveau_total = int(sum(int(l.get("Qte", 1)) * float(l.get("Prix", 0) or 0) for l in nouvelles_lignes) + float(vente.get("Livraison", 0) or 0))
                    vente["Lignes"] = nouvelles_lignes
                    vente["Client"] = nouveau_client
                    vente["Telephone"] = nouveau_tel
                    vente["Paiement"] = nouveau_paiement
                    vente["Total"] = nouveau_total
                    try:
                        supa_update("ventes", "id", vente.get("id"), {"nom_client": nouveau_client, "telephone_client": nouveau_tel, "paiement": nouveau_paiement, "total_fcfa": nouveau_total, "livraison_fcfa": int(float(vente.get("Livraison", 0) or 0))})
                    except Exception as e:
                        st.warning(f"Update ventes : {e}")
                    try:
                        supa_delete("ventes_items", "vente_id", vente.get("id"))
                        for nl in nouvelles_lignes:
                            supa_insert("ventes_items", {"vente_id": vente.get("id"), "produit_nom": nl.get("Produit", ""), "quantite": int(nl.get("Qte", 1)), "prix_unitaire_fcfa": float(nl.get("Prix", 0) or 0), "sous_total": int(nl.get("sous_total", 0) or 0), "lot": nl.get("Lot", "-")})
                    except Exception as e:
                        st.warning(f"Update ventes_items : {e}")
                        st.cache_data.clear()
                        st.rerun()
                    if "sauvegarder_produits" in globals():
                        try:
                            sauvegarder_produits()
                        except Exception:
                            pass
                    nouveau_resume = ", ".join([f"{l.get('Produit')} x{l.get('Qte')}" for l in nouvelles_lignes])
                    try:
                        alerter_pdg(f"✏ MODIFIÉE par {qui_modifie} | Avant: {ancien_resume} = {ancien_total}F | Après: {nouveau_resume} = {nouveau_total}F | Client: {nouveau_client}", vente.get("Code", ""))
                    except Exception:
                        pass
                    try:
                        _journal = charger_journal()
                    except Exception:
                        _journal = []
                    _journal.insert(0, {"date": datetime.now().strftime("%d/%m/%Y %H:%M"), "qui": qui_modifie, "vente": vente.get("Code", ""), "action": f"MODIFIÉE par {qui_modifie}", "details": f"Vente {vente.get('Code', '')} modifiée par {qui_modifie}", "lu": False})
                    try:
                        sauvegarder_journal(_journal)
                    except Exception:
                        pass
                    st.session_state[f"edit_{vrai_idx}"] = False
                    st.success(f"✅ Vente modifiée ! {ancien_total} F -> {nouveau_total} F. Stock mis à jour.")
                    st.rerun()
                if st.button("❌ Fermer sans enregistrer", key=f"close_edit_{vrai_idx}"):
                    st.session_state[f"edit_{vrai_idx}"] = False
                    st.rerun()

            # ===== ANNULER =====
            if st.session_state.get(f"annuler_{vrai_idx}"):
                st.markdown("---")
                st.subheader(f"🗑 Annuler la vente {vente.get('Code', '')}")
                st.warning(f"Tu vas annuler : {vente.get('Client', '')} - {vente.get('Total', '')} F CFA")
                st.write("Produits qui vont revenir en stock :")
                for li in lignes:
                    st.write(f"- {li.get('Produit', '')} x {li.get('Qte', '')}")
                st.markdown("**🔐 Qui annule ?**")
                type_annul = st.selectbox("Qui annule ?", ["👑 PDG", "👤 Agent vendeur"], key=f"type_annul_{vrai_idx}")
                nom_annul = ""
                code_annul = ""
                if type_annul == "👑 PDG":
                    code_annul = st.text_input("Code PDG / Code Urgence", type="password", key=f"code_pdg_annul_{vrai_idx}")
                    nom_annul = st.text_input("Si PDG absent - Ton nom d'agent :", key=f"nom_urg_annul_{vrai_idx}", placeholder="Ex: Diane")
                else:
                    nom_annul = st.text_input("Nom de l'agent vendeur", key=f"nom_annul_{vrai_idx}")
                    code_annul = st.text_input("Code agent vendeur", key=f"code_annul_{vrai_idx}")
                confirm = st.checkbox("✅ Oui, je confirme l'annulation", key=f"confirm_ann_{vrai_idx}")
                motif = st.text_input("Motif d'annulation obligatoire", key=f"motif_ann_{vrai_idx}")
                if st.button("🗑 Confirmer l'annulation", key=f"conf_ann_{vrai_idx}"):
                    if type_annul == "👑 PDG":
                        est_pin = hashlib.sha256(code_annul.encode()).hexdigest() == hashlib.sha256(st.session_state.pin.encode()).hexdigest()
                        est_urg = (code_annul == st.session_state.get("CODE_URGENCE_PDG", "") and code_annul != "" and nom_annul.strip() != "")
                        if not est_pin and not est_urg:
                            st.error("❌ Code PDG incorrect.")
                            st.stop()
                        qui_modifie = f"🚨 {nom_annul.strip()} (URGENCE - PDG absent)" if est_urg else "PDG"
                    else:
                        if not nom_annul.strip() or not code_annul.strip():
                            st.warning("🕵 Entrez Nom + Code")
                            st.stop()
                        qui_modifie = f"{nom_annul.strip()} (Code: {code_annul.strip()})"
                    if type_annul == "👤 Agent vendeur":
                        from datetime import datetime as _dt
                        _dv = str(vente.get("Date", ""))[:10]
                        _today = _dt.now().strftime("%d/%m/%Y")
                        _dv_n = _dv
                        if "-" in _dv and len(_dv) == 10:
                            try:
                                _dv_n = _dt.strptime(_dv, "%Y-%m-%d").strftime("%d/%m/%Y")
                            except Exception:
                                pass
                        if _dv_n != _today:
                            st.warning(f"⛔ Agent : seulement les ventes d'aujourd'hui ({_today}).")
                            st.stop()
                    if not confirm:
                        st.error("Coche la case de confirmation d'abord.")
                    elif not motif.strip():
                        st.error("Mets un motif d'annulation.")
                    else:
                        ancien_total = int(vente.get("Total", 0) or 0)
                        for li in lignes:
                            for p in st.session_state.get("produits", []):
                                if (p.get("Produit") or p.get("nom")) == li.get("Produit"):
                                    p["Stock"] = int(float(p.get("Stock", 0) or 0)) + int(li.get("Qte", 1))
                        vente["Statut"] = "ANNULEE"
                        vente["Motif_annulation"] = motif.strip()
                        vente["Annulee_le"] = datetime.now().strftime("%d/%m/%Y %H:%M")
                        vente["Annulee_par"] = qui_modifie
                        vente["Total_avant_annulation"] = ancien_total
                        try:
                            # 1. L'essentiel : passe la vente en ANNULEE - cette colonne existe
                            supa_update("ventes", "id", vente.get("id"), {"statut": "ANNULEE"})
                        except Exception as e:
                            st.warning(f"Update annulation : {e}")
                        # 2. Les détails : on essaie, mais si les colonnes n'existent pas dans Supabase, on ne bloque pas
                        try:
                            supa_update("ventes", "id", vente.get("id"), {"motif_annulation": motif.strip()})
                        except Exception:
                            pass
                        try:
                            supa_update("ventes", "id", vente.get("id"), {"annulee_par": qui_modifie})
                        except Exception:
                            pass
                        try:
                            supa_update("ventes", "id", vente.get("id"), {"total_avant_annulation": ancien_total})
                        except Exception:
                            pass

                        if "sauvegarder_produits" in globals():
                            try:
                                sauvegarder_produits()
                            except Exception:
                                pass
                        try:
                            alerter_pdg(f"🗑 ANNULÉE par {qui_modifie} | {vente.get('Code', '')} = {ancien_total}F | Motif: {motif.strip()} | Client: {vente.get('Client', '')}", vente.get("Code", ""))
                        except Exception:
                            pass
                        try:
                            _journal = charger_journal()
                        except Exception:
                            _journal = []
                        _journal.insert(0, {"date": datetime.now().strftime("%d/%m/%Y %H:%M"), "qui": qui_modifie, "vente": vente.get("Code", ""), "action": f"ANNULÉE par {qui_modifie}", "details": f"Vente {vente.get('Code', '')} annulée par {qui_modifie} - Motif: {motif.strip()}", "lu": False})
                        try:
                            sauvegarder_journal(_journal)
                        except Exception:
                            pass
                        st.session_state[f"annuler_{vrai_idx}"] = False
                        st.success(f"✅ Vente {vente.get('Code', '')} annulée ! Stock rendu. Total avant : {ancien_total} F.")
                        st.rerun()

def sauvegarder_produits():
    # Sauvegarde le stock dans la vraie table Supabase "produits"
    for p in st.session_state.get("produits", []):
        try:
            pid = p.get("id")
            if pid is None:
                continue
            # La colonne stock dans Supabase s'appelle "stock"
            supa_update("produits", "id", pid, {"stock": int(p.get("Stock", 0))})
        except Exception:
            pass    


def charger_temoignages_supabase():
    try:
        rows = supa_get("temoignages")
        return [{"id": t.get("id"), "Client": t.get("client",""), "Produit": t.get("produit",""), "Note": t.get("note",5), "Message": t.get("message",""), "Date": t.get("date","")} for t in rows]
    except Exception:
        return [{"id": None, "Client": "Maman Chantal", "Produit": "Ango Power", "Note": 5, "Message": "Mon mari est redevenu jeune, merci APGIV!", "Date": "01/11/2026"}]

def charger_clients_supabase():
    try:
        rows = supa_get("clients")
        out = []
        for c in rows:
            out.append({"id": c.get("id"), "Nom": c.get("nom",""), "Telephone": c.get("telephone",""), "Pays": c.get("pays", "Togo"), "Ville": c.get("ville", ""), "Commune": c.get("commune", ""), "Quartier": c.get("quartier",""), "Type": c.get("type_client","Particulier")})
        return out
    except Exception:
        return [{"Nom": "M. Kodjo", "Telephone": "90 12 34 56", "Pays": "Togo", "Ville": "", "Commune": "", "Quartier": "Agoe", "Type": "Particulier"}]

def charger_zones_supabase():
    try:
        rows = supa_get("zones_livraison")
        out = []
        for z in rows:
            out.append({"id": z.get("id"), "Nom": z.get("nom",""), "Frais": z.get("frais_fcfa",0), "Delai": z.get("delai_texte",""), "Seuil": z.get("gratuite_des_fcfa",0)})
        if out:
            return out
    except Exception:
        pass
    return [
        {"Nom": "Retrait Siege - Gratuit", "Frais": 0, "Delai": "Immediat", "Seuil": 0},
        {"Nom": "Grand Lome", "Frais": 1000, "Delai": "24h", "Seuil": 50000},
        {"Nom": "Peripherie Lome", "Frais": 1500, "Delai": "24-48h", "Seuil": 0},
        {"Nom": "Autres villes Togo", "Frais": 2500, "Delai": "48-72h", "Seuil": 0},
        {"Nom": "Sous-region - Sur devis", "Frais": 0, "Delai": "3-7 jours", "Seuil": 0},
    ]

def calculer_livraison(zone_nom, sous_total, zones):
    z = next((x for x in zones if x["Nom"]==zone_nom), None)
    if not z:
        return 0, ""
    frais = int(z["Frais"])
    if z["Seuil"] and sous_total >= int(z["Seuil"]):
        return 0, f"Livraison OFFERTE - {zone_nom} (seuil {z['Seuil']} atteint)"
    if frais == 0:
        return 0, f"Zone : {zone_nom} - {z['Delai']}"
    return frais, f"Zone : {zone_nom} - {z['Delai']} - Frais {frais} F"

# CORRECTION 1 : charger_pin / sauvegarder_pin DOIVENT etre definis AVANT leur utilisation dans st.session_state
def charger_pin():
    try:
        rows = supa_get("parametres")
        for r in rows:
            if r.get("cle") == "pin_proprio":
                return r.get("valeur")
    except Exception:
        pass
    return "1234"

def sauvegarder_pin(new_pin):
    try:
        rows = supa_get("parametres")
        existe = False
        for r in rows:
            if r.get("cle") == "pin_proprio":
                existe = True
        if existe:
            supa_update("parametres", "cle", "pin_proprio", {"valeur": new_pin})
        else:
            supa_insert("parametres", {"cle": "pin_proprio", "valeur": new_pin})
    except Exception as e:
        print("Erreur sauvegarder_pin:", e)

st.set_page_config(page_title="APGIV OS Gestion", page_icon="Logo(1).png", layout="wide", 
    initial_sidebar_state="expanded",
    menu_items={}
)
st.markdown("""
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {visibility: hidden;}
.stDeployButton {display: none;}
[data-testid="stToolbar"] {display: none;}
</style>
""", unsafe_allow_html=True)


def get_logo_b64():
    if os.path.exists(LOGO_PATH):
        with open(LOGO_PATH, "rb") as f:
            return base64.b64encode(f.read()).decode()
    return ""
logo_b64 = get_logo_b64()

if "entrer" not in st.session_state:
    st.session_state.entrer = False
if not st.session_state.entrer:
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if os.path.exists(LOGO_PATH):
            st.image(LOGO_PATH, width="stretch")
        st.markdown("<h2 style='text-align: center;'>APGIV OS GESTION</h2>", unsafe_allow_html=True)
        st.markdown("<p style='text-align: center;'>Gestion & Controle - Acces 100% Securise</p>", unsafe_allow_html=True)
        st.write("")
        if st.button("ENTRER ➡", width="stretch"):
            st.session_state.entrer = True
            st.rerun()
    st.stop()

def get_client():
    if not HAS_GSPREAD:
        raise Exception("gspread non installe")
    creds = Credentials.from_service_account_info(dict(st.secrets["gcp_service_account"]), scopes=["https://www.googleapis.com/auth/spreadsheets","https://www.googleapis.com/auth/drive"])
    return gspread.authorize(creds)

def get_users():
    try:
        sh = get_client().open("APGIV-Config")
        ws = sh.sheet1
        users = {}
        for row in ws.get_all_values()[1:]:
            if len(row) >= 3 and row[0]:
                users[row[0].strip().lower()] = {"pwd_hash": row[1].strip(), "role": row[2].strip()}
        if users:
            return users
    except Exception:
        pass
    try:
        return dict(st.secrets["users"])
    except Exception:
        return {}

def check_password():
    if "auth" not in st.session_state:
        st.session_state["auth"] = False
        st.session_state["role"] = None
    if st.session_state["auth"]:
        return True
    st.title("🔒 APGIV OS Gestion - Accès Securisé")
    st.warning("Acces reservé au personnel APGIV. Veuillez vous connecter.")
    user = st.text_input("Utilisateur").strip().lower()
    pwd = st.text_input("Mot de passe", type="password")
    if st.button("Se connecter"):
        users = get_users()
        h = hashlib.sha256(pwd.encode()).hexdigest()
        if user in users and h == users[user]["pwd_hash"]:
            st.session_state["auth"] = True
            st.session_state["role"] = users[user]["role"]
            st.session_state["user"] = user
            st.rerun()
        else:
            st.error("Identifiants incorrects.")
    return False

if not check_password():
    st.stop()

st.markdown(f"""
<style>
    .stApp {{ background:{FOND}; }}
    .block-container {{ padding-top: 0.5rem !important; }}
    header[data-testid="stHeader"] {{ background: transparent !important; height: 0px !important; }}
    [data-testid="collapsedControl"] {{ display: block !important; visibility: visible !important; color: {VERT_FONCE} !important; z-index: 99999 !important; }}
    [data-testid="stSidebar"] {{ background: linear-gradient(180deg, {VERT_FONCE} 0%, #0A3D1F 100%) !important; border-right: 3px solid {OR} !important; }}
    div[data-testid="stRadio"] {{ gap:12px; }}
    div[data-testid="stRadio"] > div {{ gap:12px; }}
    div[data-testid="stRadio"] label {{ background: transparent !important; border: 1.5px solid rgba(255,255,255,0.7) !important; border-radius: 22px !important; padding: 12px 18px !important; color: white !important; font-weight: 600 !important; }}
    div[data-testid="stRadio"] label[data-checked="true"] {{ background: linear-gradient(90deg, #1DB954, #0E8A3E) !important; border-left: 5px solid {OR} !important; font-weight: 800 !important; }}
    .apgiv-header-final {{ width: 100vw; margin-left: -5rem; margin-right: -5rem; height: 92px; background: #FFFFFF; display: flex; position: relative; overflow: hidden; box-shadow: 0 4px 24px rgba(0,0,0,0.07); border-bottom: 1px solid #E8EAEF; margin-bottom: 24px; }}
    .apgiv-logo-box {{ width: 88px; background: #FFFFFF; display: flex; align-items: center; justify-content: center; flex-shrink: 0; z-index: 5; }}
    .apgiv-logo-box img {{ width: 72px; height: auto; border-radius: 0; object-fit: contain; background: white; padding: 4px; }}
    .apgiv-header-content {{ flex: 1; background: white; display: flex; flex-direction: column; justify-content: center; padding-left: 22px; z-index: 3; }}
    .apgiv-title-line {{ display: flex; align-items: baseline; gap: 8px; line-height: 1; }}
    .apgiv-title-os {{ font-weight: 900; font-size: 26px; color: #0E4D2E; }}
    .apgiv-title-gestion {{ font-weight: 800; font-size: 26px; color: #C8A040; }}
    .apgiv-slogan {{ font-size: 12.5px; color: #000000; font-style: italic; font-weight: 500; margin-top: 6px; border-top: 1px solid #EDEEF2; padding-top: 5px; display: inline-block; width: fit-content; padding-right: 20px; }}
    .apgiv-waves {{ position: absolute; right: 0; top: 0; width: 58%; height: 100%; z-index: 2; pointer-events: none; }}
    .wave {{ position: absolute; right: -10%; width: 110%; height: 55px; border-radius: 100% 0 0 0; }}
    .wave-1 {{ bottom: -18px; background: #0E4D2E; transform: rotate(-6deg) skewX(-12deg); opacity: 0.95; }}
    .wave-2 {{ bottom: -2px; background: linear-gradient(90deg, #C8A040 0%, #E8C86A 50%, #C8A040 100%); height: 22px; transform: rotate(-7deg) skewX(-12deg); box-shadow: 0 2px 10px rgba(200,160,64,0.4); z-index: 3; }}
    .wave-3 {{ top: -8px; right: -15%; width: 115%; height: 68px; background: linear-gradient(105deg, #062914 0%, #0E4D2E 40%, #1A6B3C 65%, #C8A040 90%, #E8C86A 100%); transform: rotate(-8deg) skewX(-10deg); opacity: 0.98; clip-path: ellipse(90% 80% at 80% 20%); }}
    .kpi-card {{ background:white; border-radius:18px; padding:18px 20px; box-shadow: 0 8px 24px rgba(0,0,0,0.08); display:flex; align-items:flex-start; gap:16px; position:relative; overflow:hidden; height:115px; border:1px solid #EAECF0; }}
    .kpi-card::before {{ content:''; position:absolute; top:0; left:0; width:6px; height:100%; }}
    .kpi-ventes::before {{ background: #0E4D2E; }}
    .kpi-alerte::before {{ background: linear-gradient(180deg, #F97316, #EF4444); }}
    .kpi-top::before {{ background: #0E4D2E; }}
    .kpi-icon {{ width:48px; height:48px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:22px; flex-shrink:0; color:white; }}
    .kpi-icon-ventes {{ background: #0E4D2E; }}
    .kpi-icon-alerte {{ background: #F97316; }}
    .kpi-icon-top {{ background: #0E4D2E; }}
    .section-header {{ background: linear-gradient(90deg, #062914 0%, #0E4D2E 55%, #C8A040 100%); border-radius:14px; padding:14px 20px; display:flex; align-items:center; gap:14px; box-shadow: 0 6px 18px rgba(10,46,28,0.25); border:1.5px solid #C8A040; margin:18px 0 14px 0; }}
    .section-header-gold-bar {{ width:5px; height:22px; background:#C8A040; border-radius:10px; }}
</style>
""", unsafe_allow_html=True)

if 'stock' not in st.session_state:
    st.session_state.stock = charger_produits_supabase()
if 'agents' not in st.session_state:
    st.session_state.agents = charger_agents_supabase()
if 'temoignages' not in st.session_state:
    st.session_state.temoignages = charger_temoignages_supabase()
if 'clients' not in st.session_state:
    st.session_state.clients = charger_clients_supabase()
if 'zones' not in st.session_state:
    st.session_state.zones = charger_zones_supabase()
if 'ventes' not in st.session_state:
    st.session_state.ventes = charger_ventes()
if 'panier' not in st.session_state:
    st.session_state.panier = []
if 'pin' not in st.session_state:
    st.session_state.pin = charger_pin()
if 'auth_compta' not in st.session_state:
    st.session_state.auth_compta = False
if 'derniere_vente' not in st.session_state:
    st.session_state.derniere_vente = None
if 'tel_PDG' not in st.session_state:
    st.session_state.tel_PDG = ""
def generer_facture_pdf(vente):
    if not HAS_FPDF:
        st.error("Installe fpdf2 : pip install fpdf2")
        return None
# FIX NUMERO : Le PDF utilisait 'Code' (APG-001) au lieu de 'numero_facture' (APGIV-...-0001)
    # On force Code = numero_facture pour tous les appels : Tableau + Historique
    try:
        _num = vente.get("numero_facture") or vente.get("N Facture") or vente.get("N° Facture") or vente.get("Code") or ""
        _num = str(_num).strip()
        vente = dict(vente)
        vente["Code"] = _num
        vente["N Facture"] = _num
        vente["numero_facture"] = _num
        # Si Date manque (vente Supabase), on prend date_vente
        if not vente.get("Date"):
            vente["Date"] = str(vente.get("date_vente") or vente.get("Date") or "")
    except Exception:
        pass

    VERT = (6, 41, 20) # #062914
    OR = (200, 160, 64) # #C8A040
    OR_CLAIR = (245, 235, 210)
    GRIS_CLAIR = (245, 245, 242)
    GRIS_TEXTE = (80, 80, 80)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    # ===== CONTOUR DOUBLE ESTHÉTIQUE =====
    # Contour extérieur OR
    pdf.set_draw_color(*OR)
    pdf.set_line_width(0.9)
    pdf.rect(4, 4, 202, 289)
    # Contour intérieur VERT FONCÉ
    pdf.set_draw_color(*VERT)
    pdf.set_line_width(0.4)
    pdf.rect(6.5, 6.5, 197, 284)

    # On se place à l'intérieur du cadre
    pdf.set_xy(12, 11)

    # ===== BANDEAU HAUT VERT FONCÉ =====
    pdf.set_fill_color(*VERT)
    pdf.rect(12, 11, 186, 28, 'F')

    # Logo dans le bandeau
    if os.path.exists(LOGO_PATH):
        pdf.image(LOGO_PATH, x=15, y=13, w=32)

    # Titre dans le bandeau
    pdf.set_xy(52, 14)
    pdf.set_font("Arial", 'B', 20)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(120, 9, "APGIV OS Gestion", new_x="LMARGIN", new_y="NEXT", align='L')
    pdf.set_x(52)
    pdf.set_font("Arial", 'I', 10)
    pdf.set_text_color(*OR)
    pdf.cell(120, 6, "L'Excellence au Naturel", new_x="LMARGIN", new_y="NEXT", align='L')
    pdf.set_x(52)
    pdf.set_font("Arial", '', 7.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(120, 5, "Produits 100% Naturels | Lome - Togo", new_x="LMARGIN", new_y="NEXT", align='L')

    # Ligne OR sous bandeau
    pdf.set_draw_color(*OR)
    pdf.set_line_width(1.2)
    pdf.line(12, 39, 198, 39)
    pdf.ln(4)

    # ===== TITRE FACTURE =====
    pdf.set_x(12)
    pdf.set_font("Arial", 'B', 17)
    pdf.set_text_color(*VERT)
    pdf.cell(95, 10, "FACTURE", new_x="END", new_y="LAST", align='L')
    # Numéro facture à droite
    pdf.set_font("Arial", 'B', 10)
    pdf.set_text_color(*OR)
    pdf.cell(91, 10, f"N° {vente.get('Code', '')} / {vente.get('Date','')[:10]}", new_x="LMARGIN", new_y="NEXT", align='R')
    pdf.set_draw_color(*OR)
    pdf.set_line_width(0.4)
    pdf.line(12, pdf.get_y()+1, 198, pdf.get_y()+1)
    pdf.ln(4)

    # ===== BLOC CLIENT / VENDEUR =====
    y_start = pdf.get_y()
    pdf.set_fill_color(*GRIS_CLAIR)
    pdf.rect(12, y_start, 186, 22, 'F')
    pdf.set_xy(15, y_start+2)
    pdf.set_font("Arial", 'B', 10)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(90, 6, f"Client : {vente.get('Client','')}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(15)
    pdf.set_font("Arial", '', 9.5)
    pdf.cell(90, 6, f"Tel : {vente.get('Telephone','')}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Arial", '', 9.5)
    pdf.set_text_color(*GRIS_TEXTE)
    pdf.set_xy(115, y_start+2)
    pdf.cell(80, 6, f"Date : {vente.get('Date','')}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(115)
    pdf.cell(80, 6, f"Vendeur : {vente.get('Agent','')} ({vente.get('Code','')})", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(115)
    pdf.cell(80, 6, f"Zone : {vente.get('Zone','-')}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(y_start + 25)

    # ===== TABLEAU PRODUITS =====
    pdf.set_font("Arial", 'B', 10)
    pdf.set_fill_color(*VERT)
    pdf.set_text_color(255, 255, 255)
    pdf.set_draw_color(*VERT)
    pdf.set_x(12)
    pdf.cell(62, 10, " Produit", 1, 0, 'L', True)
    pdf.cell(22, 10, "Lot", 1, 0, 'C', True)
    pdf.cell(18, 10, "Qte", 1, 0, 'C', True)
    pdf.cell(38, 10, "Prix U.", 1, 0, 'C', True)
    pdf.cell(46, 10, "Total", 1, 0, 'C', True)
    pdf.ln()

    pdf.set_font("Arial", '', 10)
    pdf.set_text_color(0, 0, 0)
    lignes = vente.get("Ligues", [{"Produit": vente.get("Produit",""), "Qte": vente.get("Qte", 1), "Prix": vente.get("Prix Vente", vente.get("Prix", vente.get("Prix Unitaire", 0)))}])
    for i, li in enumerate(lignes):
        if i % 2 == 0:
            pdf.set_fill_color(255, 255, 255)
        else:
            pdf.set_fill_color(*OR_CLAIR)
        prix = li.get("Prix Vente", li.get("Prix", li.get("Prix Unitaire", 0)))
        total_ligne = prix * li.get('Qte', 1)
        pdf.set_x(12)
        pdf.cell(62, 10, f" {str(li.get('Produit',''))[:28]}", 1, 0, 'L', True)
        pdf.cell(22, 10, str(li.get('Lot','-')), 1, 0, 'C', True)
        pdf.cell(18, 10, str(li.get('Qte','')), 1, 0, 'C', True)
        pdf.cell(38, 10, f"{prix} F", 1, 0, 'C', True)
        pdf.cell(46, 10, f"{total_ligne} F CFA", 1, 0, 'C', True)
        pdf.ln()

    pdf.ln(4)

    # ===== TOTAUX =====
    pdf.set_x(112)
    pdf.set_font("Arial", '', 10)
    pdf.set_text_color(*GRIS_TEXTE)
    pdf.cell(48, 8, f"Livraison ({vente.get('Zone','-')}) :", new_x="END", new_y="LAST", align='R')
    pdf.set_font("Arial", 'B', 10)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(38, 8, f"{vente.get('Livraison',0)} F CFA", new_x="LMARGIN", new_y="NEXT", align='R')

    # Bloc TOTAL encadré OR
    y_tot = pdf.get_y() + 1
    pdf.set_fill_color(*VERT)
    pdf.rect(112, y_tot, 86, 12, 'F')
    pdf.set_xy(112, y_tot+1)
    pdf.set_font("Arial", 'B', 12)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(86, 10, f"TOTAL : {vente.get('Total','')} F CFA - {vente.get('Paiement','')}", align='C')
    pdf.set_y(y_tot + 18)

    # ===== PIED DE PAGE =====
    pdf.ln(8)
    pdf.set_draw_color(*OR)
    pdf.set_line_width(0.4)
    pdf.line(60, pdf.get_y(), 150, pdf.get_y())
    pdf.ln(4)
    pdf.set_font("Arial", 'I', 8.5)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 6, "Merci pour votre confiance - APGIV - Produits 100% Naturels", new_x="LMARGIN", new_y="NEXT", align='C')
    pdf.set_font("Arial", '', 7.5)
    pdf.cell(0, 5, "APGIV OS Gestion | Lome - Togo | Merci de verifier votre commande a la livraison", new_x="LMARGIN", new_y="NEXT", align='C')

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    tmp.close()
    pdf.output(tmp.name)
    return tmp.name

def generer_pdf_depenses(liste_depenses, titre_periode="LISTE DES DEPENSES", periode_texte=""):
    if not HAS_FPDF:
        st.error("Installe fpdf2 : pip install fpdf2")
        return None
    VERT = (6, 41, 20)
    OR = (200, 160, 64)
    OR_CLAIR = (245, 235, 210)
    GRIS_CLAIR = (245, 245, 242)
    GRIS_TEXTE = (80, 80, 80)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    # Contour double - comme facture vente
    pdf.set_draw_color(*OR)
    pdf.set_line_width(0.9)
    pdf.rect(4, 4, 202, 289)
    pdf.set_draw_color(*VERT)
    pdf.set_line_width(0.4)
    pdf.rect(6.5, 6.5, 197, 284)
    pdf.set_xy(12, 11)

    # Bandeau VERT - comme facture vente
    pdf.set_fill_color(*VERT)
    pdf.rect(12, 11, 186, 22, 'F')
    if os.path.exists(LOGO_PATH):
        pdf.image(LOGO_PATH, x=15, y=12, w=28)
    pdf.set_xy(52, 13)
    pdf.set_font("Arial", 'B', 20)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(120, 9, "APGIV OS Gestion", new_x="LMARGIN", new_y="NEXT", align='L')
    pdf.set_x(52)
    pdf.set_font("Arial", '', 9)
    pdf.cell(120, 6, "Produits 100% Naturels - Lome, Togo", new_x="LMARGIN", new_y="NEXT", align='L')
    pdf.set_x(52)
    pdf.set_font("Arial", '', 9)
    pdf.cell(120, 6, "WhatsApp: (+228) 90 02 02 32", new_x="LMARGIN", new_y="NEXT", align='L')

    # Titre - Dépenses
    pdf.set_y(44)
    pdf.set_x(12)
    pdf.set_font("Arial", 'B', 16)
    pdf.set_text_color(*VERT)
    pdf.cell(120, 10, titre_periode, new_x="END", new_y="LAST", align='L')
    pdf.set_font("Arial", 'B', 10)
    pdf.set_text_color(*OR)
    pdf.cell(66, 10, periode_texte, new_x="LMARGIN", new_y="NEXT", align='R')
    pdf.set_draw_color(*OR)
    pdf.set_line_width(0.4)
    pdf.line(12, pdf.get_y()+1, 198, pdf.get_y()+1)
    pdf.ln(6)

    # Tableau - Date / Motif / Categorie / Montant
    pdf.set_font("Arial", 'B', 10)
    pdf.set_fill_color(*VERT)
    pdf.set_text_color(255, 255, 255)
    pdf.set_draw_color(*VERT)
    pdf.set_x(12)
    pdf.cell(28, 10, " Date", 1, 0, 'L', True)
    pdf.cell(78, 10, "Motif", 1, 0, 'L', True)
    pdf.cell(40, 10, "Categorie", 1, 0, 'C', True)
    pdf.cell(40, 10, "Montant", 1, 0, 'C', True)
    pdf.ln()
    pdf.set_font("Arial", '', 10)
    pdf.set_text_color(0, 0, 0)
    _total_dep = 0
    for i, d in enumerate(liste_depenses):
        if i % 2 == 0:
            pdf.set_fill_color(255, 255, 255)
        else:
            pdf.set_fill_color(*OR_CLAIR)
        _mont = float(d.get("Montant", d.get("montant", d.get("Montant FCFA", 0))) or 0)
        _total_dep += _mont
        _date = str(d.get("Date", d.get("date", "")))[:10]
        _motif = str(d.get("Motif", d.get("motif", d.get("Libelle", d.get("Description", "")))))
        _cat = str(d.get("Categorie", d.get("categorie", d.get("Type", "-"))))
        pdf.set_x(12)
        pdf.cell(28, 9, f" {_date}", 1, 0, 'L', True)
        pdf.cell(78, 9, f" {_motif[:38]}", 1, 0, 'L', True)
        pdf.cell(40, 9, _cat[:18], 1, 0, 'C', True)
        pdf.cell(40, 9, f"{int(_mont)} F CFA", 1, 0, 'C', True)
        pdf.ln()
    pdf.ln(4)

    # Bloc TOTAL VERT
    y_tot = pdf.get_y() + 1
    pdf.set_fill_color(*VERT)
    pdf.rect(112, y_tot, 86, 12, 'F')
    pdf.set_xy(112, y_tot+1)
    pdf.set_font("Arial", 'B', 12)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(86, 10, f"TOTAL DEPENSES : {int(_total_dep)} F CFA", new_x="LMARGIN", new_y="NEXT", align='L')
    pdf.set_x(112)
    pdf.set_font("Arial", '', 10)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(86, 7, f"Nombre d'operations : {len(liste_depenses)}", new_x="LMARGIN", new_y="NEXT", align='L')
    pdf.set_y(y_tot + 22)

    # Pied de page - comme facture vente
    pdf.ln(8)
    pdf.set_draw_color(*OR)
    pdf.set_line_width(0.4)
    pdf.line(60, pdf.get_y(), 150, pdf.get_y())
    pdf.ln(4)
    pdf.set_font("Arial", 'I', 8.5)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 6, "Merci pour votre confiance - APGIV - Produits 100% Naturels", new_x="LMARGIN", new_y="NEXT", align='C')
    pdf.set_font("Arial", '', 7.5)
    pdf.cell(0, 5, "APGIV OS Gestion | Lome - Togo | Comptabilite Centrale - Operations", new_x="LMARGIN", new_y="NEXT", align='C')

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    tmp.close()
    pdf.output(tmp.name)
    with open(tmp.name, "rb") as _f:
        _data = _f.read()
    try:
        os.remove(tmp.name)
    except Exception:
        pass
    return _data

def nettoyer_numero_tel(tel):
    tel = ''.join(filter(str.isdigit, str(tel)))
    if tel.startswith('0'):
        tel = '228' + tel[1:]
    if not tel.startswith('228') and len(tel)==8:
        tel = '228' + tel
    return tel

CAISSE_FILE = "caisse_journal.json"
LOG_FILE = "caisse_audit.log"
METHODS_CAISSE = ["Espèces", "Flooz", "TMoney", "Mixx"]
SEUIL_ALERTE_CAISSE = 50000

def _map_methode_caisse(methode_dashboard):
    if "Mixx" in str(methode_dashboard):
        return "Mixx"
    if methode_dashboard in METHODS_CAISSE:
        return methode_dashboard
    return "Espèces"

def load_caisse():
    # UNE SEULE SOURCE : Supabase ventes + ventes_items. Plus de parametres.
    try:
        ventes = supa_get("ventes") or []
        items = supa_get("ventes_items") or []
    except Exception:
        return {}

    by_vente = {}
    for it in items:
        by_vente.setdefault(it.get("vente_id"), []).append(it)

    out = {}
    for v in ventes:
        date_full = str(v.get("date_vente",""))[:10] or "Sans date"
        if date_full not in out:
            out[date_full] = {"ouverture": {}, "transferts": [], "logs": [], "ventes_auto": {}, "depenses_auto": {}}
        dd = out[date_full]
        its = by_vente.get(v.get("id"), [])
        sous_total = sum([float(x.get("sous_total", 0) or 0) for x in its]) if its else float(v.get("total_fcfa", 0) or 0)
        livraison = float(v.get("livraison_fcfa", 0) or 0)
        total = float(v.get("total_fcfa", 0) or 0)
        if total == 0 and sous_total > 0:
            total = sous_total + livraison

        # Pour la Compta : par méthode de paiement
        methode = v.get("paiement") or v.get("mode_paiement") or "Espèces"
        try:
            m = _map_methode_caisse(methode, "", "", "")
        except Exception:
            m = methode
        dd.setdefault("ventes_auto", {})
        dd.setdefault("ventes_manuelles", [])
        dd.setdefault("depenses", [])
        dd.setdefault("logs", [])
        dd["ventes_auto"][m] = dd["ventes_auto"].get(m, 0) + int(total)
        # Pour le Journal : une ligne par vente
        noms = ", ".join([f"{x.get('produit_nom','')} x{x.get('quantite',1)}" for x in its]) if its else ""
        qte_tot = sum([int(float(x.get("quantite", 0) or 0)) for x in its]) if its else 0
        dd["logs"].append({
            "Date": str(v.get("date_vente",""))[:16].replace("T"," "),
            "Produit": noms,
            "Qte": qte_tot,
            "SousTotal": int(sous_total),
            "Livraison": int(livraison),
            "Zone": v.get("zone","") or "",
            "Total": int(total),
            "Paiement": methode,
            "Agent": v.get("vendeur","") or "",
            "Code": v.get("numero_facture","") or "",
            "Lot": ", ".join([str(x.get("lot","-")) for x in its]) if its else "-",
            "Client": v.get("nom_client","") or "",
        })
          # --- MERGE : on relit l'ouverture / transferts / clôture sauvées dans parametres ---
    try:
        rows = supa_get("parametres") or []
        _saved_txt = ""
        for r in rows:
            if r.get("cle") == "caisse_json":
                _saved_txt = r.get("valeur") or ""
                break
        if _saved_txt:
            _saved = json.loads(_saved_txt)
            for _date, _d in _saved.items():
                if not isinstance(_d, dict):
                    continue
                # Si la date n'existe pas dans les ventes, on la crée
                if _date not in out:
                    out[_date] = _d
                else:
                    # Sinon on garde les ventes_auto / logs venant de Supabase ventes,
                    # mais on restaure ouverture / transferts / clôture / logs caisse
                    for _k in ["ouverture", "ouverture_par", "ouverture_code", "heure_ouverture",
                               "heure_cloture", "cloture", "transferts", "depenses", "ventes_manuelles"]:
                        if _k in _d:
                            out[_date][_k] = _d[_k]
                    # Les logs caisse (OUVERTURE / CLOTURE / TRANSFERT) on les garde, pas ceux des ventes
                    # On ne touche pas à ventes_auto qui vient de ventes
                    if _d.get("logs") and isinstance(_d.get("logs"), list):
                        # On garde les logs caisse qui ne sont pas déjà dans les logs ventes
                        for _lg in _d["logs"]:
                            if _lg not in out[_date]["logs"]:
                                out[_date]["logs"].append(_lg)
    except Exception:
        pass

    return out
    return out


def save_caisse(data):
    # 1. Supabase - 1 seul appel, pas de supa_get avant
    try:
        txt = json.dumps(data, default=str)
        try:
            supa_update("parametres", "cle", "caisse_json", {"valeur": txt})
        except Exception:
            supa_insert("parametres", {"cle": "caisse_json", "valeur": txt})
    except Exception as e:
        # On ne fait PAS st.warning ici, sinon le rerun l'efface
        # On le garde pour l'afficher après
        st.session_state["erreur_caisse"] = f"Caisse non sauvée Supabase : {e}"
    # 2. Local, en backup
    try:
        with open(CAISSE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def log_action_caisse(action_type, details, user="Système"):
    try:
        line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | {user} | {action_type} | {details}\n"
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass

def get_today_data_caisse(all_data, today_str):
    return all_data.get(today_str, {"ouverture": {m: 0 for m in METHODS_CAISSE}, "ventes_auto": {m: 0 for m in METHODS_CAISSE}, "ventes_manuelles": [], "depenses": [], "transferts": [], "ouverture_par": "", "heure_ouverture": "", "cloture": False, "heure_cloture": "", "cloture_par": "", "comptage_reel": {}, "ecarts": {}, "logs": []})

def add_log_caisse(today_data, action, user, montant=0, methode="", note=""):
    today_data["logs"].append({"heure": datetime.now().strftime("%H:%M:%S"), "user": user, "action": action, "montant": montant, "methode": methode, "note": note})
    log_action_caisse(action, f"{montant}F {methode} - {note}", user)

def sync_ventes_auto_caisse():
    today_str = str(date.today())
    all_data = load_caisse()
    today_data = get_today_data_caisse(all_data, today_str)
    ventes_auto = {m: 0 for m in METHODS_CAISSE}
    jour = datetime.now().strftime("%d/%m/%Y")
    try:
        _rows = supa_get("ventes") or []
    except Exception:
        _rows = []
    ventes_auto = {}
    for v in _rows:
        _d = str(v.get("date_vente", "") or "")
        # Convertit 2026-12-11 -> 11/12/2026 pour comparer
        if len(_d) >= 10 and _d[4] == "-":
            _d = f"{_d[8:10]}/{_d[5:7]}/{_d[0:4]}"
        if jour == _d:
            m = _map_methode_caisse(v.get("Paiement", v.get("mode_paiement", v.get("methode_paiement", "Espèces"))))
            ventes_auto[m] = ventes_auto.get(m, 0) + int(v.get("total") or v.get("montant_total") or v.get("total_fcfa") or 0)
    today_data["ventes_auto"] = ventes_auto
    all_data[today_str] = today_data
    save_caisse(all_data)
    return today_data


def _dates_de_periode(type_periode, ref_date):
    out = []
    if type_periode == "Journalier":
        out = [ref_date.isoformat()]
        lib = ref_date.strftime("%d/%m/%Y")
    elif type_periode == "Mensuel":
        y, m = ref_date.year, ref_date.month
        d = date(y, m, 1)
        while d.month == m:
            out.append(d.isoformat())
            d = date.fromordinal(d.toordinal() + 1)
        lib = ref_date.strftime("%m/%Y")
    else:
        for m in range(1, 13):
            d = date(ref_date.year, m, 1)
            while d.month == m:
                out.append(d.isoformat())
                d = date.fromordinal(d.toordinal() + 1)
        lib = str(ref_date.year)
    return out, lib

def calculer_stats_periode(all_data, type_periode, ref_date):
    dates_list, libelle = _dates_de_periode(type_periode, ref_date)
    total_ouverture = {m: 0 for m in METHODS_CAISSE}
    total_ventes_auto = {m: 0 for m in METHODS_CAISSE}
    total_ventes_man = {m: 0 for m in METHODS_CAISSE}
    total_depenses = {m: 0 for m in METHODS_CAISSE}
    nb_depenses = 0
    total_transferts = 0
    nb_jours = 0
    nb_clotures = 0
    total_ecarts = {m: 0 for m in METHODS_CAISSE}
    lignes_jours = []
    toutes_ops = []
    for ds in dates_list:
        d = all_data.get(ds)
        if not d:
            continue
        nb_jours += 1
        if d.get("cloture"):
            nb_clotures += 1
        for m in METHODS_CAISSE:
            total_ouverture[m] += int(d.get("ouverture", {}).get(m, 0))
            total_ventes_auto[m] += int(d.get("ventes_auto", {}).get(m, 0))
            total_ventes_man[m] += sum([v["montant"] for v in d.get("ventes_manuelles", []) if v["methode"] == m])
            total_depenses[m] += sum([x["montant"] for x in d.get("depenses", []) if x["methode"] == m])
            total_ecarts[m] += int(d.get("ecarts", {}).get(m, 0))
        nb_depenses += len(d.get("depenses", []))
        total_transferts += len(d.get("transferts", []))
        ventes_j = sum(d.get("ventes_auto", {}).values()) + sum([v["montant"] for v in d.get("ventes_manuelles", [])])
        dep_j = sum([x["montant"] for x in d.get("depenses", [])])
        ouv_j = sum(d.get("ouverture", {}).values())
        solde_j = ouv_j + ventes_j - dep_j
        lignes_jours.append({"Date": ds, "Ouverture": ouv_j, "Ventes": ventes_j, "Depenses": dep_j, "Solde jour": solde_j, "Cloture": "Oui" if d.get("cloture") else "Non"})
        for lg in d.get("logs", []):
            toutes_ops.append({"Date": ds, "Heure": lg.get("heure",""), "User": lg.get("user",""), "Action": lg.get("action",""), "Montant": lg.get("montant",0), "Methode": lg.get("methode",""), "Note": lg.get("note","")})
    total_ventes = sum(total_ventes_auto.values()) + sum(total_ventes_man.values())
    total_dep = sum(total_depenses.values())
    total_ouv = sum(total_ouverture.values())
    solde_theorique = total_ouv + total_ventes - total_dep
    benefice_estime = int(total_ventes * 0.42)
    return {"libelle": libelle, "dates": dates_list, "nb_jours": nb_jours, "nb_clotures": nb_clotures, "ouverture": total_ouverture, "total_ouverture": total_ouv, "ventes_auto": total_ventes_auto, "ventes_man": total_ventes_man, "total_ventes": total_ventes, "depenses": total_depenses, "total_depenses": total_dep, "nb_depenses": nb_depenses, "transferts_nb": total_transferts, "solde_theorique": solde_theorique, "ecarts": total_ecarts, "benefice_estime": benefice_estime, "lignes_jours": lignes_jours, "ops": toutes_ops}

def generer_rapport_pdf_caisse(type_periode, ref_date, stats, auteur=""):
    if not HAS_FPDF:
        return None
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    if os.path.exists(LOGO_PATH):
        pdf.image(LOGO_PATH, x=10, y=8, w=38)
    pdf.set_font("Arial", 'B', 16)
    pdf.set_text_color(6,41,20)
    pdf.cell(0,12,'APGIV OS Gestion', new_x="LMARGIN", new_y="NEXT", align='C')
    pdf.set_font("Arial", 'B', 11)
    pdf.set_text_color(200,160,64)
    pdf.cell(0,7,"L'Excellence au Naturel", new_x="LMARGIN", new_y="NEXT", align='C')
    pdf.ln(4)
    pdf.set_font("Arial", 'B', 14)
    pdf.set_text_color(6,41,20)
    titre = {"Journalier": "RAPPORT JOURNALIER", "Mensuel": "RAPPORT MENSUEL", "Annuel": "RAPPORT ANNUEL"}[type_periode]
    pdf.cell(0,10, f"{titre} - COMPTABILITE CENTRALE", new_x="LMARGIN", new_y="NEXT", align='C')
    pdf.set_font("Arial", '', 11)
    pdf.set_text_color(0,0,0)
    pdf.cell(0,7, f"Periode : {stats['libelle']}  |  Edite le : {datetime.now().strftime('%d/%m/%Y %H:%M')}  |  Par : {auteur or 'APGIV'}", new_x="LMARGIN", new_y="NEXT", align='C')
    pdf.cell(0,7, f"Jours avec activite : {stats['nb_jours']}  |  Jours clotures : {stats['nb_clotures']}  |  Depenses : {stats['nb_depenses']}  |  Transferts : {stats['transferts_nb']}", new_x="LMARGIN", new_y="NEXT", align='C')
    pdf.ln(4)
    pdf.set_fill_color(6,41,20)
    pdf.set_text_color(255,255,255)
    pdf.set_font("Arial", 'B', 11)
    pdf.cell(0,10, "  CHIFFRES CLES", new_x="LMARGIN", new_y="NEXT", fill=True)
    pdf.set_text_color(0,0,0)
    pdf.set_font("Arial", '', 11)
    lignes_cles = [("Ouverture totale", stats['total_ouverture']), ("Ventes totales (Auto Tableau de Bord APGIV + Manuelles)", stats['total_ventes']), ("  - Ventes Auto Tableau de Bord APGIV", sum(stats['ventes_auto'].values())), ("  - Ventes Manuelles Caisse", sum(stats['ventes_man'].values())), ("Depenses totales", stats['total_depenses']), ("Solde theorique (Ouverture + Ventes - Depenses)", stats['solde_theorique']), ("Benefice estime 42% sur ventes", stats['benefice_estime'])]
    for lib, val in lignes_cles:
        pdf.cell(130,8, f"  {lib}", 1)
        pdf.cell(60,8, f"{val:,} F CFA", 1, 1, 'R')
    pdf.ln(4)
    pdf.set_fill_color(6,41,20)
    pdf.set_text_color(255,255,255)
    pdf.set_font("Arial", 'B', 11)
    pdf.cell(0,10, "  DETAIL PAR METHODE DE PAIEMENT", new_x="LMARGIN", new_y="NEXT", fill=True)
    pdf.set_text_color(255,255,255)
    pdf.cell(38,9, "Methode", 1, 0, 'C', True)
    pdf.cell(38,9, "Ouverture", 1, 0, 'C', True)
    pdf.cell(38,9, "Ventes", 1, 0, 'C', True)
    pdf.cell(38,9, "Depenses", 1, 0, 'C', True)
    pdf.cell(38,9, "Solde", 1, 1, 'C', True)
    pdf.set_text_color(0,0,0)
    pdf.set_font("Arial", '', 10)
    for m in METHODS_CAISSE:
        v = stats['ventes_auto'][m] + stats['ventes_man'][m]
        s = stats['ouverture'][m] + v - stats['depenses'][m]
        pdf.cell(38,8, m, 1)
        pdf.cell(38,8, f"{stats['ouverture'][m]:,} F", 1)
        pdf.cell(38,8, f"{v:,} F", 1)
        pdf.cell(38,8, f"{stats['depenses'][m]:,} F", 1)
        pdf.cell(38,8, f"{s:,} F", 1, 1)
    pdf.ln(4)
    if stats['lignes_jours']:
        pdf.set_fill_color(6,41,20)
        pdf.set_text_color(255,255,255)
        pdf.set_font("Arial", 'B', 11)
        pdf.cell(0,10, "  DETAIL PAR JOUR", new_x="LMARGIN", new_y="NEXT", fill=True)
        pdf.set_text_color(255,255,255)
        pdf.cell(32,9, "Date", 1, 0, 'C', True)
        pdf.cell(32,9, "Ouverture", 1, 0, 'C', True)
        pdf.cell(32,9, "Ventes", 1, 0, 'C', True)
        pdf.cell(32,9, "Depenses", 1, 0, 'C', True)
        pdf.cell(32,9, "Solde", 1, 0, 'C', True)
        pdf.cell(30,9, "Cloture", 1, 1, 'C', True)
        pdf.set_text_color(0,0,0)
        pdf.set_font("Arial", '', 10)
        for lj in stats['lignes_jours'][:40]:
            pdf.cell(32,8, lj["Date"], 1)
            pdf.cell(32,8, f"{lj['Ouverture']:,} F", 1)
            pdf.cell(32,8, f"{lj['Ventes']:,} F", 1)
            pdf.cell(32,8, f"{lj['Depenses']:,} F", 1)
            pdf.cell(32,8, f"{lj['Solde jour']:,} F", 1)
            pdf.cell(30,8, lj["Cloture"], 1, 1)
    pdf.ln(4)
    pdf.set_fill_color(6,41,20)
    pdf.set_text_color(255,255,255)
    pdf.set_font("Arial", 'B', 11)
    pdf.cell(0,10, "  ECARTS DE CLOTURE (Reel - Theorique)", new_x="LMARGIN", new_y="NEXT", fill=True)
    pdf.set_text_color(0,0,0)
    pdf.set_font("Arial", '', 11)
    for m in METHODS_CAISSE:
        pdf.cell(0,7, f"  {m} : {stats['ecarts'][m]:,} F", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    if stats['ops']:
        pdf.set_fill_color(6,41,20)
        pdf.set_text_color(255,255,255)
        pdf.set_font("Arial", 'B', 11)
        pdf.cell(0,10, "  JOURNAL DES OPERATIONS (100 premieres)", new_x="LMARGIN", new_y="NEXT", fill=True)
        pdf.set_text_color(255,255,255)
        pdf.cell(28,9, "Date", 1, 0, 'C', True)
        pdf.cell(18,9, "Heure", 1, 0, 'C', True)
        pdf.cell(32,9, "Action", 1, 0, 'C', True)
        pdf.cell(28,9, "Montant", 1, 0, 'C', True)
        pdf.cell(24,9, "Methode", 1, 0, 'C', True)
        pdf.cell(60,9, "Note", 1, 1, 'C', True)
        pdf.set_text_color(0,0,0)
        pdf.set_font("Arial", '', 9)
        for op in stats['ops'][:100]:
            pdf.cell(28,7, op["Date"], 1)
            pdf.cell(18,7, op["Heure"], 1)
            pdf.cell(32,7, op["Action"][:18], 1)
            pdf.cell(28,7, f"{op['Montant']:,} F", 1)
            pdf.cell(24,7, op["Methode"][:12], 1)
            pdf.cell(60,7, (op["Note"] or "")[:35], 1, 1)
    pdf.ln(8)
    pdf.set_font("Arial", 'I', 8)
    pdf.set_text_color(100,100,100)
    pdf.cell(0,6, "APGIV - Ango Power Group International Vision - L'Excellence au Naturel - Rapport genere par APGIV OS Gestion", align='C')
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    tmp.close()
    pdf.output(tmp.name)
    return tmp.name

INVENTAIRE_FILE = "inventaire_historique.json"

def save_historique_inventaire(entree):
    hist = []
    if os.path.exists(INVENTAIRE_FILE):
        try:
            with open(INVENTAIRE_FILE, "r", encoding="utf-8") as f:
                hist = json.load(f)
        except Exception:
            hist = []
    hist.append(entree)
    with open(INVENTAIRE_FILE, "w", encoding="utf-8") as f:
        json.dump(hist, f, indent=2, ensure_ascii=False)

def charger_historique_inventaire():
    if not os.path.exists(INVENTAIRE_FILE):
        return []
    try:
        with open(INVENTAIRE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def detecter_anomalies_inventaire(df_stock):
    anomalies = []
    for _, r in df_stock.iterrows():
        nom = str(r["Produit"])
        lot = str(r.get("Lot", "-"))
        perm = str(r.get("Peremption", "-"))
        stock_val = int(r.get("Stock", 0))
        prix_val = int(r.get("Prix Unitaire", r.get("Prix", 0)))
        if lot == "-" or lot == "" or lot.lower() == "nan":
            anomalies.append({"Produit": nom, "Probleme": "Pas de Lot", "Gravite": "Faible"})
        if perm == "-" or perm == "" or perm.lower() == "nan":
            anomalies.append({"Produit": nom, "Probleme": "Pas de Peremption", "Gravite": "Faible"})
        if stock_val == 0:
            anomalies.append({"Produit": nom, "Probleme": "Stock a 0 - Rupture", "Gravite": "Forte"})
        if prix_val == 0:
            anomalies.append({"Produit": nom, "Probleme": "Prix a 0", "Gravite": "Forte"})
        if stock_val < 0:
            anomalies.append({"Produit": nom, "Probleme": "Stock negatif", "Gravite": "Forte"})
    return anomalies

with st.sidebar:
    if os.path.exists(LOGO_PATH):
        st.image(LOGO_PATH, width='stretch')
    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
    menu = st.radio("NAVIGATION", ["Tableau de Bord APGIV", "Historique Ventes", "Magasin & Restockage", "Clients & Livraison", "Codes Agents", "MLM & Reseau", "Temoignages Clients", "Inventaire", "Comptabilite Centrale", "Compta Privee", "⚙️ Administration"], label_visibility="collapsed")
    if st.button("🔄 Recharger Supabase"):
        st.session_state.stock = charger_produits_supabase()
        st.session_state.agents = charger_agents_supabase()
        st.session_state.temoignages = charger_temoignages_supabase()
        st.session_state.clients = charger_clients_supabase()
        st.session_state.zones = charger_zones_supabase()
        st.rerun()
    st.caption(f"Connecte : {st.session_state.get('user','')} | Role : {st.session_state.get('role','')}")

st.markdown(f"""
<div class="apgiv-header-final">
    <div class="apgiv-logo-box"><img src="data:image/jpeg;base64,{logo_b64}" /></div>
    <div class="apgiv-header-content">
        <div class="apgiv-title-line"><span class="apgiv-title-os">APGIV OS</span><span class="apgiv-title-gestion">Gestion</span></div>
        <div class="apgiv-slogan">L'Excellence au Naturel - {datetime.now().strftime('%d/%m/%Y %H:%M')}</div>
    </div>
    <div class="apgiv-waves"><div class="wave wave-3"></div><div class="wave wave-1"></div><div class="wave wave-2"></div></div>
</div>
""", unsafe_allow_html=True)

df_stock = pd.DataFrame(st.session_state.stock)

if menu == "Tableau de Bord APGIV":
    # --- FIX PERSISTANCE V3 : Supabase ventes + ventes_items - COMPLET ---
    try:
        _rows_supa = supa_get("ventes") or []
        _items_supa = supa_get("ventes_items") or []
        # Regroupe les items par vente_id
        _by_vente = {}
        for _it in _items_supa:
            _by_vente.setdefault(str(_it.get("vente_id")), []).append(_it)

        _ventes_supa = []
        for _v in _rows_supa:
            _vid = str(_v.get("id"))
            _its = _by_vente.get(_vid, [])
            # Produit et Qte viennent de ventes_items, pas de ventes
            _noms = []
            _qte_tot = 0
            _sous_tot = 0
            for _x in _its:
                _q = int(float(_x.get('quantite', 1) or 1))
                _noms.append(f"{_x.get('produit_nom','')} x{_q}")
                _qte_tot += _q
                _sous_tot += int(float(_x.get('sous_total', 0) or 0))
            # Date Supabase 2026-12-15T14:30 -> 15/12/2026 14:30
            _d_raw = str(_v.get("date_vente", "") or "")
            if len(_d_raw) >= 10 and _d_raw[4] == "-":
                _d = f"{_d_raw[8:10]}/{_d_raw[5:7]}/{_d_raw[0:4]}"
                if len(_d_raw) >= 16:
                    _d += f" {_d_raw[11:16]}"
            else:
                _d = _d_raw
            _ventes_supa.append({
                "Date": _d,
                "Client": _v.get("nom_client") or _v.get("client") or "",
                "Produit": ", ".join(_noms),
                "Agent": _v.get("vendeur") or _v.get("agent") or "—",
                "Qte": _qte_tot,
                "Total": int(float(_v.get("total_fcfa") or _v.get("total") or _v.get("montant_total") or 0)),
                "SousTotal": _sous_tot,
                "Livraison": int(float(_v.get("livraison_fcfa") or _v.get("livraison") or 0)),
                "Paiement": _v.get("mode_paiement") or _v.get("paiement") or "",
                "Zone": _v.get("zone") or "", "Statut": _v.get("statut") or "",
                "Code": _v.get("numero_facture") or _v.get("code") or "",
                "Lot": _v.get("lot") or "",
                "Telephone": _v.get("telephone_client") or _v.get("telephone") or "",
                "Telep": _v.get("telephone_client") or _v.get("telephone") or "",
            })
        # DEDUPLICATION : une vente = une seule fois
        # Clé = Date + Produit + Total + Qte
        # Si la même vente existe dans Supabase ET dans la mémoire,
        # on garde la version mémoire, elle est complète (Client, Paiement)
        _dict_uniques = {}
        for _vv in _ventes_supa:
            _cle = (str(_vv.get("Date", ""))[:10], str(_vv.get("Produit", "")), str(_vv.get("Total", "")), str(_vv.get("Qte", "")))
            _dict_uniques[_cle] = _vv
        for _old in list(st.session_state.ventes or []):
            if not _old.get("Produit"):
                continue
            _d_old = str(_old.get("Date", ""))
            if len(_d_old) >= 10 and _d_old[4] == "-":
                _d_old_cle = f"{_d_old[8:10]}/{_d_old[5:7]}/{_d_old[0:4]}"
            else:
                _d_old_cle = _d_old[:10]
            _cle_old = (_d_old_cle, str(_old.get("Produit", "")), str(_old.get("Total", "")), str(_old.get("Qte", "")))
            # Si Supabase dit ANNULEE, on garde ANNULEE, on n'écrase pas avec la vieille mémoire
            _existant = _dict_uniques.get(_cle_old)
            if _existant and "ANNUL" in str(_existant.get("Statut", "")).upper():
                _old["Statut"] = "ANNULEE"
                _old["statut"] = "ANNULEE"
            _dict_uniques[_cle_old] = _old
        _ventes_supa = list(_dict_uniques.values())
        _ventes_supa = [v for v in _ventes_supa if "ANNUL" not in str(v.get("Statut", "")).upper() and "ANNUL" not in str(v.get("statut", "")).upper()]
        # Normalise toutes les dates en 15/12/2026
        for _vv in _ventes_supa:
            _dd = str(_vv.get("Date", ""))
            if len(_dd) >= 10 and _dd[4] == "-":
                _vv["Date"] = f"{_dd[8:10]}/{_dd[5:7]}/{_dd[0:4]}" + (_dd[10:16] if len(_dd) >= 16 else "")
        # Tri : plus récent en haut
        def _cle_tri(_x):
            try:
                return __import__("datetime").datetime.strptime(str(_x.get("Date", ""))[:16], "%d/%m/%Y %H:%M")
            except Exception:
                try:
                    return __import__("datetime").datetime.strptime(str(_x.get("Date", ""))[:10], "%d/%m/%Y")
                except Exception:
                    return __import__("datetime").datetime.min
        _ventes_supa = sorted(_ventes_supa, key=_cle_tri, reverse=True)
        st.session_state.ventes = _ventes_supa
    except Exception:
        pass
    # --- FIN FIX  ---
    mois_actuel = datetime.now().strftime("%m/%Y")
    ventes_mois = [v for v in st.session_state.ventes if mois_actuel in v.get("Date", "") and str(v.get("Statut", "")).upper() != "ANNULEE"]
    top_mois_nom = "— Aucune vente —"
    top_mois_ca = 0
    if ventes_mois:
        df_mois = pd.DataFrame(ventes_mois)
        classement_mois = df_mois.groupby("Agent")["Total"].sum().sort_values(ascending=False)
        top_mois_nom = str(classement_mois.index[0])
        top_mois_ca = int(classement_mois.iloc[0])
    jour_actuel = datetime.now().strftime("%d/%m/%Y")
    ventes_jour = [v for v in st.session_state.ventes if jour_actuel in v.get("Date", "") and str(v.get("Statut", "")).upper() != "ANNULEE"]
    top_jour_nom = "— Aucune vente —"
    if ventes_jour:
        df_jour = pd.DataFrame(ventes_jour)
        classement_jour = df_jour.groupby("Agent")["Total"].sum().sort_values(ascending=False)
        top_jour_nom = str(classement_jour.index[0])
    k1,k2,k3,k4 = st.columns(4, gap="medium")
    with k1:
        st.markdown(f"""<div class="kpi-card kpi-ventes"><div class="kpi-icon kpi-icon-ventes">📅</div><div style="flex:1"><div style="font-size:12px; font-weight:700">VENTES JOUR</div><div style="font-size:28px; font-weight:900">{len(ventes_jour)}</div><div style="font-size:12px; color:{OR}; font-weight:700">● Temps reel</div></div></div>""", unsafe_allow_html=True)
    with k2:
        alerte = len([s for s in st.session_state.stock if s.get("Stock", 0)<20])
        st.markdown(f"""<div class="kpi-card kpi-alerte"><div class="kpi-icon kpi-icon-alerte">⚠</div><div style="flex:1"><div style="font-size:12px; font-weight:700">STOCK ALERTE</div><div style="font-size:26px; font-weight:900">{alerte} Lots</div><div style="font-size:12px; color:#EF4444; font-weight:700">● Action requise</div></div></div>""", unsafe_allow_html=True)
    with k3:
        st.markdown(f"""<div class="kpi-card kpi-top"><div class="kpi-icon kpi-icon-top">🏆</div><div style="flex:1"><div style="font-size:12px; font-weight:700">AGENT TOP JOUR</div><div style="font-size:22px; font-weight:900">{top_jour_nom}</div><div style="font-size:12px; color:{VERT}; font-weight:700">★ Meilleur aujourd'hui</div></div></div>""", unsafe_allow_html=True)
    with k4:
        st.markdown(f"""<div class="kpi-card kpi-top"><div class="kpi-icon kpi-icon-top">🥇</div><div style="flex:1"><div style="font-size:12px; font-weight:700">MEILLEUR VENDEUR DU MOIS</div><div style="font-size:22px; font-weight:900">{top_mois_nom}</div><div style="font-size:12px; color:{OR}; font-weight:700">● {top_mois_ca} F ce mois</div></div></div>""", unsafe_allow_html=True)
    st.markdown(f"""<div class="section-header"><div class="section-header-gold-bar"></div><div style="font-size:20px">📦</div><div style="color:white; font-weight:900; font-size:15px; letter-spacing:0.8px">STOCK & PEREMPTION - VUE GENERALE</div></div>""", unsafe_allow_html=True)
    st.dataframe(df_stock, width='stretch', hide_index=True, height=220)
    st.markdown("**✏ Agir sur un produit**")
    if st.session_state.stock:
        p_sel = st.selectbox("Choisir un produit :", ["-- Choisir --"] + [f"{s['Produit']} (Stock : {s.get("Stock", 0)})" for s in st.session_state.stock], key="act_stock")
        if p_sel != "-- Choisir --":
            prod_act = next(s for s in st.session_state.stock if f"{s['Produit']} (Stock : {s.get("Stock", 0)})" == p_sel)
            a1, a2, a3 = st.columns(3)
            with a1:
                nouveau_prix = st.number_input("Nouveau Prix Unitaire", min_value=0, value=int(prod_act["Prix Unitaire"]), key="act_prix")
                nouveau_prix_gros = st.number_input("Nouveau Prix Gros", min_value=0, value=int(prod_act["Prix Gros"]), key="act_prix_gros")
            with a2:
                nouveau_stock = st.number_input("Nouveau Stock", min_value=0, value=int(prod_act["Stock"]), key="act_stock_val")
            with a3:
                st.write("")
                if st.button("💾 Modifier ce produit", key="btn_mod_prod"):
                    if prod_act.get("id"):
                        supa_update("produits", "id", prod_act["id"], {"prix_fcfa": int(nouveau_prix), "prix_gros_fcfa": int(nouveau_prix_gros), "stock_actuel": int(nouveau_stock)})
                    prod_act["Prix Unitaire"] = int(nouveau_prix)
                    prod_act["Prix Gros"] = int(nouveau_prix_gros)
                    prod_act["Stock"] = int(nouveau_stock)
                    st.success(f"{prod_act['Produit']} modifié !")
                    st.rerun()
                if st.button("🗑 Supprimer ce produit", key="btn_del_prod"):
                    if prod_act.get("id"):
                        supa_delete("produits", "id", prod_act["id"])
                    st.session_state.stock = [s for s in st.session_state.stock if s["Produit"] != prod_act["Produit"]]
                    st.success(f"{prod_act['Produit']} supprimé !")
                    st.rerun()
    # CORRECTION 3 : TOUT ce bloc Caisse etait hors du if menu == "Tableau de Bord APGIV" -> il s'affichait partout. Maintenant indente dedans.
    st.markdown(f"""<div class="section-header" style="background: linear-gradient(90deg, {VERT} 0%, {VERT_FONCE} 60%, {OR} 100%);"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800; font-size:14px">CAISSE INTELLIGENTE - VENTE + LIVRAISON + FACTURE PDF + Envoie WhatsApp</div></div>""", unsafe_allow_html=True)
    col1,col2 = st.columns(2, gap="large")
    with col1:
        produit_sel = st.selectbox("Produit *", [s["Produit"] for s in st.session_state.stock])
        prod_info = next(s for s in st.session_state.stock if s["Produit"]==produit_sel)
        st.text_input("Prix Unitaire (auto)", value=f"{prod_info['Prix Unitaire']} F", disabled=True)
        st.text_input("Prix Gros (auto)", value=f"{prod_info['Prix Gros']} F", disabled=True)
        st.text_input("Lot (auto)", value=prod_info["Lot"], disabled=True)
        st.text_input("Peremption (auto)", value=prod_info["Peremption"], disabled=True)
        st.caption(f"Stock dispo pour {produit_sel} : {prod_info['Stock']} unites")
        quantite = st.number_input("Quantité *", min_value=1, max_value=999, value=1, key=f"qte_{produit_sel}")
        if quantite > prod_info["Stock"]:
            st.error(f"Stock insuffisant ! Il ne reste que {prod_info['Stock']} pour {produit_sel}")
        mode_paiement = st.selectbox("Mode Paiement *", ["Espèces", "Mixx by Yas", "Flooz"])
        zone_sel = st.selectbox("Zone de livraison *", [z["Nom"] for z in st.session_state.zones])
        type_vente = st.segmented_control("Type de Vente", ["Détail - Prix Unitaire", "Gros - Prix Gros"], default="Détail - Prix Unitaire", key="type_vente_creation")
        _prix_detail = float(prod_info.get("Prix Unitaire") or prod_info.get("prix_unitaire") or 0)
        _prix_gros = float(prod_info.get("Prix Gros") or prod_info.get("prix_gros") or _prix_detail)
        prix_vente = _prix_detail if "Détail" in str(type_vente) else _prix_gros
        st.text_input("Prix Appliqué (auto)", value=f"{prix_vente:.0f}F", disabled=True)
        if st.button("➕ Ajouter au panier", width='stretch'):
            if quantite > prod_info["Stock"]:
                st.error("Stock insuffisant")
            else:
                st.session_state.panier.append({"Produit": produit_sel, "Prix Unitaire": prod_info["Prix Unitaire"], "Prix Gros": prod_info["Prix Gros"], "prix_vente": prix_vente, "Prix Vente": prix_vente, "Prix": prix_vente, "Type": type_vente, "Qte": quantite, "Lot": prod_info["Lot"], "id": prod_info.get("id")})
                st.success(f"{produit_sel} x{quantite} ajouté au panier")
                st.rerun()
    with col2:
        nom_agent = st.text_input("Nom Agent Vendeur *", placeholder="Koffi")
        code_agent = st.text_input("Code Agent *", placeholder="APG-001")
        choix_client = st.selectbox("Client *", ["-- Nouveau client --"] + [c["Nom"] for c in st.session_state.clients])
        if choix_client == "-- Nouveau client --":
            client_nom = st.text_input("Nom Client *", placeholder="M. Kodjo")
            client_tel = st.text_input("Téléphone Client *", placeholder="90 12 34 56")
        else:
            c_ex = next(c for c in st.session_state.clients if c["Nom"]==choix_client)
            client_nom = c_ex["Nom"]
            client_tel = st.text_input("Téléphone Client *", value=c_ex.get("Telephone",""))
            st.caption(f"Quartier : {c_ex.get('Quartier','')} - {c_ex.get('Ville','')}")
        sous_total = sum(float(item.get("Prix Vente") or item.get("Prix Unitaire") or 0) * int(item.get("Qte", 1)) for item in st.session_state.panier) if st.session_state.panier else 0
        _zone_liv = globals().get("zone_sel", "Peripherie de Lome")
        frais_liv, msg_liv = calculer_livraison(zone_sel, sous_total, st.session_state.zones)
        total_vente = sous_total + frais_liv
        st.markdown(f"<div style='background:white; border:2.5px solid {VERT}; border-radius:14px; padding:16px; text-align:center'><p style='margin:0; font-size:11px; font-weight:700'>TOTAL A PAYER</p><p style='margin:0; font-size:30px; font-weight:900; color:{VERT_FONCE}'>{total_vente} F</p><p style='margin:0; font-size:11px; color:#667085'>Produits : {sous_total} F + Livraison : {frais_liv} F</p><p style='margin:4px 0 0 0; font-size:11px; color:{VERT}; font-weight:700'>{msg_liv}</p></div>", unsafe_allow_html=True)
        can_sell = all([nom_agent.strip(), code_agent.strip(), client_nom.strip(), client_tel.strip()]) and len(st.session_state.panier) > 0
        code_valide = any(a["Code"]==code_agent and a["Nom"].lower()==nom_agent.lower() for a in st.session_state.agents)
        if nom_agent and code_agent and not code_valide:
            st.warning("Code agent non reconnu - Voir Codes Agents")
            can_sell = False
        if st.button("✅ Confirmer Vente + Générer Facture", disabled=not can_sell, width='stretch', type="primary"):
            for item in st.session_state.panier:
                for s in st.session_state.stock:
                    if s["Produit"] == item["Produit"]:
                        s["Stock"] -= item["Qte"]
                        if s.get("id"):
                            try:
                                supa_update_stock(s["id"], s["Stock"])
                            except Exception:
                                pass
            # TABLEAU DE BORD - Vente directe, Payée, avec Facture PDF auto
                            # Même structure que Comptabilité, mais paiement direct, pas crédit
                            numero_facture = generer_numero_facture()
                            date_vente = datetime.now().date()
                            type_client = "Particulier"
                            nom_client = client_nom if client_nom else "Client comptoir"
                            tel_client = client_tel if client_tel else ""
                            vendeur_v = nom_agent
                            # NOUVEAU - On recalcule, on ne fait plus confiance à total_vente qui peut être à 0 au moment du clic
                            total_recalcule = sous_total + frais_liv
                            total = total_recalcule
                            avance = total_recalcule
                            restant = 0
                            statut = "Paye"
            
                            vente_data = {"numero_facture": numero_facture, "date_vente": str(date_vente), "type_client": type_client, "nom_client": nom_client, "telephone_client": tel_client, "vendeur": vendeur_v, "total_fcfa": int(float(total_recalcule)), "avance_fcfa": int(float(avance)), "restant_fcfa": int(float(restant)),"livraison_fcfa": int(float(frais_liv or 0)), "zone": zone_sel, "statut": statut, "mode_paiement": mode_paiement}
                            vente = {"N Facture": numero_facture, "numero_facture": numero_facture, "Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Produit": ", ".join([str(it.get("Produit", it.get("produit_nom", ""))) for it in st.session_state.panier]), "Qte": sum([int(it.get("Qte", it.get("quantite", 1))) for it in st.session_state.panier]), "SousTotal": sous_total, "Livraison": frais_liv, "Zone": zone_sel, "Total": total_recalcule, "Paiement": mode_paiement, "Agent": nom_agent, "Code": code_agent, "Client": nom_client, "Telephone": tel_client, "Lignes": list(st.session_state.panier), "Restant": 0, "restant": 0, "Statut": "Paye", "statut": "Paye"}

                            try:
                                vente_created = supa_insert("ventes", vente_data)
                                vente_id = None
                                if isinstance(vente_created, list) and len(vente_created) > 0:
                                    vente_id = vente_created[0].get("id")
                                elif isinstance(vente_created, dict):
                                    vente_id = vente_created.get("id")
            
                                # NOUVEAU - Lecture robuste du panier Tableau, plus jamais 0
                                def _prix(it):
                                    for k in ["Prix", "Prix U.", "Prix Unitaire", "prix", "prix_unitaire", "prix_unitaire_fcfa", "PU", "prix_u"]:
                                        if k in it and it.get(k) not in [None, "", 0, "0"]:
                                            try:
                                                return float(str(it.get(k)).replace("F", "").replace("CFA", "").replace(" ", "").replace(",", "."))
                                            except:
                                                pass
                                    return 0.0

                                def _total_ligne(it, prix, qte):
                                    for k in ["Total", "SousTotal", "sous_total", "montant", "total", "Total ligne"]:
                                        if k in it and it.get(k) not in [None, "", 0, "0"]:
                                            try:
                                                return float(str(it.get(k)).replace("F", "").replace("CFA", "").replace(" ", "").replace(",", "."))
                                            except:
                                                pass
                                    return prix * qte

                                def _lot(it):
                                    for k in ["Lot", "lot", "N Lot", "N° Lot", "numero_lot"]:
                                        if k in it and it.get(k):
                                            return str(it.get(k))
                                    return "-"

                                if vente_id:
                                    for it in st.session_state.panier:
                                        supa_insert("ventes_items", {"vente_id": vente_id, "produit_nom": it.get("Produit", it.get("produit_nom", it.get("Nom", ""))), "prix_unitaire_fcfa": prix_v, "quantite": qte_v, "sous_total": total_v, "lot": _lot(it)})

            
                                st.success(f"Vente {numero_facture} enregistrée sur Supabase - {total_vente} F payé en {mode_paiement}")
            
                                # On garde pour la Facture PDF + WhatsApp qui existent déjà juste après dans ton code
                                # APRÈS - Facture PDF veut l'ancien format 'vente'
                                st.session_state.derniere_vente = vente
                                st.session_state.derniere_vente_data = vente_data
                                st.session_state["derniere_vente_items"] = list(st.session_state.panier)
                                st.session_state["derniere_vente_paiement"] = mode_paiement
                                st.session_state["derniere_vente_livraison"] = frais_liv
                                st.session_state["derniere_vente_zone"] = zone_sel
                                st.session_state["derniere_vente_sous_total"] = sous_total
            
                                # NE TOUCHE PAS à ton code Facture PDF + WhatsApp juste après, il utilise derniere_vente
            
                            except Exception as e:
                                st.error(f"Erreur Supabase : {e}")
                                st.code(str(e))
                                # Pour compatibilité Facture PDF + WhatsApp + ligne 1623, on garde aussi l'ancien format 'vente'
            vente = {
                "N Facture": numero_facture,
                "numero_facture": numero_facture,
                "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "Produit": ", ".join([str(it.get("Produit", it.get("produit_nom", ""))) for it in st.session_state.panier]),
                "Qte": sum([int(it.get("Qte", it.get("quantite", 1))) for it in st.session_state.panier]),
                "SousTotal": sous_total,
                "Livraison": frais_liv,
                "Zone": zone_sel,
                "Total": total_vente,
                "Paiement": mode_paiement,
                "Agent": nom_agent,
                "Code": code_agent,
                "Client": nom_client,
                "Telephone": tel_client,
                "Lignes": list(st.session_state.panier),
                "Restant": 0,
                "restant": 0,
                "Statut": "Paye",
                "statut": "Paye",
            }

            for a in st.session_state.agents:
                if a["Code"]==code_agent:
                    a["Commission"] += int(total_vente * 0.10)
                    try:
                        if a.get("id"):
                            supa_update("agents", "id", a["id"], {"commission_fcfa": int(a["Commission"])})
                    except Exception:
                        pass
            if choix_client == "-- Nouveau client --":
                try:
                    supa_insert("clients", {"nom": client_nom, "telephone": client_tel, "quartier": "", "ville": "Lome", "type_client": "Particulier"})
                    st.session_state.clients = charger_clients_supabase()
                except Exception:
                    pass
            try:
                #cmd = supa_insert("commandes", {"numero": f"APG-{datetime.now().strftime('%Y%m%d%H%M%S')}", "canal": "siege", "statut": "payee", "sous_total_fcfa": sous_total, "frais_livraison_fcfa": frais_liv, "total_fcfa": total_vente, "adresse": f"{client_nom} - {zone_sel}"})
                #for item in st.session_state.panier:
                #    supa_insert("lignes_commande", {"commande_id": cmd["id"], "produit_id": item.get("id"), "quantite": item["Qte"], "prix_unitaire_fcfa": item["Prix Vente"]})
                #supa_insert("paiements", {"commande_id": cmd["id"], "montant_fcfa": total_vente, "methode": mode_paiement, "reference": f"{code_agent}-{datetime.now().strftime('%H%M%S')}"})
                pass
            except Exception as e:
                st.warning(f"Vente sauvée en local, Supabase : {e}")
            st.session_state.panier = []
            sync_ventes_auto_caisse()
            st.success(f"Vente confirmée pour {client_nom} - {len(vente['Lignes'])} produits - Total {total_vente} F")
            st.rerun()
        if st.session_state.derniere_vente:
            v = st.session_state.derniere_vente
            pdf_path = generer_facture_pdf(v)
            if pdf_path:
                with open(pdf_path, "rb") as f:
                    st.download_button("📄 Télécharger Facture Pro PDF avec Logo Officiel", data=f, file_name=f"Facture_{v['Client']}.pdf", mime="application/pdf", width='stretch')
            tel_clean = nettoyer_numero_tel(v.get('Telephone',''))
            msg = f"Bonjour {v['Client']} - Merci chez APGIV OS Gestion - {v['Produit']} x{v['Qte']} = {v['SousTotal']}F + Livraison {v['Livraison']}F = Total {v['Total']}F CFA - Zone {v['Zone']} - Paiement {v['Paiement']}. Votre facture PDF avec logo officiel est prete. L'Excellence au Naturel"
            wa_link = f"https://wa.me/{tel_clean}?text={urllib.parse.quote(msg)}"
            st.link_button(f"📱 Envoyer Facture - {v['Telephone']}", wa_link, width='stretch')
    if st.session_state.panier:
        st.markdown("### 🛒 Panier du client")
        df_panier = pd.DataFrame([{
        "Produit": i.get("Produit"),
        "Type": i.get("Type"),
        "Prix Appliqué": float(i.get("Prix Vente") or i.get("Prix Unitaire") or 0),
        "Qte": int(i.get("Qte", 1)),
        "Sous-total": float(i.get("Prix Vente") or i.get("Prix Unitaire") or 0) * int(i.get("Qte", 1))
        } for i in st.session_state.panier])
        st.dataframe(df_panier, use_container_width=True, hide_index=True)
        if st.button("🗑 Vider le panier"):
            st.session_state.panier = []
            st.rerun()
    if st.session_state.ventes:
        st.markdown(f"""<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800; font-size:13px">JOURNAL DES VENTES - FACTURE</div></div>""", unsafe_allow_html=True)
        _c1, _c2, _c3 = st.columns(3)
        _rech = _c1.text_input("🔍 Rechercher (client, produit, agent)", "")
        _agents = ["Tous"] + sorted({str(v.get("Agent","")) for v in st.session_state.ventes if v.get("Agent")})
        _ag = _c2.selectbox("Filtre Agent", _agents)
        _pay = _c3.selectbox("Filtre Paiement", ["Tous", "Espèces", "T-Money", "Flooz", "Mixx"], key="filtre_paie_journal")
        _ventes_affichees = st.session_state.ventes
        if _rech:
            _ventes_affichees = [v for v in _ventes_affichees if _rech.lower() in str(v).lower()]
        if _ag != "Tous":
            _ventes_affichees = [v for v in _ventes_affichees if str(v.get("Agent")) == _ag]
        if _pay != "Tous":
            _ventes_affichees = [v for v in _ventes_affichees if _pay.lower() in str(v.get("Paiement","")).lower()]
            # Journal = factures valides seulement, les ANNULEE restent dans Historique
            # REGLE CREDIT : Journal = seulement Paye ou Credit Solde. Credit en cours reste dans Credit en cours
            def _est_credit_en_cours(v):
                _stat = str(v.get("Statut", v.get("statut", "")) or "").upper()
                _pay = str(v.get("Paiement", v.get("paiement", "")) or "").upper()
                _rest = float(v.get("restant_fcfa", v.get("Restant", v.get("restant", 0))) or 0)
                if "CREDIT" in _stat or "CRÉDIT" in _stat or "PARTIEL" in _stat:
                    return True
                if "CREDIT" in _pay or "CRÉDIT" in _pay or "PARTIEL" in _pay:
                    return True
                if _rest > 0:
                    return True
                _tot = float(v.get("Total", v.get("total", 0)) or 0)
                _av = float(v.get("Avance", v.get("avance", v.get("avance_fcfa", 0))) or 0)
                if _tot > 0 and _tot > _av and "ESPECE" not in _pay and "ESPÈCE" not in _pay:
                    if "PAY" not in _stat and "SOLDE" not in _stat:
                        return True
                return False
            # JOURNAL : on enrichit avec Supabase, par Code facture, car la memoire locale n'a pas Statut / Restant
            _ventes_affichees = [v for v in _ventes_affichees if not _est_credit_en_cours(v)]
            _ventes_affichees = [v for v in _ventes_affichees if "ANNUL" not in str(v.get("Statut", "")).upper().strip() and "ANNUL" not in str(v.get("statut", "")).upper().strip()]
        _ventes_affichees = [v for v in _ventes_affichees if str(v.get("Produit", "") or "").strip() != ""]
        _df_j = pd.DataFrame(_ventes_affichees)
        # FIX : si Livraison0 à 0 mais Total > SousTotal, on recalcule
        if "Livraison" in _df_j.columns and "Total" in _df_j.columns and "SousTotal" in _df_j.columns:
            _df_j["Livraison"] = _df_j.apply(lambda r: (r["Total"] - r["SousTotal"]) if (pd.isna(r.get("Livraison")) or r.get("Livraison") == 0) and r.get("Total", 0) > r.get("SousTotal", 0) else r.get("Livraison"), axis=1)
        st.dataframe(_df_j, width='stretch', hide_index=True)
        
elif menu == "Historique Ventes":
    page_historique_ventes()

elif menu == "Magasin & Restockage":
    st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800">MAGASIN & RESTOCKAGE</div></div>', unsafe_allow_html=True)
    tab1, tab2, tab3 = st.tabs(["Stock General", "Restockage Securise", "Nouveau Produit"])
    with tab1:
        st.dataframe(df_stock, width='stretch', hide_index=True)
    with tab2:
        r1,r2 = st.columns(2)
        with r1:
            restock_agent = st.text_input("Agent Restockage *")
            restock_code = st.text_input("Code *")
            fournisseur = st.text_input("Fournisseur *")
        with r2:
            prod_restock = st.selectbox("Produit *", [s["Produit"] for s in st.session_state.stock])
            qte_restock = st.number_input("Qte Entree *", min_value=1, value=10)
            lot_restock = st.text_input("Lot *", placeholder="RD-25-05")
        if st.button("Ajouter Produit / Lot", type="primary"):
            prod = next((s for s in st.session_state.stock if s["Produit"]==prod_restock), None)
            if prod:
                prod["Stock"] += qte_restock
                prod["Lot"]=lot_restock
                try:
                    if prod.get("id"):
                        supa_update_stock(prod["id"], prod["Stock"])
                        supa_update("produits", "id", prod["id"], {"lot": lot_restock})
                    try:
                        supa_insert("mouvements_stock", {
                            "produit": prod["Produit"],
                            "type": "ENTREE_RESTOCK",
                            "quantite": int(qte_restock),
                            "stock_avant": int(prod["Stock"]) - int(qte_restock),
                            "stock_apres": int(prod["Stock"]),
                            "lot": lot_restock,
                            "agent": restock_agent,
                            "motif": f"Restockage - {fournisseur}"
                        })
                    except Exception:
                        pass
                        st.success(f"✅Restockage OK - {prod_restock} +{qte_restock} - Lot {lot_restock} sauvegardé sur Supabase")
                except Exception as e:
                    st.error(f"❌ ERREUR SUPABASE : {e} - Le stock n'a PAS été sauvegardé sur Supabase, recommence.")
                    st.stop()
        st.divider()
        st.markdown("**✏ Modifier un lot / un restockage**")
        if st.session_state.stock:
            p_rest = st.selectbox("Choisir un produit à corriger :", ["-- Choisir --"] + [s["Produit"] for s in st.session_state.stock], key="mod_restock_prod")
            if p_rest != "-- Choisir --":
                prod_r = next(s for s in st.session_state.stock if s["Produit"] == p_rest)
                rmod1, rmod2, rmod3 = st.columns(3)
                with rmod1:
                    nouveau_lot = st.text_input("Nouveau Lot", value=prod_r.get("Lot",""), key="mod_lot_restock")
                with rmod2:
                    nouvelle_peremption = st.text_input("Nouvelle Péremption", value=prod_r.get("Peremption",""), key="mod_peremption_restock")
                with rmod3:
                    nouveau_stock_restock = st.number_input("Nouveau Stock", min_value=0, value=int(prod_r["Stock"]), key="mod_stock_restock")
                c_mod1, c_mod2 = st.columns(2)
                with c_mod1:
                    if st.button("💾 Modifier ce lot", type="primary", key="btn_mod_restock"):
                        try:
                            if prod_r.get("id"):
                                supa_update("produits", "id", prod_r["id"], {"lot": nouveau_lot, "peremption": nouvelle_peremption, "stock_actuel": int(nouveau_stock_restock)})
                            prod_r["Lot"] = nouveau_lot
                            try:
                                supa_insert("mouvements_stock", {
                                    "produit": p_rest,
                                    "type": "CORRECTION",
                                    "quantite": int(nouveau_stock_restock) - int(prod_r.get("Stock", 0)),
                                    "stock_avant": int(prod_r.get("Stock", 0)),
                                    "stock_apres": int(nouveau_stock_restock),
                                    "lot": nouveau_lot,
                                    "agent": "",
                                    "motif": "Correction manuelle lot / stock"
                                })
                            except Exception:
                                pass
                            prod_r["Peremption"] = nouvelle_peremption
                            prod_r["Stock"] = int(nouveau_stock_restock)
                            st.success(f"Lot {prod_r['Produit']} modifié")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erreur : {e}")
                with c_mod2:
                    if st.button("🗑 Supprimer ce produit du magasin", key="btn_del_restock"):
                        try:
                            if prod_r.get("id"):
                                supa_delete("produits", "id", prod_r["id"])
                            try:
                                supa_insert("mouvements_stock", {
                                    "produit": prod_r["Produit"],
                                    "type": "SUPPRESSION",
                                    "quantite": -int(prod_r.get("Stock", 0)),
                                    "stock_avant": int(prod_r.get("Stock", 0)),
                                    "stock_apres": 0,
                                    "lot": prod_r.get("Lot", ""),
                                    "agent": "",
                                    "motif": "Produit supprime du magasin"
                                })
                            except Exception:
                                pass

                        except Exception:
                            pass
                        st.session_state.stock = [s for s in st.session_state.stock if s["Produit"] != prod_r["Produit"]]
                        st.success(f"{prod_r['Produit']} supprimé du magasin !")
                        st.rerun()
    with tab3:
        n_nom = st.text_input("Nom du nouveau produit *")
        n_prix = st.number_input("Prix Unitaire FCFA **", min_value=100, value=10000, step=500)
        n_prix_gros = st.number_input("Prix Gros FCFA (0 = pas de prix de gros)", min_value=0, value=0, step=500)
        n_stock = st.number_input("Stock initial *", min_value=0, value=20)
        n_lot = st.text_input("Lot", placeholder="AP-25-01")
        n_peremption = st.text_input("Peremption", placeholder="01/2027")
        if st.button("Creer produit dans Supabase", type="primary"):
            if n_nom:
                try:
                    slug_produit = n_nom.lower().strip().replace(" ", "-").replace("é", "e").replace("è", "e").replace("ê", "e").replace("à", "a")
                    supa_insert("produits", {"slug": slug_produit, "nom": n_nom, "famille": "Ango Power", "prix_fcfa": int(n_prix), "prix_gros_fcfa": int(n_prix_gros) if int(n_prix_gros) > 0 else None, "stock_actuel": int(n_stock), "lot": n_lot, "peremption": n_peremption, "actif": True, "seuil_alerte": 10})
                    st.session_state.stock = charger_produits_supabase()
                    st.success(f"{n_nom} cree dans Supabase !")
                    st.rerun()
                except Exception as e:
                    if "409" in str(e) or "Conflict" in str(e):
                        st.warning("Ce produit existe deja. Change le nom ou modifie le stock dans Inventaire.")
                    else:
                        st.error("Erreur lors de la creation. Reessaie ou contacte le developpeur Enam")
        # ── HISTORIQUE DES MOUVEMENTS - PRO ──
    st.divider()
    st.markdown("### 📦 Historique des Mouvements de Stock")

    try:
        _mouv = supa_get("mouvements_stock") or []
    except Exception:
        _mouv = []

    if not _mouv:
        st.info("Aucun mouvement pour le moment. Fais un Restockage pour voir la 1ère ligne ici.")
    else:
        _df_m = pd.DataFrame(_mouv)
        # Normalisation dates
        if "created_at" in _df_m.columns:
            _df_m["Date"] = pd.to_datetime(_df_m["created_at"], errors="coerce").dt.strftime("%d/%m/%Y %H:%M")
        else:
            _df_m["Date"] = ""
        # Filtres pro
        _c1, _c2, _c3 = st.columns(3)
        with _c1:
            _tous_prods = []
        try:
            _tous_prods = [str(p.get("Produit", "")) for p in (supa_get("produits") or []) if p.get("Produit")]
        except Exception:
            pass
        if not _tous_prods:
            try:
                _tous_prods = [str(p.get("Produit", "")) for p in st.session_state.get("produits", []) if p.get("Produit")]
            except Exception:
                pass
        _f_prod = st.selectbox("🔍 Produit", ["Tous"] + sorted(list(set(_tous_prods))), key="mouv_f_prod")
        with _c2:
            _f_type = st.selectbox("🏷️ Type", ["Tous", "ENTREE_RESTOCK", "SORTIE_VENTE", "CORRECTION", "SUPPRESSION"], key="mouv_f_type")
        with _c3:
            _f_agent = st.selectbox("👤 Agent", ["Tous"] + sorted([str(x) for x in _df_m.get("agent", []).dropna().unique().tolist()]), key="mouv_f_agent")
        if _f_prod != "Tous":
            _df_m = _df_m[_df_m["produit"].astype(str) == _f_prod]
        if _f_type != "Tous":
            _df_m = _df_m[_df_m["type"].astype(str) == _f_type]
        if _f_agent != "Tous":
            _df_m = _df_m[_df_m["agent"].astype(str) == _f_agent]

        if len(_df_m) == 0:
            st.info(f"Aucun mouvement pour ce filtre : Produit = {_f_prod} / Type = {_f_type} / Agent = {_f_agent}")
            st.stop()
        # KPIs
        _entrees = int(_df_m[_df_m["type"].astype(str) == "ENTREE_RESTOCK"]["quantite"].sum()) if len(_df_m) else 0
        _sorties = int(_df_m[_df_m["type"].astype(str) == "SORTIE_VENTE"]["quantite"].sum()) if len(_df_m) else 0
        _corr = int(len(_df_m[_df_m["type"].astype(str) == "CORRECTION"])) if len(_df_m) else 0
        _k1, _k2, _k3, _k4 = st.columns(4)
        _k1.metric("🟢 Entrées", f"+{_entrees}")
        _k2.metric("🔴 Sorties", f"{_sorties}")
        _k3.metric("🟠 Corrections", f"{_corr}")
        _k4.metric("📦 Mouvements", f"{len(_df_m)}")
        # Tableau pro
        _df_show = _df_m.copy()
        _df_show["Type"] = _df_show["type"].astype(str).replace({
            "ENTREE_RESTOCK": "🟢 Entrée",
            "SORTIE_VENTE": "🔴 Sortie",
            "CORRECTION": "🟠 Correction",
            "SUPPRESSION": "⚫ Suppression"
        })
        _df_show["Qté"] = _df_show["quantite"].apply(lambda x: f"+{int(x)}" if int(x or 0) > 0 else f"{int(x or 0)}")
        _df_show["Stock"] = _df_show.apply(lambda r: f"{int(r.get('stock_avant', 0) or 0)} → {int(r.get('stock_apres', 0) or 0)}", axis=1)
        _df_show = _df_show[["Date", "produit", "Type", "Qté", "Stock", "lot", "agent", "motif"]].rename(columns={
            "produit": "Produit", "lot": "Lot", "agent": "Agent", "motif": "Motif"
        })
        _df_show = _df_show.sort_values("Date", ascending=False)
        st.dataframe(_df_show, use_container_width=True, hide_index=True)

elif menu == "Clients & Livraison":
    st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800">CLIENTS & LIVRAISON - FICHIER CLIENTS + ZONES</div></div>', unsafe_allow_html=True)
    t1,t2 = st.tabs(["Liste Clients", "Nouveau Client + Zones"])
    with t1:
        st.dataframe(pd.DataFrame(st.session_state.clients), width='stretch', hide_index=True)
        st.divider()
        st.markdown("**— Agir sur un client**")
        if st.session_state.clients:
            c_sel = st.selectbox("Choisir un client :", ["-- Choisir --"] + [f"{c['Nom']} ({c.get('Telephone','')})" for c in st.session_state.clients])
            if c_sel != "-- Choisir --":
                cli_act = next(c for c in st.session_state.clients if f"{c['Nom']} ({c.get('Telephone','')})" == c_sel)
                cc1, cc2 = st.columns(2)
                with cc1:
                    mod_nom = st.text_input("Nom", value=cli_act.get("Nom",""))
                    mod_tel = st.text_input("Nouveau Téléphone", value=cli_act.get("Telephone",""))
                    mod_pays = st.selectbox("Pays", ["Togo", "Benin", "Ghana", "Cote d'Ivoire", "Nigeria", "Cameroun", "Senegal", "France", "Belgique", "Canada", "USA", "Autre"], index=(["Togo", "Benin", "Ghana", "Cote d'Ivoire", "Nigeria", "Cameroun", "Senegal", "France", "Belgique", "Canada", "USA", "Autre"].index(cli_act.get("Pays","Togo")) if cli_act.get("Pays","Togo") in ["Togo", "Benin", "Ghana", "Cote d'Ivoire", "Nigeria", "Cameroun", "Senegal", "France", "Belgique", "Canada", "USA", "Autre"] else 0))
                with cc2:
                    if mod_pays == "Togo":
                        villes_togo = ["Lome", "Atakpame", "Kara", "Sokode", "Dapaong", "Kpalime", "Tsevie", "Aného", "Sotouboua", "Bassar"]
                        mod_ville = st.selectbox("Ville", villes_togo, index=(villes_togo.index(cli_act.get("Ville","Lome")) if cli_act.get("Ville","Lome") in villes_togo else 0))
                        mod_commune = ""
                    else:
                        mod_ville = st.text_input("Ville", value=cli_act.get("Ville",""))
                        mod_commune = st.text_input("Commune", value=cli_act.get("Commune",""))
                    mod_quartier = st.text_input("Quartier", value=cli_act.get("Quartier",""))
                    mod_type = st.selectbox("Type", ["particulier", "distributeur", "revendeur", "grossiste"], index=(["particulier", "distributeur", "revendeur", "grossiste"].index(cli_act.get("Type","particulier")) if cli_act.get("Type","particulier") in ["particulier", "distributeur", "revendeur", "grossiste"] else 0))
                cb1, cb2 = st.columns(2)
                with cb1:
                    if st.button("💾 Enregistrer les modifications", key="btn_mod_client", type="primary", width='stretch'):
                        if cli_act.get("id"):
                            supa_update("clients", "id", cli_act["id"], {"nom": mod_nom, "telephone": mod_tel, "pays": mod_pays, "ville": mod_ville, "commune": mod_commune, "quartier": mod_quartier, "type": mod_type})
                            st.session_state.clients = charger_clients_supabase()
                            st.success(f"{mod_nom} modifié !")
                            st.rerun()
                with cb2:
                    if st.button("🗑 Supprimer ce client", key="btn_del_client"):
                        if cli_act.get("id"):
                            supa_delete("clients", "id", cli_act["id"])
                            st.session_state.clients = [c for c in st.session_state.clients if c.get("id") != cli_act["id"]]
                            st.success(f"{cli_act['Nom']} supprimé !")
                            st.rerun()
        st.markdown("**✏ Agir sur une zone de livraison**")
        if st.session_state.zones:
            z_sel = st.selectbox("Choisir une zone :", ["-- Choisir --"] + [z["Nom"] for z in st.session_state.zones], key="act_zone")
            if z_sel != "-- Choisir --":
                zone_act = next(z for z in st.session_state.zones if z["Nom"] == z_sel)
                nouveau_frais = st.number_input("Nouveaux Frais", min_value=0, value=int(zone_act["Frais"]), key="act_frais_zone")
                if st.button("💾 Modifier les frais", key="btn_mod_zone"):
                    if zone_act.get("id"):
                        supa_update("zones_livraison", "id", zone_act["id"], {"frais_fcfa": int(nouveau_frais)})
                    zone_act["Frais"] = int(nouveau_frais)
                    st.success(f"Frais {zone_act['Nom']} modifiés !")
                    st.rerun()
        st.markdown("**Zones de livraison APGIV**")
        st.dataframe(pd.DataFrame(st.session_state.zones), width='stretch', hide_index=True)
        st.info("Regle : Grand Lome = 1 000 F / 24h - OFFERT des 50 000 F | Peripherie = 1 500 F / 24-48h | Autres villes = 2 500 F / 48-72h | Sous-region = Sur devis / 3-7 jours | Retrait Siege = Gratuit")
    with t2:
        c1,c2 = st.columns(2)
        with c1:
            cl_nom = st.text_input("Nom client *")
            cl_tel = st.text_input("Telephone *", placeholder="90 12 34 56")
            cl_pays = st.selectbox("Pays", ["Togo", "Benin", "Ghana", "Cote d'Ivoire", "Nigeria", "Cameroun", "Senegal", "France", "Belgique", "Canada", "USA", "Autre"], index=0)
            if cl_pays == "Togo":
                cl_ville = st.selectbox("Ville", ["Lome", "Atakpame", "Kara", "Sokode", "Dapaong", "Kpalime", "Tsevie", "Aného", "Sotouboua", "Bassar"])
                cl_commune = ""
            else:
                cl_ville = st.text_input("Ville", placeholder="Ex : Cotonou / Paris / Accra")
                cl_commune = st.text_input("Commune", placeholder="Ex : Cocody / Plateau")
            cl_quartier = st.text_input("Quartier", placeholder="Agoe")
        with c2:
            cl_type = st.selectbox("Type", ["particulier", "distributeur", "revendeur", "grossiste"])
            if st.button("Creer Client", type="primary", width='stretch'):
                if cl_nom and cl_tel:
                    try:
                        supa_insert("clients", {"nom": cl_nom, "telephone": cl_tel, "pays": cl_pays, "ville": cl_ville, "commune": cl_commune, "quartier": cl_quartier, "type": cl_type})
                        st.session_state.clients = charger_clients_supabase()
                        st.success(f"Client {cl_nom} cree !")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erreur : {e}")
                else:
                    st.error("Nom + Telephone obligatoires")

        st.divider()
        st.markdown("**Simulateur livraison**")
        sim_total = st.number_input("Montant commande pour test", min_value=0, value=60000, step=5000)
        sim_zone = st.selectbox("Zone test", [z["Nom"] for z in st.session_state.zones])
        f, m = calculer_livraison(sim_zone, sim_total, st.session_state.zones)
        st.success(f"{m} | Total avec livraison : {sim_total + f} F")

elif menu == "Codes Agents":
    st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800">CODES AGENTS - VENDEURS BOUTIQUE + AGENTS MLM</div></div>', unsafe_allow_html=True)
    boutique = [a for a in st.session_state.agents if (a.get("Type") or "MLM") == "Boutique"]
    boutique_aff = [{k: v for k, v in a.items() if k != "Commission"} for a in boutique]
    mlm = [a for a in st.session_state.agents if (a.get("Type") or "MLM") == "MLM"]
    cb1, cb2, cb3 = st.columns(3)
    with cb1:
        st.metric("👥 Total Codes", len(st.session_state.agents))
    with cb2:
        st.metric("🏪 Vendeurs Boutique", len(boutique))
    with cb3:
        st.metric("🌐 Agents MLM", len(mlm))
    tab_tous, tab_boutique, tab_mlm = st.tabs(["Tous les codes", "🏪 Vendeurs Boutique", "🌐 Agents MLM"])
    with tab_tous:
        st.dataframe(pd.DataFrame(st.session_state.agents), width='stretch', hide_index=True)
        st.caption("Boutique = vend au siège, pas de parrain, pas de filleuls. MLM = parrain + filleuls + niveau.")
        st.markdown("**— Modifier un code**")
        if st.session_state.agents:
            a_mod = st.selectbox("Choisir un agent à modifier :", ["-- Choisir --"] + [f"{a['Nom']} ({a['Code']})" for a in st.session_state.agents], key="mod_agent_sel")
            if a_mod != "-- Choisir --":
                ag_act = next(a for a in st.session_state.agents if f"{a['Nom']} ({a['Code']})" == a_mod)
                m1, m2 = st.columns(2)
                with m1:
                    mod_nom_ag = st.text_input("Nom", value=ag_act.get("Nom",""), key="mod_ag_nom")
                    mod_code_ag = st.text_input("Nouveau Code", value=ag_act.get("Code",""), key="mod_ag_code")
                    mod_tel_ag = st.text_input("Téléphone", value=ag_act.get("Telephone",""), key="mod_ag_tel")
                    mod_type_ag = st.selectbox("Type", ["Boutique", "MLM"], index=(["Boutique", "MLM"].index(ag_act.get("Type","Boutique")) if ag_act.get("Type","Boutique") in ["Boutique", "MLM"] else 0), key="mod_ag_type")
                with m2:
                    niveaux = ["Starter", "Distributeur", "Vendeur Boutique", "Bronze", "Argent", "Or", "Diamant"]
                    mod_niveau_ag = st.selectbox("Nouveau Niveau", niveaux, index=(niveaux.index(ag_act.get("Niveau","Starter")) if ag_act.get("Niveau","Starter") in niveaux else 0), key="mod_ag_niveau")
                    mod_parrain_ag = st.text_input("Parrain", value=ag_act.get("Parrain",""), key="mod_ag_parrain")
                    mod_boutique_ag = st.text_input("Boutique", value=ag_act.get("Boutique",""), key="mod_ag_boutique")
                    mod_comm_ag = st.number_input("Commission", value=float(ag_act.get("Commission", 0) or 0), key="mod_ag_comm")
                if st.button("💾 Modifier cet agent", key="btn_mod_agent_tous"):
                    if ag_act.get("id"):
                        supa_update("agents", "id", ag_act["id"], {"nom": mod_nom_ag, "code": mod_code_ag, "telephone": mod_tel_ag, "type": mod_type_ag, "niveau": mod_niveau_ag, "parrain": mod_parrain_ag, "boutique": mod_boutique_ag, "commission": mod_comm_ag})
                        ag_act["Nom"] = mod_nom_ag
                        ag_act["Code"] = mod_code_ag
                        ag_act["Telephone"] = mod_tel_ag
                        ag_act["Type"] = mod_type_ag
                        ag_act["Niveau"] = mod_niveau_ag
                        ag_act["Parrain"] = mod_parrain_ag
                        ag_act["Boutique"] = mod_boutique_ag
                        ag_act["Commission"] = mod_comm_ag
                        st.success(f"{ag_act['Nom']} modifié !")
                        st.rerun()
        st.divider()
        st.markdown("**🗑 Supprimer un code de test**")
        if st.session_state.agents:
            a_suppr = st.selectbox("Supprimer un code (test) :", ["-- Choisir --"] + [f"{a['Nom']} ({a['Code']})" for a in st.session_state.agents], key="suppr_agent_tous")
            if a_suppr != "-- Choisir --" and st.button("🗑 Supprimer ce code", key="btn_suppr_agent_tous"):
                a_del = next(a for a in st.session_state.agents if f"{a['Nom']} ({a['Code']})" == a_suppr)
                if a_del.get("id"):
                    try:
                        supa_delete("agents", "id", a_del["id"])
                    except Exception as e:
                        st.error(f"Erreur Supabase : {e}")
                st.session_state.agents = [a for a in st.session_state.agents if a["Code"] != a_del["Code"]]
                st.success(f"{a_del['Nom']} supprimé !")
                st.rerun()

            st.divider()   
            st.markdown("**Créer un nouveau code**")
            new_type = st.selectbox("Type *", ["Boutique", "MLM"])
            new_nom = st.text_input("Nouveau Nom Agent / Vendeur")
            new_code = st.text_input("Code Unique", placeholder="APG-005")
            new_tel = st.text_input("Téléphone", placeholder="90 12 34 56")
            if new_type == "Boutique":
                new_boutique = st.selectbox("Boutique", ["Siège Dékon", "Boutique Agoè", "Boutique Autre"])
                new_parrain = "Siège"
                new_niveau = "Vendeur Boutique"
            else:
                new_boutique = "Siège Dékon"
                new_parrain = st.selectbox("Parrain", [a["Nom"] for a in st.session_state.agents] + ["PDG"])
                new_niveau = st.selectbox("Niveau", ["Starter", "Distributeur", "Leader"])
            if st.button("Attribuer Code", width='stretch'):
                if new_nom and new_code:
                    if any(a["Code"] == new_code for a in st.session_state.agents):
                        st.error(f"Code {new_code} déjà utilisé !")
                    else:
                        try:
                            supa_insert("agents", {"nom": new_nom, "code": new_code, "type_agent": new_type, "niveau": new_niveau, "parrain": new_parrain, "telephone": new_tel, "boutique": new_boutique, "commission_fcfa": 0})
                        except Exception:
                            supa_insert("agents", {"nom": new_nom, "code": new_code, "niveau": new_niveau, "parrain": new_parrain, "commission_fcfa": 0})
                        st.session_state.agents = charger_agents_supabase()
                        st.success(f"{new_type} {new_nom} créé : {new_code} !")
                        st.rerun()
                else:
                    st.error("Nom + Code obligatoires")
    with tab_boutique:
        st.markdown("**Vendeurs Boutique — vente au siège Dékon, ventes directe sans commission MLM**")
        if boutique:
            st.dataframe(pd.DataFrame(boutique_aff), width='stretch', hide_index=True)
        else:
            st.info("Aucun vendeur boutique pour le moment.")
        st.divider()
        if st.session_state.ventes:
            df_v = pd.DataFrame(st.session_state.ventes)
            # Seulement les vendeurs Boutique, pas les MLM
            _noms_boutique = [a.get("Nom") for a in boutique] + [a.get("Code") for a in boutique] + [f"{a.get('NOM')} ({a.get('Code')})" for a in boutique]
            df_v = df_v[df_v["Agent"].isin(_noms_boutique)]
            best = df_v.groupby("Agent")["Total"].sum().sort_values(ascending=False)
            st.markdown("**Performance par vendeur**")
            st.bar_chart(best, width='stretch')
        else:
            st.info("Aucune vente pour le graphique.")
    with tab_mlm:
        st.markdown("**Agents MLM — réseau, parrainage, niveau Starter / Distributeur / Leader**")
        if mlm:
            st.dataframe(pd.DataFrame(mlm), width='stretch', hide_index=True)
            for agent in mlm:
                filleuls = [a["Nom"] for a in st.session_state.agents if a.get("Parrain") == agent["Nom"]]
                if filleuls:
                    st.write(f"👑 **{agent['Nom']} ({agent['Niveau']})** → {', '.join(filleuls)} | Commission: {agent['Commission']} F")
        else:
            st.info("Aucun agent MLM pour le moment.")


elif menu == "MLM & Reseau":
    st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800">MLM & RESEAU - GESTION COMPLETE</div></div>', unsafe_allow_html=True)
    agents_mlm = [a for a in st.session_state.agents if (a.get("Type") or "MLM") == "MLM"]
    ordre_niveau = {"Leader": 0, "Distributeur": 1, "Starter": 2, "Vendeur Boutique": 3}
    agents_mlm = sorted(agents_mlm, key=lambda a: (ordre_niveau.get(a.get("Niveau","Starter"), 9), (a.get("Nom") or "").lower()))
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("🌐 Agents MLM", len(agents_mlm))
    with m2:
        st.metric("👑 Leaders", len([a for a in agents_mlm if a.get("Niveau") == "Leader"]))
    with m3:
        st.metric("📦 Distributeurs", len([a for a in agents_mlm if a.get("Niveau") == "Distributeur"]))
    with m4:
        st.metric("🌱 Starters", len([a for a in agents_mlm if a.get("Niveau") == "Starter"]))
    if agents_mlm:
        if st.button("🗑 Vider tout le tableau MLM", width='stretch'):
            for a in list(agents_mlm):
                try:
                    if a.get("id"):
                        supa_delete("agents", "id", a["id"])
                except Exception:
                    pass
            st.session_state.agents = []
            st.success("Tableau MLM vidé !")
            st.rerun()
    else:
        st.info("Tableau MLM vide — prêt à remplir.")
    st.markdown("**Tableau MLM — ordonné par Niveau puis par Nom**")
    if agents_mlm:
        df_mlm = pd.DataFrame(agents_mlm)
        cols_ordre = [c for c in ["Code", "Nom", "Niveau", "Parrain", "Telephone", "Commission"] if c in df_mlm.columns]
        st.dataframe(df_mlm[cols_ordre], width='stretch', hide_index=True)
    else:
        st.info("Aucun agent MLM pour le moment.")
    st.divider()
    st.markdown("**🌳 Arbre du réseau — Parrain → Filleuls**")
    if not agents_mlm:
        st.info("Aucun réseau à afficher pour le moment.")
    else:
        for agent in agents_mlm:
            filleuls = sorted([a for a in agents_mlm if a.get("Parrain") == agent["Nom"]], key=lambda x: (x.get("Nom") or "").lower())
            nb = len(filleuls)
            texte_filleuls = ", ".join([f"{f['Nom']} ({f['Niveau']})" for f in filleuls]) if filleuls else "— Aucun filleul —"
            st.write(f"👑 **{agent['Nom']}** — {agent['Niveau']} — Code {agent['Code']} — Parrain : {agent.get('Parrain','—')} — {nb} filleul(s)")
            st.caption(f"↳ Filleuls : {texte_filleuls} | Commission : {agent['Commission']} F")
            st.write("")
    st.divider()
    g1, g2 = st.columns(2)
    with g1:
        st.markdown("**— 1. Corriger un agent MLM**")
        if agents_mlm:
            agent_a_corriger = st.selectbox("Choisir l'agent à corriger *", [f"{a['Nom']} ({a['Code']})" for a in agents_mlm], key="mlm_corr_sel")
            a_sel = next(a for a in agents_mlm if f"{a['Nom']} ({a['Code']})" == agent_a_corriger)
            mc1, mc2 = st.columns(2)
            with mc1:
                mod_nom_mlm = st.text_input("Nom", value=a_sel.get("Nom",""), key="mlm_corr_nom")
                mod_code_mlm = st.text_input("Code", value=a_sel.get("Code",""), key="mlm_corr_code")
                mod_tel_mlm = st.text_input("Téléphone", value=a_sel.get("Telephone",""), key="mlm_corr_tel")
                mod_type_mlm = st.selectbox("Type", ["MLM", "Boutique"], index=(["MLM", "Boutique"].index(a_sel.get("Type","MLM")) if a_sel.get("Type","MLM") in ["MLM", "Boutique"] else 0), key="mlm_corr_type")
            with mc2:
                niveaux_mlm = ["Starter", "Distributeur", "Leader", "Bronze", "Argent", "Or", "Diamant"]
                mod_niveau_mlm = st.selectbox("Nouveau Niveau *", niveaux_mlm, index=(niveaux_mlm.index(a_sel.get("Niveau","Starter")) if a_sel.get("Niveau","Starter") in niveaux_mlm else 0), key="mlm_corr_niveau")
                mod_parrain_mlm = st.selectbox("Nouveau Parrain *", ["PDG"] + [a["Nom"] for a in agents_mlm], index=(["PDG"] + [a["Nom"] for a in agents_mlm].index(a_sel.get("Parrain","PDG")) if a_sel.get("Parrain","PDG") in ["PDG"] + [a["Nom"] for a in agents_mlm] else 0), key="mlm_corr_parrain")
                mod_boutique_mlm = st.text_input("Boutique", value=a_sel.get("Boutique",""), key="mlm_corr_boutique")
                mod_comm_mlm = st.number_input("Commission", value=float(a_sel.get("Commission", 0) or 0), key="mlm_corr_comm")
            if st.button("💾 Enregistrer la correction", width='stretch', key="mlm_save"):
                try:
                    if a_sel.get("id"):
                        supa_update("agents", "id", a_sel["id"], {"nom": mod_nom_mlm, "code": mod_code_mlm, "telephone": mod_tel_mlm, "type": mod_type_mlm, "niveau": mod_niveau_mlm, "parrain": mod_parrain_mlm, "boutique": mod_boutique_mlm, "commission": mod_comm_mlm})
                    a_sel["Nom"] = mod_nom_mlm
                    a_sel["Code"] = mod_code_mlm
                    a_sel["Telephone"] = mod_tel_mlm
                    a_sel["Type"] = mod_type_mlm
                    a_sel["Niveau"] = mod_niveau_mlm
                    a_sel["Parrain"] = mod_parrain_mlm
                    a_sel["Boutique"] = mod_boutique_mlm
                    a_sel["Commission"] = mod_comm_mlm
                    st.success(f"{a_sel['Nom']} corrigé")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erreur : {e}")
        else:
            st.info("Aucun agent à corriger.")
    with g2:
        st.markdown("**➕ 2. Ajouter un filleul**")
        f_nom = st.text_input("Nom du filleul *", placeholder="Ex : Awa", key="mlm_f_nom")
        f_code = st.text_input("Code du filleul *", placeholder="Ex : APG-010", key="mlm_f_code")
        f_tel = st.text_input("Téléphone du filleul", placeholder="90 12 34 56", key="mlm_f_tel")
        f_parrain = st.selectbox("Parrain du filleul *", ["PDG"] + [a["Nom"] for a in agents_mlm], key="mlm_f_parrain")
        f_niveau = st.selectbox("Niveau de départ *", ["Starter", "Distributeur"], key="mlm_f_niveau")
        if st.button("➕ Ajouter le filleul", width='stretch', type="primary", key="mlm_f_add"):
            if f_nom and f_code:
                if any(a["Code"] == f_code for a in st.session_state.agents):
                    st.error(f"Code {f_code} déjà utilisé !")
                else:
                    try:
                        supa_insert("agents", {"nom": f_nom, "code": f_code, "type_agent": "MLM", "niveau": f_niveau, "parrain": f_parrain, "telephone": f_tel, "boutique": "—", "commission_fcfa": 0})
                    except Exception:
                        supa_insert("agents", {"nom": f_nom, "code": f_code, "niveau": f_niveau, "parrain": f_parrain, "commission_fcfa": 0})
                    st.session_state.agents = charger_agents_supabase()
                    st.success(f"Filleul {f_nom} ({f_code}) ajouté sous {f_parrain} !")
                    st.rerun()
            else:
                st.error("Nom + Code obligatoires")

elif menu == "Temoignages Clients":
    st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800">TEMOIGNAGES CLIENTS - PREUVE SOCIALE</div></div>', unsafe_allow_html=True)
    for t in st.session_state.temoignages:
        st.markdown(f"<div style='border:2px solid {VERT}; border-left:6px solid {OR}; padding:14px; margin:10px 0; background:white; border-radius:12px'><b>{t['Client']}</b> - {t['Produit']} - {'⭐'*int(t['Note'])}<br><i>\"{t['Message']}\"</i><br><small>{t['Date']}</small></div>", unsafe_allow_html=True)
    tc1,tc2 = st.columns(2)
    with tc1:
        t_client = st.text_input("Nom Client *")
        t_produit = st.selectbox("Produit Concerne *", [s["Produit"] for s in st.session_state.stock])
        t_note = st.slider("Note *", 1, 5, 5)
    with tc2:
        t_msg = st.text_area("Temoignage *")
        if st.button("Publier Temoignage", type="primary", width='stretch'):
            if t_client and t_msg:
                try:
                    supa_insert("temoignages", {"client": t_client, "produit": t_produit, "note": int(t_note), "message": t_msg, "date": datetime.now().strftime("%d/%m/%Y")})
                    st.session_state.temoignages = charger_temoignages_supabase()
                    st.success("Temoignage sauve !")
                    st.rerun()
                except Exception as e:
                    st.warning(f"Sauve en local : {e}")
    st.divider()
    st.markdown("**✏ Modifier un témoignage**")
    if st.session_state.temoignages:
        t_mod = st.selectbox("Choisir un témoignage à modifier :", ["-- Choisir --"] + [f"{t['Client']} - {t['Produit']}" for t in st.session_state.temoignages], key="mod_temoignage")
        if t_mod != "-- Choisir --":
            tem_act = next(t for t in st.session_state.temoignages if f"{t['Client']} - {t['Produit']}" == t_mod)
            m1, m2 = st.columns(2)
            with m1:
                nouveau_msg = st.text_area("Nouveau Message", value=tem_act.get("Message",""), key="mod_msg_tem")
                nouvelle_note = st.slider("Nouvelle Note", 1, 5, int(tem_act.get("Note", 5)), key="mod_note_tem")
            with m2:
                nouveau_produit_tem = st.selectbox("Nouveau Produit", [s["Produit"] for s in st.session_state.stock], key="mod_produit_tem")
                if st.button("💾 Enregistrer la modification", key="btn_mod_tem"):
                    try:
                        if tem_act.get("id"):
                            supa_update("temoignages", "id", tem_act["id"], {"message": nouveau_msg, "note": int(nouvelle_note), "produit": nouveau_produit_tem})
                        tem_act["Message"] = nouveau_msg
                        tem_act["Note"] = int(nouvelle_note)
                        tem_act["Produit"] = nouveau_produit_tem
                        st.success(f"Témoignage de {tem_act['Client']} modifié !")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erreur : {e}")
    st.divider()
    st.markdown("**🗑 Supprimer un témoignage**")
    if st.session_state.temoignages:
        t_sel = st.selectbox("Choisir un témoignage :", ["-- Choisir --"] + [f"{t['Client']} - {t['Produit']}" for t in st.session_state.temoignages], key="act_temoignage")
        if t_sel != "-- Choisir --" and st.button("🗑 Supprimer ce témoignage", key="btn_del_temoignage"):
            tem_del = next((t for t in st.session_state.temoignages if f"{t['Client']} - {t['Produit']}" == t_sel), None)
            try:
                if tem_del and tem_del.get("id"):
                    supa_delete("temoignages", "id", tem_del["id"])
            except Exception as e:
                st.warning(f"Supprimé de l'affichage, Supabase : {e}")
            st.session_state.temoignages = [t for t in st.session_state.temoignages if f"{t['Client']} - {t['Produit']}" != t_sel]
            st.success("Témoignage supprimé !")
            st.rerun()

elif menu == "Inventaire":
    st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800">📦 INVENTAIRE - COMPTAGE PHYSIQUE APGIV</div></div>', unsafe_allow_html=True)
    st.caption(f"Comptage du {date.today().strftime('%d/%m/%Y')} - Produits APGIV depuis Supabase, pas de fichier Excel.")
    tab_inventaire, tab_auto, tab_histo, tab_params = st.tabs(["📋 Comptage Manuel", "🤖 Auto Inventaire", "📜 Historique", "⚙ PIN"])
    with tab_inventaire:
        if not st.session_state.stock:
            st.error("Aucun stock trouvé")
            st.stop()
        df_theo = pd.DataFrame(st.session_state.stock)
        prix_col = "Prix Unitaire" if "Prix Unitaire" in df_theo.columns else "Prix" if "Prix" in df_theo.columns else None
        valeur_theo = int((df_theo[prix_col] * df_theo["Stock"]).sum()) if len(df_theo) and prix_col else 0
        st.info(f"Theorique : {len(df_theo)} produits | Stock total : {int(df_theo['Stock'].sum())} unites | Valeur : {valeur_theo:,} F")
        seuil_bas = st.slider("Seuil alerte stock bas par produit", 1, 50, 20)
        faibles = df_theo[df_theo["Stock"] <= seuil_bas]
        if not faibles.empty:
            texte_faibles = ", ".join([str(r["Produit"]) + " (" + str(r["Stock"]) + ")" for _, r in faibles.iterrows()])
            st.warning("Stock faible : " + texte_faibles)
        st.subheader("1. Comptage physique")
        inventaire_rows = []
        for _, row in df_theo.iterrows():
            inventaire_rows.append({"Produit": row.get("Produit", row.get("Nom", row.get("Nom Produit", "Inconnu"))), "Lot": row.get("Lot","-"), "Peremption": row.get("Peremption","-"), "Theorique": row.get("Stock", row.get("Theorique", 0)), "Reel": row.get("Stock", row.get("Theorique", 0)), "Prix": row.get("Prix Unitaire", row.get("Prix", 0)), "Theorique": int(row.get("Stock", 0)), "Reel": int(row.get("Stock", 0)), "Etat": "Bon", "Raison ecart": ""})
        df_edit = pd.DataFrame(inventaire_rows)
        edited = st.data_editor(df_edit, column_config={"Produit": st.column_config.TextColumn(disabled=True), "Lot": st.column_config.TextColumn(disabled=True), "Peremption": st.column_config.TextColumn(disabled=True), "Prix Achat": st.column_config.NumberColumn(disabled=True, format="%d F"), "Theorique": st.column_config.NumberColumn(disabled=True), "Reel": st.column_config.NumberColumn(min_value=0, step=1), "Etat": st.column_config.SelectboxColumn(options=["Bon", "Endommagé", "Ecran cassé", "Incomplet", "Volé", "Perdu"], required=True), "Raison ecart": st.column_config.TextColumn()}, hide_index=True, width='stretch', height=350, key="inventaire_editor")
        st.subheader("2. Validation et calcul")
        col1, col2 = st.columns(2)
        user_compte = col1.text_input("Qui a compté ? *", placeholder="ENAM")
        photo_preuve = col2.file_uploader("Photo preuve (optionnel)", type=["jpg", "png"])
        if st.button("Calculer écarts", type="primary", width='stretch'):
            if not user_compte:
                st.error("Nom obligatoire")
            else:
                edited["Ecart"] = edited["Reel"] - edited["Theorique"]
                manquants = edited[edited["Reel"] < edited["Theorique"]].copy()
                manquants["Qte manquante"] = manquants["Theorique"] - manquants["Reel"]
                endommages = edited[edited["Etat"] != "Bon"]
                perte_manquants = int((manquants["Qte manquante"] * manquants["Prix Achat"]).sum()) if len(manquants) else 0
                perte_endommages = int((endommages["Prix Achat"] * endommages["Reel"]).sum() * 0.5) if len(endommages) else 0
                perte_totale = perte_manquants + perte_endommages
                nb_theo = int(edited["Theorique"].sum())
                nb_reel = int(edited["Reel"].sum())
                fiabilite = (nb_reel / nb_theo * 100) if nb_theo else 100.0
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Manquants (unites)", f"{int(manquants['Qte manquante'].sum()) if len(manquants) else 0}")
                c2.metric("Endommages (lignes)", f"{len(endommages)}")
                c3.metric("Perte estimee", f"{perte_totale:,.0f} F")
                c4.metric("Fiabilite", f"{fiabilite:.1f} %")
                if not manquants.empty:
                    st.error("Manquants :")
                    st.dataframe(manquants[["Produit", "Lot", "Theorique", "Reel", "Qte manquante", "Prix Achat", "Raison ecart"]], width='stretch', hide_index=True)
                if not endommages.empty:
                    st.warning("Endommages :")
                    st.dataframe(endommages, width='stretch', hide_index=True)
                st.session_state["last_edited"] = edited
                st.session_state["last_perte"] = perte_totale
                st.session_state["last_user_compte"] = user_compte
        st.divider()
        if "last_edited" in st.session_state:
            st.subheader("3. Cloture inventaire")
            pin_inv = st.text_input("PIN Proprietaire pour valider ajustement", type="password", key="pin_inv_cloture")
            if st.button("Valider et ajuster stock", width='stretch'):
                if hashlib.sha256(pin_inv.encode()).hexdigest() != hashlib.sha256(st.session_state.pin.encode()).hexdigest():
                    st.error("PIN incorrect")
                else:
                    edited_final = st.session_state["last_edited"]
                    manquants = edited_final[edited_final["Reel"] < edited_final["Theorique"]]
                    for _, r in edited_final.iterrows():
                        prod = next((s for s in st.session_state.stock if s["Produit"] == r["Produit"]), None)
                        if prod:
                            prod["Stock"] = int(r["Reel"])
                            try:
                                if prod.get("id"):
                                    supa_update_stock(prod["id"], int(r["Reel"]))
                            except Exception:
                                pass
                    save_historique_inventaire({"date": str(date.today()), "heure": datetime.now().strftime("%H:%M:%S"), "par": st.session_state.get("last_user_compte",""), "type": "Manuel", "manquants": int(manquants["Theorique"].sum() - manquants["Reel"].sum()) if len(manquants) else 0, "endommages": int(len(edited_final[edited_final["Etat"] != "Bon"])), "perte": int(st.session_state["last_perte"]), "details": edited_final.to_dict(orient="records")})
                    st.success("Inventaire validé et stock ajusté")
                    st.balloons()
                    del st.session_state["last_edited"]
                    st.rerun()
    with tab_auto:
        st.title("📦 Inventaire - Automatique")
        st.caption("Comptage du " + date.today().strftime("%d/%m/%Y") + " - Version Auto")
        st.subheader("🤖 Inventaire 100% Automatique")
        st.caption("Le systeme compare automatiquement ton stock theorique avec la realite")
        df_auto = pd.DataFrame(st.session_state.stock)
        stock_theo_total = int(df_auto["Stock"].sum()) if len(df_auto) else 0
        
        prix_col_auto = "Prix Unitaire" if "Prix Unitaire" in df_auto.columns else "Prix" if "Prix" in df_auto.columns else None
        valeur_theo_auto = int((df_auto[prix_col_auto] * df_auto["Stock"]).sum()) if len(df_auto) and prix_col_auto else 0
        avec_fiche = 0
        for _, r in df_auto.iterrows():
            if str(r.get("Lot", "-")) != "-" and str(r.get("Peremption", "-")) != "-":
                avec_fiche += 1
        a1, a2, a3 = st.columns(3)
        with a1:
            st.metric("📦 En Stock Theorique", str(stock_theo_total))
        with a2:
            st.metric("💰 Valeur Theorique Achat", f"{valeur_theo_auto:,} F")
        with a3:
            st.metric("🖼 Avec Fiche Complete", str(avec_fiche) + " / " + str(len(df_auto)))
        st.divider()
        st.subheader("🔍 Detection automatique d'anomalies")
        anomalies = detecter_anomalies_inventaire(df_auto)
        if anomalies:
            st.error(str(len(anomalies)) + " anomalies detectees automatiquement")
            st.dataframe(pd.DataFrame(anomalies), width='stretch', hide_index=True)
        else:
            st.success("Aucune anomalie - Stock propre")
        st.divider()
        st.subheader("📉 Alertes Stock Bas Automatiques")
        seuil_auto = st.slider("Seuil alerte auto", 1, 50, 20, key="seuil_auto_inv")
        faibles_auto = df_auto[df_auto["Stock"] <= seuil_auto].copy()
        if not faibles_auto.empty:
            faibles_auto["Alerte"] = "🔴 A COMMANDER"
            st.dataframe(faibles_auto[["Produit", "Stock", "Alerte"]].rename(columns={"Stock": "Qte"}), width='stretch', hide_index=True)
            liste_reco = ", ".join([str(x) for x in faibles_auto["Produit"].tolist()])
            st.warning("Il faut recommander : " + liste_reco)
        else:
            st.success("Aucun produit sous le seuil - Stock OK")
        st.divider()
        st.subheader("⚡ Inventaire Flash en 1 Clic")
        st.caption("Au lieu de cocher ligne par ligne, clique ici pour dire que tout le stock theorique est bien la")
        user_auto = st.text_input("Qui valide l'auto inventaire ?", placeholder="ENAM", key="user_auto_inv")
        if st.button("🤖 LANCER INVENTAIRE AUTOMATIQUE", type="primary", width='stretch'):
            if not user_auto:
                st.error("Nom obligatoire - Qui valide ?")
            elif anomalies:
                st.warning("Il y a des anomalies ci-dessus. Corrige-les d'abord dans Magasin & Restockage (Lot / Peremption / Prix), puis relance.")
            else:
                lignes_auto = []
                for _, r in df_auto.iterrows():
                    lignes_auto.append({"Produit": r.get("Produit", r.get("Nom", r.get("Nom Produit", "Inconnu"))), "Lot": r.get("Lot", "-"), "Peremption": r.get("Peremption", "-"), "Prix Achat": int(r.get("Prix", 0)), "Theorique": int(r.get("Stock", 0)), "Reel": int(r.get("Stock", 0)), "Etat": "Bon", "Raison ecart": "Auto - Flash"})
                save_historique_inventaire({"date": str(date.today()), "heure": datetime.now().strftime("%H:%M:%S"), "par": user_auto, "type": "Auto Flash", "manquants": 0, "endommages": 0, "perte": 0, "details": lignes_auto})
                st.success("Inventaire Auto valide - Tout le stock theorique est confirme present : " + str(stock_theo_total) + " unites")
                st.balloons()
                st.rerun()
    with tab_histo:
        st.subheader("Historique")
        hist = charger_historique_inventaire()
        if hist:
            st.dataframe(pd.DataFrame([{"Date": h["date"], "Heure": h.get("heure",""), "Par": h["par"], "Type": h.get("type", "Manuel"), "Manquants": h["manquants"], "Endommages": h.get("endommages", 0), "Perte": h["perte"]} for h in hist[-20:]]), width='stretch', hide_index=True)
            if st.button("Voir le dernier detail complet"):
                _details = hist[-1].get("details", [])
                if _details:
                    _df_det = pd.DataFrame(_details)
                    # On renomme pour affichage PRO
                    _df_det = _df_det.rename(columns={"Produit":"Produit","Theorique":"Théorique","Reel":"Réel","Prix":"Prix (F)","Etat":"État","Raison ecart":"Raison écart"})
                    _c1, _c2, _c3 = st.columns(3)
                    _c1.metric("Produits comptés", len(_df_det))
                    _c2.metric("Ecarts", 0)
                    _c3.metric("Produits", len(_df_det))
                    st.dataframe(_df_det, width="stretch", hide_index=True)
                else:
                    st.info("Aucun détail pour cet inventaire.")

        else:
            st.info("Aucun historique")
    with tab_params:
        st.caption("🔒 Zone proprietaire - PIN commun / Inventaire")
        st.subheader("⚙ Modifier PIN Proprietaire")
        st.info("Ce PIN est le meme que Compta Privee et Comptabilite Centrale. PIN actuel : " + st.session_state.pin)
        with st.form("change_pin_inv"):
            nom_agent_urg_pin = st.text_input("Si PDG absent - Ton nom d'agent :", key="nom_urg_pin", placeholder="Ex: Diane")
            old_pin = st.text_input("Ancien code PIN *", type="password")
            new_pin = st.text_input("Nouveau code PIN (4 chiffres) *", type="password")
            confirm_pin = st.text_input("Confirmer nouveau PIN *", type="password")
            submit = st.form_submit_button("Changer le code PIN", type="primary", width='stretch')
            if submit:
                est_urgence_pin = (old_pin == st.session_state.get("CODE_URGENCE_PDG", "") and old_pin != ""and nom_agent_urg_pin.strip() != "")
                if not est_urgence_pin and hashlib.sha256(old_pin.encode()).hexdigest() != hashlib.sha256(st.session_state.pin.encode()).hexdigest():
                    st.error("Ancien code PIN incorrect")
                elif len(new_pin) < 4:
                    st.error("PIN trop court, min 4 chiffres")
                elif new_pin != confirm_pin:
                    st.error("Confirmation differente")
                else:
                    st.session_state.pin = new_pin
                    sauvegarder_pin(new_pin)
                    st.success("✅ PIN change avec succes ! Nouveau PIN : " + new_pin)
                    st.balloons()

elif menu == "Comptabilite Centrale":
    st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800">COMPTABILITE CENTRALE - CAISSE INTELLIGENTE</div></div>', unsafe_allow_html=True)
    sync_ventes_auto_caisse()
    all_data = load_caisse()
    today_str = str(date.today())
    today_data = get_today_data_caisse(all_data, today_str)
    soldes_theoriques = {}
    for m in METHODS_CAISSE:
        _ouv = today_data.get("ouverture") or {}
        _va = today_data.get("ventes_auto") or {}
        if not isinstance(_va, dict):
            _va = {}
        _vm = today_data.get("ventes_manuelles") or []
        soldes_theoriques[m] = _ouv.get(m, 0) + _va.get(m, 0) + sum(float(v.get("montant") or v.get("Total") or 0) if isinstance(v, dict) else 0 for v in _vm if isinstance(v, dict) and (v.get("methode") == m or v.get("mode_paiement") == m or v.get("Paiement") == m or True))
        # --- Correctif Transferts : Interne = TOTAL pareil, Externe = TOTAL diminue ---
    for t in today_data.get("transferts", []):
        mont = t.get("montant", 0) or 0
        de_t = t.get("de", "")
        vers_t = t.get("vers", "")
        type_t = t.get("type", "Interne")
        if de_t in soldes_theoriques:
            soldes_theoriques[de_t] -= mont
        if type_t == "Interne" and vers_t in soldes_theoriques:
            soldes_theoriques[vers_t] += mont
    # Externe : on ne rajoute rien, l'argent est sorti
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Espèces", f"{soldes_theoriques['Espèces']:,} F")
    c2.metric("Flooz", f"{soldes_theoriques['Flooz']:,} F")
    c3.metric("TMoney", f"{soldes_theoriques['TMoney']:,} F")
    c4.metric("Mixx", f"{soldes_theoriques['Mixx']:,} F")
    c5.metric("TOTAL", f"{sum(soldes_theoriques.values()):,} F")
    st.caption(f"Journée du {date.today().strftime('%d/%m/%Y')} | Ventes auto Tableau de Bord APGIV : {sum(today_data['ventes_auto'].values()):,} F")
    
    st.divider()
    tabs = st.tabs(["Ouverture", "Opérations", "Transfert", "Clôture", "Contrôle", "📄 Rapports PDF PDG"])
    with tabs[0]:
        if today_data["ouverture_par"]:
            st.success(f"Ouvert à {today_data['heure_ouverture']} par {today_data['ouverture_par']}")
            _ouv = today_data.get("ouverture", {}) or {}
            _o1, _o2, _o3, _o4 = st.columns(4)
            _o1.metric("💵 Espèces", f"{int(_ouv.get('Espèces', 0)):,} F")
            _o2.metric("📱 Flooz", f"{int(_ouv.get('Flooz', 0)):,} F")
            _o3.metric("📱 TMoney", f"{int(_ouv.get('TMoney', 0)):,} F")
            _o4.metric("📱 Mixx", f"{int(_ouv.get('Mixx', 0)):,} F")
            st.caption(f"Total ouverture : {int(sum(_ouv.get(k, 0) for k in ['Espèces','Flooz','TMoney','Mixx'])):,} F")
# --- ✏️ Corriger Ouverture en cas d'erreur ---
            with st.expander("✏️ Modifier / ❌ Annuler Ouverture - en cas d'erreur"):
                        st.caption(f"Ouvert par : {today_data.get('ouverture_par','')} - Code : {today_data.get('ouverture_code','-')}")
                        with st.form("corriger_ouverture"):
                            cc1, cc2 = st.columns(2)
                            code_corr = cc1.text_input("Code agent * pour confirmer correction", placeholder="Ex: APG-001")
                            mod_espece = cc1.number_input("Espèces corrigées", 0, step=1000, value=int(_ouv.get('Espèces', 0)))
                            mod_flooz = cc2.number_input("Flooz corrigés", 0, step=1000, value=int(_ouv.get('Flooz', 0)))
                            mod_tmoney = cc1.number_input("TMoney corrigés", 0, step=1000, value=int(_ouv.get('TMoney', 0)))
                            mod_mixx = cc2.number_input("Mixx corrigés", 0, step=1000, value=int(_ouv.get('Mixx', 0)))
                            b_mod, b_ann = st.columns(2)
                            btn_mod = b_mod.form_submit_button("✏️ Modifier Ouverture", width="stretch")
                            btn_ann = b_ann.form_submit_button("❌ Annuler Ouverture", width="stretch")
                            if btn_mod:
                                if not code_corr:
                                    st.error("Code agent obligatoire pour modifier")
                                else:
                                    ancien_total = int(sum(_ouv.get(k, 0) for k in ['Espèces', 'Flooz', 'TMoney', 'Mixx']))
                                    nouveau = {"Espèces": mod_espece, "Flooz": mod_flooz, "TMoney": mod_tmoney, "Mixx": mod_mixx}
                                    nouveau_total = int(sum(nouveau.values()))
                                    today_data["ouverture"] = nouveau
                                    today_data["ouverture_code"] = code_corr
                                    add_log_caisse(today_data, "MODIFICATION OUVERTURE", today_data.get("ouverture_par",""), nouveau_total, "", f"Code: {code_corr} - Ancien: {ancien_total:,} -> Nouveau: {nouveau_total:,}")
                                    all_data[today_str] = today_data
                                    save_caisse(all_data)
                                    st.success("Ouverture modifiée - tracée dans Journal PDG")
                                    st.rerun()
                            if btn_ann:
                                if not code_corr:
                                    st.error("Code agent obligatoire pour annuler")
                                else:
                                    ancien_total = int(sum(_ouv.get(k, 0) for k in ['Espèces', 'Flooz', 'TMoney', 'Mixx']))
                                    add_log_caisse(today_data, "ANNULATION OUVERTURE", today_data.get("ouverture_par",""), ancien_total, "", f"Code: {code_corr} - Ouverture annulée, à refaire")
                                    today_data["ouverture"] = {}
                                    today_data["ouverture_par"] = ""
                                    today_data["ouverture_code"] = ""
                                    today_data["heure_ouverture"] = ""
                                    all_data[today_str] = today_data
                                    save_caisse(all_data)
                                    st.warning("Ouverture annulée - refais l'Ouverture")
                                    st.rerun()


        else:
            if st.session_state.get("msg_ouverture"):
                st.success(st.session_state["msg_ouverture"])
                del st.session_state["msg_ouverture"]
            if st.session_state.get("erreur_caisse"):
                st.error(st.session_state["erreur_caisse"])
                del st.session_state["erreur_caisse"]
            with st.form("ouverture"):
                    c1, c2 = st.columns(2)
                    user_ouv = c1.text_input("Qui ouvre ? *", placeholder="Ex: Diane")
                    code_ouv = c2.text_input("Code agent *", placeholder="Ex: APG-001")
                    o_espece = c1.number_input("Espèces", 0, step=1000)
                    o_flooz = c2.number_input("Flooz", 0, step=1000)
                    o_tmoney = c1.number_input("TMoney", 0, step=1000)
                    o_mixx = c2.number_input("Mixx", 0, step=1000)
                    if st.form_submit_button("Valider Ouverture", width="stretch"):
                        if not user_ouv or not code_ouv:
                            st.error("Nom et Code agent obligatoires")
                        else:
                            try:
                                _total_ouv = o_espece + o_flooz + o_tmoney + o_mixx
                                today_data["ouverture"] = {"Espèces": o_espece, "Flooz": o_flooz, "TMoney": o_tmoney, "Mixx": o_mixx}
                                today_data["ouverture_par"] = user_ouv
                                today_data["ouverture_code"] = code_ouv
                                today_data["heure_ouverture"] = datetime.now().strftime("%H:%M:%S")
                                add_log_caisse(today_data, "OUVERTURE", user_ouv, _total_ouv)
                                all_data[today_str] = today_data
                                save_caisse(all_data)
                                st.session_state["msg_ouverture"] = f"Caisse ouverte par {user_ouv} ({code_ouv}) - {_total_ouv} F"
                                st.rerun()
                            except Exception as e:
                                st.error(f"Erreur ouverture : {e}")
    with tabs[1]:
        st.markdown("**Sortie**")
        with st.form("depense"):
            user_dep = st.text_input("Qui sort ? *", placeholder="Ex: Diane")
            code_dep = st.text_input("Code agent *", placeholder="Ex: APG-001")
            montant = st.number_input("Montant", 100, step=500)
            methode = st.selectbox("Méthode", METHODS_CAISSE)
            motif = st.selectbox("Motif", ["Retrait proprio", "Achat stock", "Crédit", "Loyer", "Transport", "Autre"])
            note = st.text_area("Justification *")
            if st.form_submit_button("Enregistrer Dépense", type="primary"):
                if not user_dep or not code_dep or not note:
                    st.error("Nom + Code agent + justification obligatoires")
                else:
                    today_data.setdefault("depenses", []).append({"heure": datetime.now().strftime("%H:%M:%S"), "qui" : user_dep, "code" : code_dep, "montant": montant, "methode": methode, "motif": motif, "note": note})
                    add_log_caisse(today_data, "DEPENSE", user_dep, montant, methode, f"{motif} - {note} - Code: {code_dep}")
                    all_data[today_str] = today_data
                    save_caisse(all_data)
                    st.rerun()
  # --- 📋 Dépenses du jour - Modifier / Annuler ---
        st.divider()
        st.markdown("**📋 Dépenses du jour - Corriger si erreur**")
        deps = today_data.get("depenses", [])
        if not deps:
            st.caption("Aucune dépense enregistrée aujourd'hui.")
        else:
            for idx, d in enumerate(deps):
                if d.get("annulee"):
                    st.caption(f"❌ ANNULÉE - {d.get('heure','')} | {d.get('qui','')} - Code {d.get('code','-')} | {d.get('montant',0):,} F - {d.get('motif','')} - {d.get('note','')}")
                    continue
                with st.expander(f"{d.get('heure','')} | {d.get('qui','')} - Code {d.get('code','-')} | {d.get('montant',0):,} F - {d.get('motif','')} - {d.get('methode','')}"):
                    st.caption(f"Justification : {d.get('note','')}")
                    with st.form(f"corriger_dep_{idx}"):
                        c1, c2 = st.columns(2)
                        code_corr_dep = c1.text_input("Code agent * pour confirmer", placeholder="Ex: APG-001", key=f"code_dep_{idx}")
                        new_montant = c1.number_input("Montant corrigé", 0, step=500, value=int(d.get("montant", 0)), key=f"mont_{idx}")
                        meth_list = METHODS_CAISSE if "METHODS_CAISSE" in locals() else ["Espèces", "Flooz", "TMoney", "Mixx"]
                        meth_idx = meth_list.index(d.get("methode", meth_list[0])) if d.get("methode") in meth_list else 0
                        new_methode = c2.selectbox("Méthode corrigée", meth_list, index=meth_idx, key=f"meth_{idx}")
                        new_note = c2.text_area("Justification corrigée", value=d.get("note", ""), key=f"note_{idx}")
                        b1, b2 = st.columns(2)
                        btn_mod_dep = b1.form_submit_button("✏️ Modifier", width="stretch")
                        btn_ann_dep = b2.form_submit_button("❌ Annuler Dépense", width="stretch")
                        if btn_mod_dep:
                            if not code_corr_dep:
                                st.error("Code agent obligatoire")
                            else:
                                ancien = int(d.get("montant", 0))
                                d["montant"] = new_montant
                                d["methode"] = new_methode
                                d["note"] = new_note
                                d["code"] = code_corr_dep
                                add_log_caisse(today_data, "MODIFICATION DEPENSE", d.get("qui",""), new_montant, new_methode, f"Code: {code_corr_dep} - Ancien: {ancien:,} -> Nouveau: {new_montant:,} - {d.get('motif','')}")
                                all_data[today_str] = today_data
                                save_caisse(all_data)
                                st.success("Dépense modifiée - tracée dans Journal PDG")
                                st.rerun()
                        if btn_ann_dep:
                            if not code_corr_dep:
                                st.error("Code agent obligatoire")
                            else:
                                d["annulee"] = True
                                add_log_caisse(today_data, "ANNULATION DEPENSE", d.get("qui",""), int(d.get("montant",0)), d.get("methode",""), f"Code: {code_corr_dep} - Dépense annulée - {d.get('motif','')} - {d.get('note','')}")
                                all_data[today_str] = today_data
                                save_caisse(all_data)
                                st.warning("Dépense annulée - gardée dans Journal PDG")
                                st.rerun()


        st.markdown("### Vente Manuelle - Credit")
        tab_vente, tab_credit, tab_rappel = st.tabs(["Nouvelle Vente", "Credits en cours", "Rappel Semaine"])
        with tab_vente:
            type_client = st.selectbox("Type de client", ["Agent Commercial", "Consommateur"], key="type_credit")
            nom_client = st.text_input("Nom du client *", placeholder="Ex: Kossi Mensah", key="nom_credit")
            tel_client = st.text_input("Telephone WhatsApp *", placeholder="Ex: 22890123456", key="tel_credit")
            # --- VENDEUR - SAISIE NOM + CODE + VERIFICATION ---
            agents_dispo = st.session_state.get("agents", [])
            if not agents_dispo:
                try:
                    agents_dispo = charger_agents_supabase()
                    st.session_state.agents = agents_dispo
                except:
                    agents_dispo = []
            st.markdown("**Vendeur - Agent (Saisie + Controle)**")
            col_nom_v, col_code_v = st.columns(2)
            with col_nom_v:
                nom_vendeur_saisi = st.text_input("Ton Nom Agent *", placeholder="Ex: Diane", key="nom_v_credit")
            with col_code_v:
                code_vendeur_saisi = st.text_input("Ton Code Agent *", placeholder="Ex: APG-001", key="code_v_credit")
            vendeur_v = ""
            vendeur_valide = False
            if nom_vendeur_saisi and code_vendeur_saisi:
                trouve = None
                for a in agents_dispo:
                    nom_bdd = str(a.get("Nom", "")).strip().lower()
                    code_bdd = str(a.get("Code", "")).strip().upper()
                    if nom_bdd == nom_vendeur_saisi.strip().lower() and code_bdd == code_vendeur_saisi.strip().upper():
                        trouve = a
                        break
                if trouve:
                    vendeur_v = f"{trouve['Nom']} ({trouve['Code']})"
                    vendeur_valide = True
                    st.success(f"✅ Agent verifie : {vendeur_v}")
                else:
                    st.error("❌ Nom ou Code incorrect. Tu ne peux pas utiliser le nom d'un autre agent.")
            else:
                st.info("Saisis ton Nom et ton Code Agent pour deverrouiller la vente.")

            if "numero_facture" not in st.session_state:
                st.session_state["numero_facture"] = f"APGIV-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            numero_facture = st.text_input("N Facture * (auto)", value=st.session_state["numero_facture"], disabled=True)
            date_vente = st.date_input("Date de vente", key="date_vente_credit")

            st.divider()
            st.markdown("**Produits - Prix modifiable**")
            produits_list = st.session_state.get("stock", [])
            noms_produits = [p.get("Produit", "") for p in produits_list if p.get("Produit")]
            # --- PRODUIT : SI PAS DE PRODUITS / SINON ---
            if not noms_produits:
                st.warning("Va d'abord sur Inventaire pour charger les produits, puis reviens ici.")
                prod_choisi = st.text_input("Nom du produit (manuel)", placeholder="Ex: Ango Power", key="prod_manuel_credit")
                prix_defaut = 0
            else:
                prod_choisi = st.selectbox("Produit", noms_produits, key="prod_credit")
                prix_defaut = 0
                for p in produits_list:
                    if p.get("Produit") == prod_choisi:
                        prix_defaut = int(p.get("Prix Unitaire", 0) or 0)

            # --- PRIX / QTE / PANIER : DEHORS DU IF / ELSE, ALIGNE AVEC "if not noms_produits" ---
            if "panier_vente" not in st.session_state:
                st.session_state.panier_vente = []
            c_prix, c_qte = st.columns([2, 1])
            with c_prix:
                prix_vente = st.number_input("Prix de vente FCFA (modifiable)", min_value=0, value=int(prix_defaut), key="prix_credit")
            with c_qte:
                qte = st.number_input("Qte", min_value=1, value=1, key="qte_credit")
            if st.button("Ajouter au panier", key="add_panier"):
                st.session_state.panier_vente.append({"produit_nom": prod_choisi, "prix_unitaire": prix_vente, "quantite": qte, "sous_total": prix_vente * qte})
                st.rerun()
            if st.session_state.panier_vente:
                st.dataframe(pd.DataFrame(st.session_state.panier_vente), width="stretch")
                if st.button("Vider panier", key="vider_panier"):
                    st.session_state.panier_vente = []
                    st.rerun()
                total = sum([x["sous_total"] for x in st.session_state.panier_vente])
                st.markdown(f"**TOTAL : {total} FCFA**")
                avance = st.number_input("Combien le client avance ? (Avance)", min_value=0, value=0, key="avance_credit")
                restant = total - avance
                st.markdown(f"**AVANCE: {avance} FCFA | RESTANT: {restant} FCFA**")
                if st.button("Valider Vente + Facture PDF", type="primary", key="valider_vente"):
                    numero_facture = f"APGIV-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
                    st.session_state["numero_facture"] = numero_facture

                    if not nom_client or not tel_client or not vendeur_v or not vendeur_valide:
                        st.error("Nom, Telephone et Vendeur obligatoires")
                    else:
                        statut = "Paye" if restant == 0 else ("Partiel" if avance > 0 else "Credit")
                        
                        vente_data = {"numero_facture": numero_facture, "date_vente": str(date_vente), "type_client": type_client, "nom_client": nom_client, "telephone_client": tel_client, "vendeur": vendeur_v, "total_fcfa": int(float(total)), "avance_fcfa": int(float(avance)), "restant_fcfa": int(float(restant)),"livraison_fcfa": 0, "zone": "", "statut": statut}
                        vente_pdf = {"numero_facture": numero_facture, "date_vente": str(date_vente), "nom_client": nom_client, "telephone_client": tel_client, "vendeur": vendeur_v, "total_fcfa": total, "avance_fcfa": avance, "restant_fcfa": restant, "statut": statut} 
                        try:
                            vente_created = supa_insert("ventes", vente_data)
                            # On recupere l'id uuid de la vente qu'on vient de creer
                            vente_id = None
                            if isinstance(vente_created, list) and len(vente_created) > 0:
                                vente_id = vente_created[0].get("id")
                            elif isinstance(vente_created, dict):
                                vente_id = vente_created.get("id")
                            if not vente_id:
                                st.error("❌ Vente NON sauvée dans Supabase. Regarde l'erreur rouge juste au-dessus, elle dit quelle colonne pose problème.")
                                st.stop()

                            if vente_id:
                                for it in st.session_state.panier_vente:
                                    qte_v = int(float(it.get("Qte", it.get("quantite", it.get("Quantite", it.get("Quantite", 1)))) or 1))
                                    prix_v = float(it.get("Prix", it.get("prix", it.get("prix_unitaire", it.get("prix_unitaire_fcfa", it.get("Prix_unitaire", 0))))) or 0)
                                    total_v = int(float(it.get("sous_total", it.get("SousTotal", prix_v * qte_v)) or (prix_v * qte_v)))
                                    try:
                                        supa_insert("ventes_items", {"vente_id": vente_id, "produit_nom": it.get("Produit", it.get("produit_nom", it.get("Nom", ""))), "prix_unitaire_fcfa": int(float(prix_v)), "quantite": int(float(qte_v)), "sous_total": int(float(total_v)), "lot" : it.get("Lot", it.get("lot", it.get("Lo_no", it.get("lot_no", "-")))) or "-"})
                                    except Exception as e:
                                        st.warning(f"Item non insere: {e}")
                            st.success(f"Vente {numero_facture} enregistree")
                            vente_pdf.setdefault("type_client", "Particulier")
                            vente_pdf.setdefault("telephone", "")
                            for _it in st.session_state.panier_vente:
                                _it.setdefault("prix_unitaire_fcfa", _it.get("prix_unitaire", 0))
                                _it.setdefault("produit_nom", _it.get("Produit", _it.get("produit", "")))
                                _it.setdefault("quantite", _it.get("Qte", _it.get("quantite", 1)))
                                _it.setdefault("sous_total", _it.get("Total", _it.get("sous_total", 0)))
                            pdf_bytes = generer_facture_pdf_apgiv(vente_pdf, st.session_state.panier_vente)
                            st.download_button("Telecharger Facture PDF", data=pdf_bytes, file_name=f"Facture_{numero_facture}.pdf", key="dl_facture")
                            msg = f"Bonjour {nom_client}, voici votre facture {numero_facture} - Total {total} FCFA, Avance {avance} FCFA, Restant {restant} FCFA. Merci APGIV."
                            wa_link = f"https://wa.me/{tel_client}?text={urllib.parse.quote(msg)}"
                            st.link_button("Envoyer Facture sur WhatsApp", wa_link)
                            import time
                            nouveau_numero = f"APGIV-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                            st.session_state["num_facture_credit"] = nouveau_numero
                            st.session_state.panier_vente = []
                        except Exception as e:
                            if "409" in str(e) or "Conflit" in str(e) or "duplicate" in str(e).lower():
                                st.warning("Ce numero de facture existe deja. Change le numero.")
                            else:
                                st.error(f"ERREUR REELLE : {e}")
                                st.code(str(e))
                st.divider()
            with tab_credit:
                st.subheader("💳 Ventes à crédit en cours - à solder")
                st.caption("Tant que Restant > 0, la facture reste ici. Dès que Restant = 0, elle quitte ce tableau et rejoint les Payées dans Historique.")
                try:
                    _rows_c = supa_get("ventes") or []
                    _credits = []
                    for _vc in _rows_c:
                        _total_c = float(_vc.get("total_fcfa", _vc.get("total", _vc.get("montant_total", 0))) or 0)
                        _avance_c = float(_vc.get("avance_fcfa", _vc.get("avance", _vc.get("montant_avance", 0))) or 0)
                        _restant_c = _vc.get("restant_fcfa", _vc.get("restant", _vc.get("montant_restant", None)))
                        if _restant_c is None:
                            _restant_c = _total_c - _avance_c
                        _restant_c = float(_restant_c or 0)
                        _type_c = str(_vc.get("type_client", "")).lower()
                        _statut_c = str(_vc.get("statut", "")).lower()
                        _est_credit_c = (_restant_c > 0) or ("credit" in _type_c) or ("crédit" in _type_c) or (_statut_c == "partiel") or (_statut_c == "credit") or (_statut_c == "crédit") or (_total_c > 0 and _avance_c < _total_c)
                        if _est_credit_c and _statut_c != "annulee" and _statut_c != "annulée":
                            _credits.append({"Code": _vc.get("numero_facture", ""), "Client": _vc.get("nom_client", ""), "Téléphone": _vc.get("telephone_client", _vc.get("telephone", "")), "Date": _vc.get("date_vente", ""), "Total": int(_total_c), "Avance": int(_avance_c), "Restant à payer": int(_restant_c), "id": _vc.get("id")})
                    if not _credits:
                        st.success("✅ Aucun crédit en cours. Toutes les factures sont soldées.")
                    else:
                        st.dataframe(_credits, width="stretch", hide_index=True)
                        st.write(f"**Total à récupérer : {sum(c['Restant à payer'] for c in _credits)} F CFA | {len(_credits)} crédit(s) en cours**")
                        for _cr in _credits:
                            c1, c2, c3 = st.columns([3, 1, 1])
                            with c1:
                                st.write(f"**{_cr['Client']}** - {_cr['Code']} - Reste : {_cr['Restant à payer']} F")
                            with c2:
                                _montant_enc = st.number_input("Encaisser", min_value=0, max_value=_cr['Restant à payer'], value=_cr['Restant à payer'], key=f"enc_{_cr['id']}")
                            with c3:
                                if st.button("💰 Solder / Encaisser", key=f"solder_{_cr['id']}"):
                                    _nouvelle_avance = _cr['Avance'] + int(_montant_enc)
                                    _nouveau_restant = _cr['Total'] - _nouvelle_avance
                                    if _nouveau_restant < 0:
                                        _nouveau_restant = 0
                                        _nouvelle_avance = _cr['Total']
                                    try:
                                        _nouveau_statut = "Payee" if _nouveau_restant == 0 else "Partiel"
                                        supa_update("ventes", "id", _cr['id'], {"avance_fcfa": _nouvelle_avance, "restant_fcfa": _nouveau_restant, "statut": _nouveau_statut})
                                    except Exception as _e2:
                                        st.error(f"Erreur mise à jour : {_e2}")
                                    if _nouveau_restant == 0:
                                        st.success(f"✅ {_cr['Client']} soldé ! La facture {_cr['Code']} rejoint les Payées.")
                                    else:
                                        st.success(f"✅ {int(_montant_enc)} F encaissé. Il reste {_nouveau_restant} F pour {_cr['Client']}.")
                                    st.rerun()
                except Exception as _e:
                    st.warning(f"Impossible de charger les crédits : {_e}")
                # --- ✏️ Corriger UN crédit - Choisir dans la liste ---
                st.divider()
                st.markdown("**✏️ Corriger / ❌ Annuler un crédit**")
                try:
                    rows_c2 = supa_get("ventes")
                    _credits2 = [r for r in rows_c2 if (r.get("statut") or "") not in ("Payee", "annulee", "annulé") and float(r.get("restant_fcfa", 0) or 0) > 0]
                    if not _credits2:
                        st.caption("Aucun crédit à corriger.")
                    else:
                        _choix = {f"{r.get('client_nom','?')} - {r.get('numero_facture','?')} - Reste {float(r.get('restant_fcfa',0) or 0):,.0f} F": r for r in _credits2}
                        _label_choisi = st.selectbox("Choisir le crédit à corriger *", list(_choix.keys()))
                        _cr2 = _choix[_label_choisi]
                        st.caption(f"Client : {_cr2.get('client_nom')} | Total : {float(_cr2.get('total_fcfa',0) or 0):,.0f} | Avance : {float(_cr2.get('avance_fcfa',0) or 0):,.0f} | Restant : {float(_cr2.get('restant_fcfa',0) or 0):,.0f}")
                        with st.form("corriger_credit_unique"):
                            qui_corr_cr2 = st.text_input("Qui corrige ? *", placeholder="Ex: Diane")
                            code_corr_cr2 = st.text_input("Code agent * pour confirmer", placeholder="Ex: APG-001")
                            new_avance_cr2 = st.number_input("Avance corrigée", min_value=0, value=int(float(_cr2.get('avance_fcfa',0) or 0)), step=500)
                            new_total_cr2 = st.number_input("Total corrigé", min_value=0, value=int(float(_cr2.get('total_fcfa',0) or 0)), step=500)
                            b_mod2, b_ann2 = st.columns(2)
                            btn_mod2 = b_mod2.form_submit_button("✏️ Modifier Crédit", width="stretch")
                            btn_ann2 = b_ann2.form_submit_button("❌ Annuler Vente", width="stretch")
                            if btn_mod2:
                                if not qui_corr_cr2 or not code_corr_cr2:
                                    st.error("Nom + Code agent obligatoires")
                                else:
                                    new_restant2 = max(0, int(new_total_cr2) - int(new_avance_cr2))
                                    new_statut2 = "Payee" if new_restant2 == 0 else "Partiel"
                                    supa_update("ventes", "id", _cr2['id'], {"avance_fcfa": int(new_avance_cr2), "restant_fcfa": int(new_restant2), "total_fcfa": int(new_total_cr2), "statut": new_statut2})
                                    st.success(f"Crédit modifié par {qui_corr_cr2} - Code {code_corr_cr2} - Nouveau Restant : {new_restant2:,} F")
                                    st.rerun()
                            if btn_ann2:
                                if not qui_corr_cr2 or not code_corr_cr2:
                                    st.error("Nom + Code agent obligatoires")
                                else:
                                    supa_update("ventes", "id", _cr2['id'], {"statut": "annulee", "restant_fcfa": 0})
                                    st.warning(f"Vente {_cr2.get('numero_facture')} annulée par {qui_corr_cr2} - Code {code_corr_cr2}")
                                    st.rerun()
                except Exception as _e2:
                    st.warning(f"Impossible de charger correction crédits : {_e2}")             
                                
            with tab_rappel:
                st.markdown("**Rappel Hebdomadaire - 1 fois par semaine (Lundi)**")
                st.markdown("Ne pas envoyer plus d'1 fois par semaine pour ne pas harceler.")
                nom_r = st.text_input("Nom client pour rappel", key="rappel_nom")
                rest_r = st.number_input("Restant du client", min_value=0, value=0, key="rappel_rest")
                num_r = st.text_input("N Facture pour rappel", key="rappel_num")
                tel_r = st.text_input("Telephone WhatsApp du client", placeholder="228...", key="rappel_tel")
                if st.button("Generer Message Rappel WhatsApp", key="btn_rappel"):
                    msg_r = f"Bonjour {nom_r}, c'est APGIV. Petit rappel : il vous reste {rest_r} FCFA a regler pour votre facture {num_r}. Merci de passer regler cette semaine. Service Client : 90 98 11 91 / 99 12 88 18. 🙏"
                    wa_r = f"https://wa.me/{tel_r}?text={urllib.parse.quote(msg_r)}"
                    st.code(msg_r)
                    st.link_button("Envoyer Rappel sur WhatsApp", wa_r)

    with tabs[2]:
            st.subheader("🔁 Transfert")
            st.caption("Interne = entre mes caisses, TOTAL ne change pas. Externe = l'argent sort, TOTAL diminue.")

            type_transfert = st.selectbox(
                "Type de transfert :",
                ["Interne - Entre mes caisses", "Externe - L'argent sort"],
                key="type_transfert"
            )
            is_externe = type_transfert.startswith("Externe")

            with st.form("transfert"):
                c1, c2 = st.columns(2)
                with c1:
                    user_t = st.text_input("Nom de l'agent qui transfère *", placeholder="Ex: Diane")
                    code_t = st.text_input("Code agent *", placeholder="Ex: APG-001")
                with c2:
                    numero_t = st.text_input("Numéro qui fait le transfert *", placeholder="Ex: 90 00 00 00")
                    mont_t = st.number_input("Montant *", min_value=100, step=100)

                c3, c4 = st.columns(2)
                with c3:
                    de = st.selectbox("De (caisse qui donne) *", METHODS_CAISSE)
                with c4:
                    if not is_externe:
                        vers = st.selectbox("Vers (caisse qui reçoit) *", [m for m in METHODS_CAISSE if m != de])
                        beneficiaire_t = ""
                        motif_t = "Transfert interne"
                    else:
                        vers = st.selectbox("Vers *", ["Société", "Hors société"])
                        beneficiaire_t = st.text_input("Nom du bénéficiaire *", placeholder="Ex: Société APGIV / Fournisseur")
                        motif_t = st.selectbox("Motif *", ["Paiement", "Solder crédit", "Autre"])

                if st.form_submit_button("✅ Transférer"):
                    if not user_t or not code_t or not numero_t or (is_externe and not beneficiaire_t):
                        st.error("Remplis Nom, Code, Numéro et Bénéficiaire.")
                    elif not is_externe and de == vers:
                        st.error("De et Vers doivent être différents.")
                    else:
                        now = datetime.now()
                        today_data["transferts"].append({
                            "date": now.strftime("%d/%m/%Y"),
                            "heure": now.strftime("%H:%M:%S"),
                            "type": "Interne" if not is_externe else "Externe",
                            "qui": user_t,
                            "code": code_t,
                            "numero": numero_t,
                            "de": de,
                            "vers": vers,
                            "beneficiaire": beneficiaire_t,
                            "motif": motif_t,
                            "montant": mont_t,
                        })
                        add_log_caisse(today_data, "TRANSFERT", user_t, mont_t, f"{de}->{vers} ({motif_t})", "")
                        all_data[today_str] = today_data
                        save_caisse(all_data)
                        st.success(f"{mont_t:,}F {de} -> {vers} ({motif_t})")
                        st.rerun()
            # --- 🔄 Transferts du jour - Modifier / Annuler en cas d'erreur ---
            st.divider()
            st.markdown("**🔄 Transferts du jour - Corriger si erreur**")
            trs = today_data.get("transferts", [])
            if not trs:
                st.caption("Aucun transfert aujourd'hui.")
            else:
                for idx_t, t in enumerate(trs):
                    if t.get("annule"):
                        st.caption(f"❌ ANNULÉ - {t.get('heure','')} | {t.get('qui','')} - Code {t.get('code','-')} | {t.get('montant',0):,} F - {t.get('de','')} -> {t.get('vers','')} - {t.get('motif','')}")
                        continue
                    with st.expander(f"{t.get('heure','')} | {t.get('qui','')} - Code {t.get('code','-')} | {t.get('montant',0):,} F - {t.get('de','')} -> {t.get('vers','')} - {t.get('motif','')}"):
                        st.caption(f"Type : {t.get('type','')} | Numéro : {t.get('numero','')} | Bénéficiaire : {t.get('beneficiaire','')}")
                        with st.form(f"corriger_tr_{idx_t}"):
                            c1, c2 = st.columns(2)
                            code_corr_tr = c1.text_input("Code agent * pour confirmer", placeholder="Ex: APG-001", key=f"code_tr_{idx_t}")
                            new_mont_tr = c1.number_input("Montant corrigé", 100, step=100, value=int(t.get("montant", 0)), key=f"mont_tr_{idx_t}")
                            new_motif_tr = c2.text_input("Motif corrigé", value=t.get("motif", ""), key=f"motif_tr_{idx_t}")
                            b1, b2 = st.columns(2)
                            btn_mod_tr = b1.form_submit_button("✏️ Modifier", width="stretch")
                            btn_ann_tr = b2.form_submit_button("❌ Annuler Transfert", width="stretch")
                            if btn_mod_tr:
                                if not code_corr_tr:
                                    st.error("Code agent obligatoire")
                                else:
                                    ancien_tr = int(t.get("montant", 0))
                                    t["montant"] = new_mont_tr
                                    t["motif"] = new_motif_tr
                                    t["code"] = code_corr_tr
                                    add_log_caisse(today_data, "MODIFICATION TRANSFERT", t.get("qui",""), new_mont_tr, f"{t.get('de','')}->{t.get('vers','')}", f"Code: {code_corr_tr} - Ancien: {ancien_tr:,} -> Nouveau: {new_mont_tr:,} - {t.get('motif','')}")
                                    all_data[today_str] = today_data
                                    save_caisse(all_data)
                                    st.success("Transfert modifié - tracé dans Journal PDG")
                                    st.rerun()
                            if btn_ann_tr:
                                if not code_corr_tr:
                                    st.error("Code agent obligatoire")
                                else:
                                    t["annule"] = True
                                    add_log_caisse(today_data, "ANNULATION TRANSFERT", t.get("qui",""), int(t.get("montant",0)), f"{t.get('de','')}->{t.get('vers','')}", f"Code: {code_corr_tr} - Transfert annulé - {t.get('motif','')} - Bénéficiaire: {t.get('beneficiaire','')}")
                                    all_data[today_str] = today_data
                                    save_caisse(all_data)
                                    st.warning("Transfert annulé - gardé dans Journal PDG")
                                    st.rerun()

            
            st.divider()
            st.subheader("📋 Transferts effectués aujourd'hui")
            if today_data.get("transferts"):
                import pandas as pd
                df_t = pd.DataFrame(today_data["transferts"])
                # Compat anciens transferts sans nouveaux champs
                for col in ["date","heure","type","qui","code","numero","de","vers","beneficiaire","motif","montant"]:
                    if col not in df_t.columns:
                        df_t[col] = ""
                df_t = df_t[["date","heure","type","qui","code","numero","de","vers","beneficiaire","motif","montant"]]
                df_t.columns = ["Date","Heure","Type","Qui","Code","Numéro","De","Vers","Bénéficiaire","Motif","Montant"]
                st.dataframe(df_t, width="stretch", hide_index=True)
                st.caption(f"Total transféré aujourd'hui : {sum([t.get('montant',0) for t in today_data['transferts']]):,} F")
            else:
                st.info("Aucun transfert aujourd'hui.")


    with tabs[3]:
        if today_data["cloture"]:
            st.success(f"Clôturé à {today_data['heure_cloture']} par {today_data['cloture_par']}")
            _ec = today_data.get("ecarts", {}) or {}
            _e1, _e2, _e3, _e4 = st.columns(4)
            _e1.metric("💵 Écart Espèces", f"{int(_ec.get('Espèces', 0)):,} F")
            _e2.metric("📱 Écart Flooz", f"{int(_ec.get('Flooz', 0)):,} F")
            _e3.metric("📱 Écart TMoney", f"{int(_ec.get('TMoney', 0)):,} F")
            _e4.metric("📱 Écart Mixx", f"{int(_ec.get('Mixx', 0)):,} F")
            st.caption(f"Total écarts : {int(sum(_ec.get(k, 0) for k in ['Espèces','Flooz','TMoney','Mixx'])):,} F")

    
    with tabs[3]:
            st.subheader("Clôture")
            # --- SI DEJA CLOTUREE : ON MONTRE QUE REOUVRIR ---
            if today_data.get("cloture"):
                st.warning(f"Caisse déja Clôturée par {today_data.get('cloture_par', '')} a {today_data.get('heure_cloture', '')}")
                st.caption("Erreur de comptage ? Rouvre, corrige, puis re-Clôture.")
                user_re = st.text_input("Qui rouvre ? *", placeholder="Diane", key="qui_reouvre_clot2")
                code_re = st.text_input("Code agent *", placeholder="APG-001", key="code_reouvre_clot2")
                if st.button("Rouvrir la Caisse", width="stretch", key="btn_reouvrir_clot2"):
                    if not user_re.strip():
                        st.error("Nom obligatoire")
                    elif not code_re.strip():
                        st.error("Code agent obligatoire")
                    else:
                        today_data["cloture"] = False
                        today_data["heure_cloture"] = ""
                        today_data["cloture_par"] = ""
                        today_data["comptage_reel"] = {}
                        today_data["ecarts"] = {}
                        add_log_caisse(today_data, "ROUVERTURE", user_re, 0)
                        all_data[today_str] = today_data
                        save_caisse(all_data)
                        st.success(f"Caisse reouverte par {user_re} - Tu peux corriger et re-cloturer")
                        st.rerun()
            # --- SINON : ON MONTRE QUE CLOTURER ---
            else:
                with st.form("cloture_form"):
                    user_clot = st.text_input("Qui clôture ? *", placeholder="Diane")
                    code_vendeur = st.text_input("Code agent *", placeholder="APG-001")
                    c1, c2 = st.columns(2)
                    reel_espece = c1.number_input("Réel Espèces", 0, step=500)
                    reel_flooz = c2.number_input("Réel Flooz", 0, step=500)
                    reel_tmoney = c1.number_input("Réel TMoney", 0, step=500)
                    reel_mixx = c2.number_input("Réel Mixx", 0, step=500)
                    if st.form_submit_button("Clôturer", width="stretch"):
                        if not user_clot.strip():
                            st.error("Nom obligatoire")
                        elif not code_vendeur.strip():
                            st.error("Code agent obligatoire")
                        else:
                            comptage = {"Espèces": reel_espece, "Flooz": reel_flooz, "TMoney": reel_tmoney, "Mixx": reel_mixx}
                            ecarts = {m: comptage[m] - soldes_theoriques[m] for m in METHODS_CAISSE}
                            today_data["comptage_reel"] = comptage
                            today_data["ecarts"] = ecarts
                            today_data["cloture"] = True
                            today_data["heure_cloture"] = datetime.now().strftime("%H:%M:%S")
                            today_data["cloture_par"] = user_clot
                            add_log_caisse(today_data, "CLOTURE", user_clot, sum(comptage.values()))
                            all_data[today_str] = today_data
                            save_caisse(all_data)
                            if any(v != 0 for v in ecarts.values()):
                                st.error(f"ÉCARTS: {ecarts}")
                            else:
                                st.success("Caisse équilibrée")
                            st.success(f"Caisse clôturée par {user_clot}")
                            st.balloons()
                            st.rerun()

    with tabs[4]:
        if True:
            dates = sorted(all_data.keys(), reverse=True)
            sel_date = st.selectbox("Date", dates, index=0) if dates else today_str
            d = all_data.get(sel_date, today_data)
            # FIX KeyError : on ne suppose plus que les clés existent
            _ventes_auto = d.get('ventes_auto') or {}
            if isinstance(_ventes_auto, dict):
                _total_auto = sum(float(v or 0) for v in _ventes_auto.values())
            else:
                _total_auto = float(_ventes_auto or 0)
            _manuelles = d.get('ventes_manuelles') or []
            _total_man = sum(float(v.get('montant') or v.get('Total') or v.get('total_fcfa') or 0) if isinstance(v, dict) else float(v or 0) for v in _manuelles)
            _depenses = d.get('depenses') or []
            _total_dep = sum(float(x.get('montant') or 0) if isinstance(x, dict) else float(x or 0) for x in _depenses)
            k1, k2, k3 = st.columns(3)
            # FIX : on définit AVANT d'utiliser, sinon NameError
            _ventes_auto = d.get('ventes_auto') or {}
            if isinstance(_ventes_auto, dict):
                _total_auto = sum(float(v or 0) for v in _ventes_auto.values())
            else:
                _total_auto = float(_ventes_auto or 0)
            _manuelles = d.get('ventes_manuelles') or []
            _total_man = sum(float(v.get('montant') or v.get('Total') or v.get('total_fcfa') or 0) if isinstance(v, dict) else float(v or 0) for v in _manuelles)
            _depenses = d.get('depenses') or []
            _total_dep = sum(float(x.get('montant') or 0) if isinstance(x, dict) else float(x or 0) for x in _depenses)
            k1.metric("Ventes", f"{_total_auto + _total_man:,.0f} F")
            k2.metric("Dépenses", f"{_total_dep:,.0f} F")
            k3.metric("Opérations", len(d.get('logs', [])))
            
            st.subheader("📄 Dépenses - Liste Continue")
            _choix_dep = st.selectbox("Période Dépenses", ["Journalière - Ce jour", "Mensuelle - Ce mois", "Annuelle - Cette année"], key="pdf_dep_periode_ops2")
            import datetime as _dt
            _today = _dt.date.today()
            _liste_dep = []
            for _dt_str in dates:
                try:
                    _d = _dt.date.fromisoformat(str(_dt_str)[:10])
                except Exception:
                    continue
                if "Journalière" in _choix_dep and str(_dt_str)[:10] != str(sel_date)[:10]:
                    continue
                if "Mensuelle" in _choix_dep and (_d.year != _today.year or _d.month != _today.month):
                    continue
                if "Annuelle" in _choix_dep and _d.year != _today.year:
                    continue
                _dd = all_data.get(_dt_str, {})
                for _dep in _dd.get("depenses", []):
                    _liste_dep.append({"Date": str(_dt_str)[:10], "Motif": _dep.get("motif", _dep.get("libelle", _dep.get("description", ""))), "Categorie": _dep.get("categorie", _dep.get("type", "-")), "Montant": _dep.get("montant", 0)})
            _liste_dep = sorted(_liste_dep, key=lambda x: str(x.get("Date", "")))
            if not _liste_dep:
                st.warning(f"Aucune dépense pour : {_choix_dep} - {len(_liste_dep)} ligne(s)")
            else:
                st.dataframe(_liste_dep, width="stretch")
                st.success(f"Total : {sum(float(x.get('Montant', 0) or 0) for x in _liste_dep):,.0f} F CFA - {len(_liste_dep)} dépense(s)")
                _pdf_dep = generer_pdf_depenses(_liste_dep, titre_periode="LISTE DES DEPENSES", periode_texte=_choix_dep)
                if _pdf_dep:
                    st.download_button("⬇️ Télécharger le PDF Dépenses", data=_pdf_dep, file_name=f"Depenses_APGIV_{_today}_{_choix_dep}.pdf", mime="application/pdf", key="dl_pdf_dep_ops2")



            if d.get('logs'):
                st.dataframe(pd.DataFrame(d['logs']), width="stretch")
            hist = []
            for dt in dates[:7]:
                dd = all_data[dt]
            _va2 = dd.get("ventes_auto") or {}
            _v_auto2 = sum(float(v or 0) for v in _va2.values()) if isinstance(_va2, dict) else float(_va2 or 0)
            _vm2 = dd.get("ventes_manuelles") or []
            _v_man2 = sum(float(v.get("montant") or v.get("Total") or v.get("total_fcfa") or 0) if isinstance(v, dict) else float(v or 0) for v in _vm2)
            _dep2 = dd.get("depenses") or []
            _d_dep2 = sum(float(x.get("montant") or 0) if isinstance(x, dict) else float(x or 0) for x in _dep2)
            hist.append({"Date": dt, "Ventes": _v_auto2 + _v_man2, "Dépenses": _d_dep2})
            pin_view = False
            if hist:
                st.dataframe(pd.DataFrame(hist), width="stretch")
            else:
                pin_view = False
                if pin_view:
                    st.error("PIN incorrect")
            st.info("PIN PDG actuel — même que Compta Privée")
    with tabs[5]:
        if True:
            rc1, rc2, rc3 = st.columns(3)
            with rc1:
                type_rapport = st.selectbox("Type de rapport *", ["Journalier", "Mensuel", "Annuel"], key="type_rapport")
            with rc2:
                ref_date_rapport = st.date_input("Date de référence *", value=date.today(), key="ref_date_rapport")
            with rc3:
                nom_agent_rapport = st.text_input("Nom de l'agent *", placeholder="Ex: Diane", key="nom_agent_rapport")
                code_agent_rapport = st.text_input("Code agent *", placeholder="Ex: APG-001", key="code_agent_rapport")
                auteur_rapport = f"{nom_agent_rapport} - {code_agent_rapport}"
            tel_PDG_input = st.text_input("Numéro WhatsApp du PDG *", value=st.session_state.get("tel_PDG", ""), placeholder="90 12 34 56", key="tel_PDG_input")
            if tel_PDG_input:
                st.session_state.tel_PDG = tel_PDG_input
            stats_rapport = calculer_stats_periode(all_data, type_rapport, ref_date_rapport)
            k1, k2, k3, = st.columns(3)
            with k1:
                st.metric("Ventes totales", f"{stats_rapport['total_ventes']:,} F")
            with k2:
                st.metric("Dépenses", f"{stats_rapport['total_depenses']:,} F")
            with k3:
                st.metric("Solde théorique", f"{stats_rapport['solde_theorique']:,} F")
            st.caption(f"Période : {stats_rapport['libelle']} | Jours avec activité : {stats_rapport['nb_jours']} | Jours clôturés : {stats_rapport['nb_clotures']} | Opérations : {len(stats_rapport['ops'])}")
            if stats_rapport['lignes_jours']:
                st.dataframe(pd.DataFrame(stats_rapport['lignes_jours']), width="stretch", hide_index=True)
            else:
                st.info("Aucune activité enregistrée pour cette période dans la Caisse.")
            if st.button("📄 Générer le Rapport PDF PDG", type="primary", width="stretch", key="btn_gen_rapport"):
                chemin_pdf = generer_rapport_pdf_caisse(type_rapport, ref_date_rapport, stats_rapport, auteur_rapport)
                if chemin_pdf:
                    st.session_state["dernier_rapport_pdf"] = chemin_pdf
                    st.session_state["dernier_stats_rapport"] = stats_rapport
                    st.session_state["dernier_type_rapport"] = type_rapport
                    st.success("Rapport PDF généré ! Télécharge-le ci-dessous, puis envoie-le sur WhatsApp.")
                else:
                    st.error("Installe fpdf2 : pip install fpdf2")
            if st.session_state.get("dernier_rapport_pdf") and os.path.exists(st.session_state["dernier_rapport_pdf"]):
                s_rap = st.session_state.get("dernier_stats_rapport", stats_rapport)
                t_rap = st.session_state.get("dernier_type_rapport", type_rapport)
                nom_fichier = f"Rapport_{t_rap}_{s_rap['libelle'].replace('/','-')}_APGIV.pdf"
                with open(st.session_state["dernier_rapport_pdf"], "rb") as f:
                    st.download_button("📥 Télécharger le Rapport PDF PDG", data=f, file_name=nom_fichier, mime="application/pdf", width="stretch")
                msg_wa = f"Bonjour PDG - Rapport {t_rap} APGIV - Comptabilite Centrale - Periode : {s_rap['libelle']} - Ventes : {s_rap['total_ventes']:,} F - Depenses : {s_rap['total_depenses']:,} F - Solde theorique : {s_rap['solde_theorique']:,} F - Benefice estime 42% : {s_rap['benefice_estime']:,} F - Jours actifs : {s_rap['nb_jours']} - Jours clotures : {s_rap['nb_clotures']} - PDF complet en piece jointe. L'Excellence au Naturel - APGIV"
                st.text_area("Message WhatsApp prêt à copier", value=msg_wa, height=110, key="msg_wa_rapport")
                tel_p = nettoyer_numero_tel(st.session_state.get("tel_PDG", ""))
                if tel_p:
                    wa_rap = f"https://wa.me/{tel_p}?text={urllib.parse.quote(msg_wa)}"
                    st.link_button(f"📱 Ouvrir WhatsApp du PDG ({st.session_state.get('tel_PDG','')}) + coller le message", wa_rap, width="stretch")
                else:
                    st.warning("Entre le numéro WhatsApp du PDG ci-dessus pour activer le bouton WhatsApp.")

elif menu == "Compta Privee":
    st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:900; font-size:15px; letter-spacing:0.6px">COMPTA PRIVEE - BILAN - RAPPORT</div></div>', unsafe_allow_html=True)
    if not st.session_state.auth_compta:
        st.markdown(f"<div style='background:white; border:2px solid {VERT}; border-radius:14px; padding:20px; text-align:center'><p style='font-weight:800; color:{VERT_FONCE}'>🔒 ACCES RESERVE PDG</p><p style='font-size:12px; color:#667085'>Entrez le PIN PDG pour acceder au Bilan complet</p></div>", unsafe_allow_html=True)
        st.write("")
        pin_input = st.text_input("Code PDG / Code Urgence", type="password", key="pin_compta")
        nom_urg_compta = st.text_input("Si PDG absent - Ton nom d'agent :", key="nom_urg_compta", placeholder="Ex: Diane - Laisser vide si c'est le PDG")
        col_p1, col_p2 = st.columns([2,1])
        with col_p1:
            if st.button("🔓 Deverrouiller Compta Privee", type="primary", width="stretch"):
                est_pin_compta = hashlib.sha256(pin_input.encode()).hexdigest() == hashlib.sha256(st.session_state.pin.encode()).hexdigest()
                est_urgence_compta = (pin_input == st.session_state.get("CODE_URGENCE_PDG", "") and pin_input != "" and nom_urg_compta.strip() != "")
                if est_pin_compta or est_urgence_compta:
                    st.session_state.auth_compta = True
                    if est_urgence_compta:
                        st.session_state["nom_urgence_actif"] = f"🚨 {nom_urg_compta.strip()} (URGENCE - PDG absent)"
                    st.rerun()
                else:
                    st.error("PIN incorrect - Acces refuse")


    else:
        total_ca = sum(v["Total"] for v in st.session_state.ventes) if st.session_state.ventes else 0
        valeur_stock = sum(s.get("Prix Unitaire", s.get("Prix", 0))*s.get("Stock", 0) for s in st.session_state.stock)
        benefice = int(total_ca*0.42)
        c1,c2,c3 = st.columns(3, gap="medium")
        with c1:
            st.markdown(f"<div style='background:white; border-left:6px solid {VERT}; border-radius:14px; padding:16px; box-shadow:0 4px 12px rgba(0,0,0,0.08)'><p style='margin:0; font-size:11px; font-weight:700; color:#667085'>CA TOTAL</p><p style='margin:4px 0 0 0; font-size:26px; font-weight:900; color:{VERT_FONCE}'>{total_ca} F</p><p style='margin:4px 0 0 0; font-size:11px; color:{OR}'>● Cumul ventes</p></div>", unsafe_allow_html=True)
        with c2:
            st.markdown(f"<div style='background:white; border-left:6px solid #F97316; border-radius:14px; padding:16px; box-shadow:0 4px 12px rgba(0,0,0,0.08)'><p style='margin:0; font-size:11px; font-weight:700; color:#667085'>VALEUR STOCK</p><p style='margin:4px 0 0 0; font-size:26px; font-weight:900; color:{VERT_FONCE}'>{valeur_stock} F</p><p style='margin:4px 0 0 0; font-size:11px; color:#F97316'>● Inventaire auto</p></div>", unsafe_allow_html=True)
        with c3:
            st.markdown(f"<div style='background:white; border-left:6px solid {OR}; border-radius:14px; padding:16px; box-shadow:0 4px 12px rgba(0,0,0,0.08)'><p style='margin:0; font-size:11px; font-weight:7<PASSWORD>; color:#667<PASSWORD>'>BENEFICE (42%)</p><p style='margin:4px <PASSWORD>; font-size:26px; font-weight:9<PASSWORD>; color:{VERT_FONCE}'>{benefice} F</p><p style='margin:4px <PASSWORD>; font-size:11px; color:{OR}'>● Marge nette</p></div>", unsafe_allow_html=True)
        st.write("")
        if st.session_state.ventes:
            df_v = pd.DataFrame(st.session_state.ventes)
            st.markdown(f'<div class="section-header" style="margin-top:10px"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800; font-size:13px">📊 BILAN DES VENTES PAR PRODUIT</div></div>', unsafe_allow_html=True)
            b1,b2 = st.columns([2,1], gap="large")
            with b1:
                bilan_produit = df_v.groupby("Produit")[["Qte","Total"]].sum().sort_values("Total", ascending=False)
                bilan_produit.columns = ["Quantite Vendue","CA Produit"]
                st.bar_chart(bilan_produit["CA Produit"], width='stretch')
            with b2:
                st.dataframe(bilan_produit, width='stretch')
            st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800; font-size:13px">👤 BILAN PAR AGENT VENDEUR</div></div>', unsafe_allow_html=True)
            a1,a2 = st.columns([2,1], gap="large")
            with a1:
                bilan_agent = df_v.groupby("Agent")[["Qte","Total"]].sum().sort_values("Total", ascending=False)
                bilan_agent.columns = ["Qte Vendue","CA Agent"]
                bilan_agent["Commission 10%"] = (bilan_agent["CA Agent"]*0.10).astype(int)
                st.bar_chart(bilan_agent["CA Agent"], width='stretch')
            with a2:
                st.dataframe(bilan_agent, width='stretch')
            st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800; font-size:13px">📦 INVENTAIRE AUTO - STOCK RESTANT + VALEUR</div></div>', unsafe_allow_html=True)
            df_inv = df_stock.copy()
            prix_col_inv = "Prix Unitaire" if "Prix Unitaire" in df_inv.columns else "Prix" if "Prix" in df_inv.columns else None
            df_inv["Valeur Stock"] = df_inv[prix_col_inv]*df_inv["Stock"] if prix_col_inv else 0
            df_inv["Statut"] = df_inv["Stock"].apply(lambda x: "🔴 ALERTE" if x<20 else "🟢 OK")
            st.dataframe(df_inv[["Produit","Stock","Lot","Peremption","Valeur Stock","Statut"]], width='stretch', hide_index=True)
            st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white; font-weight:800; font-size:13px">📝 RAPPORT AUTO JOURNALIER - {datetime.now().strftime("%d/%m/%Y")}</div></div>', unsafe_allow_html=True)
            today = datetime.now().strftime("%d/%m/%Y")
            ventes_jour = [v for v in st.session_state.ventes if today in v["Date"]]
            ca_jour = sum(v["Total"] for v in ventes_jour)
            st.markdown(f"""
            <div style='background:white; border:2px solid {VERT}; border-radius:14px; padding:18px'>
                <p style='margin:0; font-weight:900; color:{VERT_FONCE}'>Rapport du {today}</p>
                <p style='margin:6px 0 0 0; font-size:13px'>• Nombre de ventes aujourd'hui : <b>{len(ventes_jour)}</b><br>
                - Chiffre d'affaires du jour : <b>{ca_jour} F CFA</b><br>
                - Benefice jour (42%) : <b>{int(ca_jour*0.42)} F</b><br>
                - Produits les plus vendus : <b>{', '.join(bilan_produit.index[:2]) if len(bilan_produit)>0 else 'Aucun'}</b><br>
                - Top vendeur du jour : <b>{bilan_agent.index[0] if len(bilan_agent)>0 else 'Aucun'}</b><br>
                - Stock critique (&lt;20) : <b>{len([s for s in st.session_state.stock if s.get("Stock", 0)<20])} lots</b></p>
            </div>
            """, unsafe_allow_html=True)
            st.write("")
            st.dataframe(pd.DataFrame(ventes_jour) if ventes_jour else pd.DataFrame([{"Info":"Aucune vente aujourd'hui"}]), width='stretch', hide_index=True)
            if ventes_jour:
                csv = pd.DataFrame(ventes_jour).to_csv(index=False).encode('utf-8')
                st.download_button("📥 Télécharger Rapport Journalier CSV", data=csv, file_name=f"Rapport_{today.replace('/','-')}.csv", mime="text/csv", width='stretch')
        else:
            st.info("Aucune vente encore - Bilan vide")
            # ===== 📜 JOURNAL COMPLET - ARCHIVAGE PDG - Ouverture -> Fermeture =====
    st.divider()
    st.markdown(f'<div class="section-header"><div class="section-header-gold-bar"></div><div style="color:white;">📜 JOURNAL COMPLET - ARCHIVAGE PDG - Rien n\'échappe</div></div>', unsafe_allow_html=True)
    st.caption("Toutes les activités de la caisse, de l'Ouverture à la Fermeture. Qui fait quoi, quand, combien, par quelle caisse.")

    # Choix du jour à consulter
    all_caisse = load_caisse()
    dates_dispo = sorted(all_caisse.keys(), reverse=True)
    # Ajoute aujourd'hui même s'il n'y a pas encore de caisse
    import datetime as _dt
    _today_str = _dt.date.today().isoformat()
    if _today_str not in dates_dispo:
        dates_dispo = [_today_str] + dates_dispo
        if not dates_dispo:
            st.info("Aucun journal pour le moment.")
    else:
        date_choisie_journal = st.selectbox("Choisir le jour à consulter :", dates_dispo, key="journal_date_pdg")
        data_jour = all_caisse.get(date_choisie_journal, {})
        logs_jour = data_jour.get("logs", [])

        # --- On reconstruit aussi ce qui n'est pas dans logs, pour que rien n'échappe ---
        journal = []
        # Ouverture
        if data_jour.get("ouverture"):
            journal.append({"Heure": "08:00:00", "Qui": "-", "Action": "OUVERTURE", "Détail": str(data_jour.get("ouverture")), "Montant": sum(data_jour.get("ouverture", {}).values()), "Caisse": "Toutes"})
        # Logs = Ventes, Dépenses, Transferts, Fermeture... déjà enregistrés
        for l in logs_jour:
            journal.append({
                "Heure": l.get("heure", ""),
                "Qui": l.get("user", ""),
                "Action": l.get("action", ""),
                "Détail": l.get("note", "") or l.get("methode", ""),
                "Montant": float(l.get("montant", l.get("montant_fcfa", l.get("total_fcfa", l.get("total", 0)))) or 0),
                "Caisse": l.get("methode", ""),
            })
        # Transferts du jour (au cas où log manquant)
        # VENTES du jour depuis SUPABASE - c'est la vraie source
        try:
            _ventes_sup = charger_ventes() or []
        except Exception:
            _ventes_sup = []
        for v in _ventes_sup:
            _date_v = str(v.get("date_vente", v.get("date", v.get("created_at", ""))))[:10]
            if _date_v != str(date_choisie_journal):
                continue
            _total_v = float(v.get("total_fcfa", v.get("total", v.get("montant_total", 0))) or 0)
            _heure_v = v.get("heure", v.get("heure_vente", ""))
            if not _heure_v and v.get("created_at"):
                _heure_v = str(v.get("created_at"))[11:19]
            journal.append({
                "Heure": _heure_v,
                "Qui": v.get("vendeur", v.get("user", "")),
                "Action": "VENTE",
                "Détail": f"{v.get('numero_facture', '')} - {v.get('nom_client', '')} ({v.get('type_client', '')})",
                "Montant": _total_v,
                "Caisse": v.get("methode_paiement", v.get("methode", "")),
            })

        for t in data_jour.get("transferts", []):
            journal.append({"Heure": t.get("heure", ""), "Qui": t.get("qui", ""), "Action": f"TRANSFERT {t.get('type','')}", "Détail": f"{t.get('de','')} -> {t.get('vers','')} - {t.get('motif','')} - {t.get('beneficiaire','')} - Code: {t.get('code','')} - N°: {t.get('numero','')}", "Montant": t.get("montant", 0), "Caisse": t.get("de", "")})
        # Dépenses du jour
        for d in data_jour.get("depenses", []):
            journal.append({"Heure": d.get("heure", ""), "Qui": d.get("qui", d.get("user","")), "Action": "DEPENSE", "Détail": f"{d.get('motif','')} - {d.get('note','')}", "Montant": float(d.get("montant", d.get("montant_fcfa", 0)) or 0), "Caisse": d.get("methode", d.get("caisse",""))})

        journal = sorted(journal, key=lambda x: str(x.get("Heure", "")))
        if journal:
            import pandas as pd
            df_journal = pd.DataFrame(journal)
            st.dataframe(df_journal, width="stretch", hide_index=True)
            st.caption(f"Total lignes archivées ce jour : {len(df_journal)} | Total montants tracés : {sum([j.get('Montant',0) or 0 for j in journal]):,} F")
            # PDF téléchargeable
            try:
                from fpdf import FPDF
                pdf = FPDF(orientation="L", unit="mm", format="A4")
                pdf.add_page()
                pdf.set_font("Helvetica", "B", 13)
                pdf.cell(0, 10, f"JOURNAL COMPLET - {date_choisie_journal} - APGIV - Archivage PDG", ln=True, align="C")
                pdf.set_font("Helvetica", "", 8)
                pdf.cell(0, 6, "Ouverture -> Fermeture | Qui fait quoi, quand, combien, par quelle caisse | Rien n'echappe", ln=True, align="C")
                pdf.ln(3)
                # En-tête
                cols = ["Heure", "Qui", "Action", "Detail", "Montant", "Caisse"]
                widths = [22, 30, 32, 120, 30, 30]
                pdf.set_font("Helvetica", "B", 8)
                for i, c in enumerate(cols):
                    pdf.cell(widths[i], 7, c, border=1)
                pdf.ln()
                pdf.set_font("Helvetica", "", 7)
                for j in journal:
                    txt_detail = str(j.get("Détail", ""))[:110]
                    pdf.cell(widths[0], 6, str(j.get("Heure", "")), border=1)
                    pdf.cell(widths[1], 6, str(j.get("Qui", ""))[:18], border=1)
                    pdf.cell(widths[2], 6, str(j.get("Action", ""))[:20], border=1)
                    pdf.cell(widths[3], 6, txt_detail, border=1)
                    pdf.cell(widths[4], 6, f"{j.get('Montant',0):,}", border=1, align="R")
                    pdf.cell(widths[5], 6, str(j.get("Caisse", ""))[:18], border=1)
                    pdf.ln()
                pdf_bytes = bytes(pdf.output())
                st.download_button("📄 Télécharger PDF Journal du jour", data=pdf_bytes, file_name=f"Journal_Complet_{date_choisie_journal}.pdf", mime="application/pdf", width="stretch")
            except Exception as e:
                csv_j = df_journal.to_csv(index=False).encode("utf-8")
                st.download_button("📄 Télécharger Journal CSV (PDF indisponible)", data=csv_j, file_name=f"Journal_{date_choisie_journal}.csv", mime="text/csv", width="stretch")
        else:
            st.info("Aucune activité archivée ce jour-là.")
        st.divider()
        c_sec1, c_sec2 = st.columns(2, gap="large")
        with c_sec1:
            with st.expander("🔑 Modifier PIN PDG (Securite)"):
                new_pin = st.text_input("Nouveau PIN", type="password", placeholder="Nouveau code")
                if st.button("Changer PIN", type="primary"):
                    if new_pin and len(new_pin)>=4:
                        st.session_state.pin = new_pin
                        sauvegarder_pin(new_pin)
                        st.success(f"PIN modifie avec succes ! Nouveau PIN : {new_pin}")
                    else:
                        st.error("PIN trop court (4 chiffres min)")

        with c_sec2:
            st.write("")
            if st.button("🔒 Verrouiller Compta Privee", width='stretch'):
                st.session_state.auth_compta=False
                st.rerun()
# ================= ⚙️ ADMINISTRATION =================
elif menu == "⚙️ Administration":
    st.title("⚙️ Administration - Zone PDG")
    st.info("Page réservée au PDG. Remise à zéro pour le lancement officiel.")
    with st.expander("🚨 Zone PDG - Remise à zéro pour lancement officiel"):
        mdp = st.text_input("Mot de passe PDG", type="password", key="mdp_pdg_reset")
        nom_agent_urg = st.text_input("Si PDG absent - Ton nom d'agent :", key="nom_urg_reset", placeholder="Ex: Diane")
        ok_acces, qui_a_fait, est_urgence = verifier_acces(mdp, nom_agent_urg)
        if ok_acces:
          if est_urgence:
              st.success(f"✅ Accès Urgence débloqué pour {nom_agent_urg} - Tout ce que tu fais sera tracé 🚨")
              st.warning("⚠️ ATTENTION : Va effacer TOUS les tests.")
              st.info("Gardé : Produits + Diane + Paramètres + Zones livraison. Effacé : Clients, Commandes, Lignes, Paiements, Bons achat, Distributeurs, Fidélité, Témoignages, Stock mouvements.")
              c1 = st.checkbox("Je confirme, effacer tous les tests", key="reset_c1")
              c2 = st.checkbox("J'ai fait une sauvegarde dans Supabase", key="reset_c2")
          if c1 and c2:
                if st.button("🔄 REMISE À ZÉRO - MODE LANCEMENT", type="primary", key="btn_reset_lancement"):
                    try:
                        for tbl in ["clients","commandes","lignes_commandes","paiements","bons_achat","distributeurs","fidelite","temoignages","stock_mouvements"]:
                            supa_delete_all(tbl)
                        supa_delete_where_nom_not("agents", "Diane")
                        st.success("✅ Reset terminé ! Il ne reste que : Produits + Diane + Paramètres + Zones.")
                        st.balloons()
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erreur : {e}")
        elif mdp != "":
            st.error("Mot de passe incorrect.")

    with st.expander("🚨 Zone PDG - Changer le Code Urgence"):
        mdp_urg = st.text_input("Mot de passe PDG", type="password", key="mdp_pdg_urg")
        if mdp_urg == st.secrets.get("PDG_PASSWORD", "") and mdp_urg != "":
            ancien_code_urg = st.text_input("Ancien Code Urgence :", type="password", key="ancien_code_urg")
            nouveau_code_urg = st.text_input("Nouveau Code Urgence :", type="password", key="nouveau_code_urg")
            confirm_code_urg = st.text_input("Confirmer Nouveau Code :", type="password", key="confirm_code_urg")
            if st.button("✅ Enregistrer le nouveau Code Urgence", key="btn_change_urg"):
                if ancien_code_urg.strip() != st.session_state["CODE_URGENCE_PDG"]:
                    st.warning("⛔ Ancien Code Urgence incorrect.")
                elif not nouveau_code_urg.strip() or len(nouveau_code_urg.strip()) < 4:
                    st.warning("⛔ Nouveau code trop court, 4 caractères minimum.")
                elif nouveau_code_urg.strip() != confirm_code_urg.strip():
                    st.warning("⛔ Les 2 nouveaux codes ne correspondent pas.")
                else:
                    st.session_state["CODE_URGENCE_PDG"] = nouveau_code_urg.strip()
                    try:
                        _rows2 = supa_get("parametres")
                        _existe = any(r.get("cle") == "CODE_URGENCE_PDG" for r in _rows2)
                        if _existe:
                            supa_update("parametres", "cle", "CODE_URGENCE_PDG", {"valeur": nouveau_code_urg.strip()})
                        else:
                            supa_insert("parametres", {"cle": "CODE_URGENCE_PDG", "valeur": nouveau_code_urg.strip()})
                    except Exception as e:
                        st.warning(f"Sauvé en session mais pas dans Supabase : {e}")
                        st.success(f"✅ Code Urgence changé ! Nouveau code : {nouveau_code_urg.strip()} - Sauvé dans Supabase, il restera après Reboot.")
                        st.rerun()
        elif mdp_urg != "":
            st.warning("⛔ Mot de passe PDG incorrect.")