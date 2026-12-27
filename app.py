import os
import urllib.parse
from datetime import datetime
import streamlit as st
from supabase import create_client, Client

# --- CONFIGURAZIONE PAGINA (Ottimizzata per Smartphone) ---
st.set_page_config(
    page_title="Chef Niki | Ordini Cucina",
    page_icon="🎸",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# --- FUNZIONE BANNER INTESTAZIONE ---
def mostra_intestazione():
    if os.path.exists("header_niki.png"):
        st.image("header_niki.png", use_container_width=True)
    else:
        st.title("👨‍🍳 Chef Niki — DEESA")

# --- CONNESSIONE A SUPABASE ---
@st.cache_resource
def init_supabase() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

try:
    supabase = init_supabase()
except Exception:
    st.error("⚠️ Errore di connessione a Supabase. Controlla SUPABASE_URL e SUPABASE_KEY in secrets.toml.")
    st.stop()

# --- GESTIONE LOGIN ---
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if st.session_state.authenticated:
        return True

    mostra_intestazione()
    st.subheader("Accesso Riservato — Ordini Cucina")

    with st.form("login_form"):
        password = st.text_input("Inserisci la password", type="password")
        submit = st.form_submit_button("Entra", use_container_width=True)

        if submit:
            if password == st.secrets["APP_PASSWORD"]:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("❌ Password errata. Riprova.")

    return False

if not check_password():
    st.stop()

# --- FUNZIONE LINK WHATSAPP SICURA ---
def crea_link_whatsapp(telefono: str, testo: str) -> str:
    base = "https://wa.me" + "/"
    return f"{base}{telefono}?text={urllib.parse.quote(testo)}"

# --- CARICAMENTO DATI CONDIVISI ---
res_fornitori = supabase.table("fornitori").select("*").order("nome").execute()
lista_fornitori = res_fornitori.data
mappa_fornitori_id = {f["id"]: f for f in lista_fornitori}

# --- INTERFACCIA PRINCIPALE ---
mostra_intestazione()

col_sub, col_logout = st.columns([4, 1])
with col_sub:
    st.caption("Gestionale Ordini Fornitori • Chef Niki")
with col_logout:
    if st.button("Esci", use_container_width=True):
        st.session_state.authenticated = False
        st.rerun()

tab_ordine, tab_storico, tab_catalogo, tab_fornitori = st.tabs([
    "🛒 Nuovo Ordine",
    "📜 Storico",
    "📦 Prodotti",
    "🚚 Fornitori"
])

# ==========================================
# TAB 1: NUOVO ORDINE VELOCE + WHATSAPP
# ==========================================
with tab_ordine:
    st.header("Nuovo Ordine Veloce")

    if not lista_fornitori:
        st.warning("⚠️ Aggiungi prima almeno un fornitore nella scheda '🚚 Fornitori'.")
    else:
        nomi_fornitori = [f["nome"] for f in lista_fornitori]

        indice_default = 0
        if "dup_fornitore_nome" in st.session_state and st.session_state.dup_fornitore_nome in nomi_fornitori:
            indice_default = nomi_fornitori.index(st.session_state.dup_fornitore_nome)

        forn_selezionato_nome = st.selectbox(
            "Scegli Fornitore",
            options=nomi_fornitori,
            index=indice_default,
            key="ordine_sel_fornitore"
        )
        forn_obj = next(f for f in lista_fornitori if f["nome"] == forn_selezionato_nome)
        forn_id = forn_obj["id"]

        if st.session_state.get("ultimo_forn_orario") != forn_id:
            st.session_state["ultimo_forn_orario"] = forn_id
            st.session_state["ordine_orario_consegna"] = forn_obj.get("orario_consegna") or ""

        if forn_obj.get("note"):
            st.caption(f"📝 Info fornitore: {forn_obj['note']}")

        ultimo_ord_res = (
            supabase.table("ordini")
            .select("*")
            .eq("fornitore_id", forn_id)
            .order("data_ordine", desc=True)
            .limit(1)
            .execute()
        )
        if ultimo_ord_res.data:
            if st.button("🔄 Duplica ultimo ordine per questo fornitore", use_container_width=True):
                ult_id = ultimo_ord_res.data[0]["id"]
                righe_ult = supabase.table("dettaglio_ordini").select("*").eq("ordine_id", ult_id).execute().data
                for r in righe_ult:
                    st.session_state[f"qty_{r['prodotto_id']}"] = float(r["quantita"])
                st.session_state["ordine_note_extra"] = ultimo_ord_res.data[0].get("note_extra") or ""
                st.toast("✅ Quantità dell'ultimo ordine caricate!")
                st.rerun()

        prodotti_forn = (
            supabase.table("prodotti")
            .select("*")
            .eq("fornitore_id", forn_id)
            .order("nome")
            .execute()
            .data
        )

        if not prodotti_forn:
            st.info(f"Nessun prodotto in catalogo per **{forn_selezionato_nome}**. Vai in '📦 Prodotti' per aggiungerli.")
        else:
            st.caption("Seleziona le quantità (tasti - / + oppure digita il numero):")

            for p in prodotti_forn:
                pid = p["id"]
                key_qty = f"qty_{pid}"
                if key_qty not in st.session_state:
                    st.session_state[key_qty] = 0.0

                step = 0.5 if p["unita_misura"] == "Kg" else 1.0

                with st.container(border=True):
                    st.markdown(f"**{p['nome']}** (`{p['unita_misura']}`)")
                    c_meno, c_val, c_piu = st.columns([1, 2, 1])

                    with c_meno:
                        if st.button("➖", key=f"minus_{pid}", use_container_width=True):
                            st.session_state[key_qty] = max(0.0, round(st.session_state[key_qty] - step, 2))
                            st.rerun()

                    with c_val:
                        nuovo_val = st.number_input(
                            "Quantità",
                            min_value=0.0,
                            step=step,
                            value=float(st.session_state[key_qty]),
                            key=f"num_{pid}",
                            label_visibility="collapsed"
                        )
                        if nuovo_val != st.session_state[key_qty]:
                            st.session_state[key_qty] = nuovo_val

                    with c_piu:
                        if st.button("➕", key=f"plus_{pid}", use_container_width=True):
                            st.session_state[key_qty] = round(st.session_state[key_qty] + step, 2)
                            st.rerun()

            orario_consegna = st.text_input(
                "🕒 Orario di consegna (precompilato dal fornitore, modificabile)",
                placeholder="Es. Domani mattina entro le 8:30",
                key="ordine_orario_consegna"
            )

            note_extra = st.text_area(
                "Note extra per l'ordine (opzionale)",
                placeholder="Es. Portare anche 1 mazzo di basilico",
                key="ordine_note_extra"
            )

            col_azzera, col_invia = st.columns([1, 2])
            with col_azzera:
                if st.button("🧹 Azzera", use_container_width=True):
                    for p in prodotti_forn:
                        st.session_state[f"qty_{p['id']}"] = 0.0
                    st.session_state["ordine_note_extra"] = ""
                    st.session_state["ordine_orario_consegna"] = forn_obj.get("orario_consegna") or ""
                    st.session_state.pop("ultimo_link_wa", None)
                    st.rerun()

            with col_invia:
                genera = st.button("💾 Salva e Genera WhatsApp", type="primary", use_container_width=True)

            if genera:
                articoli_scelti = []
                for p in prodotti_forn:
                    q = st.session_state.get(f"qty_{p['id']}", 0.0)
                    if q > 0:
                        q_str = f"{int(q)}" if q.is_integer() else f"{q}"
                        articoli_scelti.append((p, q, q_str))

                if not articoli_scelti:
                    st.error("⚠️ Seleziona almeno un prodotto con quantità maggiore di 0!")
                else:
                    oggi = datetime.now().strftime("%d/%m/%Y")
                    righe_msg = [f"Ciao {forn_obj.get('referente') or forn_obj['nome']}, ecco l'ordine per il {oggi}:", ""]
                    for p, q, q_str in articoli_scelti:
                        righe_msg.append(f"• {p['nome']}: {q_str} {p['unita_misura']}")

                    orario_pulito = orario_consegna.strip()
                    note_ordine = note_extra.strip()

                    if orario_pulito or note_ordine:
                        righe_msg.append("")
                    if orario_pulito:
                        righe_msg.append(f"Consegna: {orario_pulito}")
                    if note_ordine:
                        righe_msg.append(f"Note: {note_ordine}")

                    testo_finale = "\n".join(righe_msg)
                    link_wa = crea_link_whatsapp(forn_obj["telefono"], testo_finale)

                    nuovo_ord = supabase.table("ordini").insert({
                        "fornitore_id": forn_id,
                        "note_extra": note_ordine,
                        "testo_whatsapp": testo_finale
                    }).execute()
                    ord_id = nuovo_ord.data[0]["id"]

                    righe_db = [
                        {"ordine_id": ord_id, "prodotto_id": p["id"], "quantita": q}
                        for p, q, _ in articoli_scelti
                    ]
                    supabase.table("dettaglio_ordini").insert(righe_db).execute()

                    st.session_state["ultimo_link_wa"] = link_wa
                    st.session_state["ultimo_testo_wa"] = testo_finale
                    st.success("✅ Ordine salvato nello storico!")

            if "ultimo_link_wa" in st.session_state:
                st.link_button(
                    "📲 APRI WHATSAPP E INVIA ORDINE",
                    url=st.session_state["ultimo_link_wa"],
                    type="primary",
                    use_container_width=True
                )
                with st.expander("Anteprima messaggio WhatsApp"):
                    st.text(st.session_state["ultimo_testo_wa"])
# ==========================================
# TAB 2: STORICO ORDINI + DUPLICA + ELIMINA
# ==========================================
with tab_storico:
    st.header("Storico Ordini")

    res_ordini = (
        supabase.table("ordini")
        .select("*")
        .order("data_ordine", desc=True)
        .limit(30)
        .execute()
    )
    lista_ordini = res_ordini.data

    if not lista_ordini:
        st.info("Nessun ordine ancora registrato.")
    else:
        for o in lista_ordini:
            forn_info = mappa_fornitori_id.get(o["fornitore_id"])
            nome_forn = forn_info["nome"] if forn_info else "Fornitore eliminato"
            tel_forn = forn_info["telefono"] if forn_info else ""
            data_str = o["data_ordine"][:16].replace("T", " ")

            with st.container(border=True):
                c_head, c_del = st.columns([5, 1])
                with c_head:
                    st.markdown(f"**{nome_forn}** — 🕒 `{data_str}`")
                with c_del:
                    if st.button("🗑️", key=f"del_ord_{o['id']}", help="Elimina ordine dallo storico", use_container_width=True):
                        supabase.table("ordini").delete().eq("id", o["id"]).execute()
                        st.rerun()

                if o.get("testo_whatsapp"):
                    st.text(o["testo_whatsapp"])

                c_dup, c_wa = st.columns(2)
                with c_dup:
                    if forn_info and st.button("🔄 Duplica", key=f"dup_hist_{o['id']}", use_container_width=True):
                        righe = supabase.table("dettaglio_ordini").select("*").eq("ordine_id", o["id"]).execute().data
                        for r in righe:
                            st.session_state[f"qty_{r['prodotto_id']}"] = float(r["quantita"])
                        st.session_state["dup_fornitore_nome"] = nome_forn
                        st.session_state["ordine_note_extra"] = o.get("note_extra") or ""
                        st.session_state["ultimo_forn_orario"] = forn_info["id"]
                        st.session_state["ordine_orario_consegna"] = forn_info.get("orario_consegna") or ""
                        st.success("✅ Caricato! Vai nella scheda '🛒 Nuovo Ordine'.")

                with c_wa:
                    if tel_forn and o.get("testo_whatsapp"):
                        link_riapri = crea_link_whatsapp(tel_forn, o["testo_whatsapp"])
                        st.link_button("📲 WhatsApp", url=link_riapri, use_container_width=True)

# ==========================================
# TAB 3: CATALOGO PRODOTTI
# ==========================================
with tab_catalogo:
    st.header("Catalogo Prodotti")

    if not lista_fornitori:
        st.warning("⚠️ Prima di aggiungere prodotti, crea almeno un fornitore nella scheda '🚚 Fornitori'.")
    else:
        mappa_fornitori = {f["nome"]: f["id"] for f in lista_fornitori}

        fornitore_scelto = st.selectbox(
            "Seleziona Fornitore",
            options=list(mappa_fornitori.keys()),
            key="sel_forn_catalogo"
        )
        forn_id = mappa_fornitori[fornitore_scelto]

        with st.expander("➕ Aggiungi Prodotto a questo fornitore", expanded=True):
            with st.form("form_nuovo_prodotto", clear_on_submit=True):
                nome_prod = st.text_input("Nome Prodotto *", placeholder="Es. Branzino selvaggio / Pomodori San Marzano")
                unita = st.selectbox(
                    "Unità di misura *",
                    ["Kg", "Pezzi", "Cassette", "Cartoni", "Bottiglie", "Fusti"]
                )
                salva_prod = st.form_submit_button("Aggiungi al Catalogo", use_container_width=True)

                if salva_prod:
                    if not nome_prod.strip():
                        st.error("⚠️ Inserisci il nome del prodotto!")
                    else:
                        supabase.table("prodotti").insert({
                            "fornitore_id": forn_id,
                            "nome": nome_prod.strip(),
                            "unita_misura": unita
                        }).execute()
                        st.success(f"✅ '{nome_prod}' aggiunto a {fornitore_scelto}!")
                        st.rerun()

        st.divider()

        res_prod = supabase.table("prodotti").select("*").eq("fornitore_id", forn_id).order("nome").execute()
        lista_prod = res_prod.data

        if not lista_prod:
            st.info(f"Nessun prodotto in catalogo per **{fornitore_scelto}**.")
        else:
            st.subheader(f"Prodotti di {fornitore_scelto} ({len(lista_prod)})")
            for p in lista_prod:
                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        st.markdown(f"**{p['nome']}** — `{p['unita_misura']}`")
                    with c2:
                        if st.button("🗑️", key=f"del_prod_{p['id']}", help="Elimina prodotto"):
                            supabase.table("prodotti").delete().eq("id", p["id"]).execute()
                            st.rerun()

# ==========================================
# TAB 4: ANAGRAFICA FORNITORI (Con Modifica!)
# ==========================================
with tab_fornitori:
    st.header("Anagrafica Fornitori")

    categorie_lista = ["Ortofrutta", "Ittico", "Macelleria", "Dispensa", "Bevande"]

    with st.expander("➕ Aggiungi Nuovo Fornitore", expanded=False):
        with st.form("form_nuovo_fornitore", clear_on_submit=True):
            nome = st.text_input("Nome Azienda / Fornitore *", placeholder="Es. Ortofrutta Rossi")
            categoria = st.selectbox("Categoria *", categorie_lista)
            referente = st.text_input("Nome Referente", placeholder="Es. Marco")
            telefono = st.text_input(
                "Telefono WhatsApp (con prefisso, senza +) *",
                placeholder="Es. 393331234567"
            )
            orario = st.text_input(
                "Orario di consegna abituale",
                placeholder="Es. Entro le 8:30 del mattino"
            )
            note = st.text_area("Note interne / extra", placeholder="Es. Scarico dal passo carraio")

            salva_fornitore = st.form_submit_button("Salva Fornitore", use_container_width=True)

            if salva_fornitore:
                if not nome.strip() or not telefono.strip():
                    st.error("⚠️ Nome e Telefono WhatsApp sono obbligatori!")
                else:
                    tel_pulito = telefono.strip().replace("+", "").replace(" ", "")
                    dati = {
                        "nome": nome.strip(),
                        "categoria": categoria,
                        "referente": referente.strip(),
                        "telefono": tel_pulito,
                        "orario_consegna": orario.strip(),
                        "note": note.strip()
                    }
                    supabase.table("fornitori").insert(dati).execute()
                    st.success(f"✅ Fornitore '{nome}' salvato!")
                    st.rerun()

    st.divider()

    if not lista_fornitori:
        st.info("Nessun fornitore presente. Clicca su '➕ Aggiungi Nuovo Fornitore' per iniziare.")
    else:
        st.subheader(f"Fornitori registrati ({len(lista_fornitori)})")
        for f in lista_fornitori:
            with st.container(border=True):
                c1, c2, c3 = st.columns([4, 1, 1])
                with c1:
                    st.markdown(f"**{f['nome']}** — `{f['categoria']}`")
                    dettagli = f"📞 +{f['telefono']}"
                    if f.get("referente"):
                        dettagli += f" | 👤 {f['referente']}"
                    st.caption(dettagli)
                    if f.get("orario_consegna"):
                        st.caption(f"🕒 Consegna: {f['orario_consegna']}")
                    if f.get("note"):
                        st.caption(f"📝 {f['note']}")

                with c2:
                    if st.button("✏️", key=f"edit_forn_{f['id']}", help="Modifica fornitore"):
                        st.session_state["edit_forn_id"] = f["id"]

                with c3:
                    if st.button("🗑️", key=f"del_forn_{f['id']}", help="Elimina fornitore"):
                        supabase.table("fornitori").delete().eq("id", f["id"]).execute()
                        st.rerun()

                if st.session_state.get("edit_forn_id") == f["id"]:
                    with st.form(f"form_edit_forn_{f['id']}"):
                        st.markdown("**Modifica Fornitore**")
                        idx_cat = categorie_lista.index(f["categoria"]) if f["categoria"] in categorie_lista else 0
                        ed_nome = st.text_input("Nome Azienda *", value=f["nome"])
                        ed_cat = st.selectbox("Categoria *", categorie_lista, index=idx_cat)
                        ed_ref = st.text_input("Referente", value=f.get("referente") or "")
                        ed_tel = st.text_input("Telefono WhatsApp *", value=f["telefono"])
                        ed_orario = st.text_input("Orario di consegna", value=f.get("orario_consegna") or "")
                        ed_note = st.text_area("Note interne", value=f.get("note") or "")

                        b_salva, b_annulla = st.columns(2)
                        with b_salva:
                            if st.form_submit_button("💾 Aggiorna", use_container_width=True):
                                tel_p = ed_tel.strip().replace("+", "").replace(" ", "")
                                supabase.table("fornitori").update({
                                    "nome": ed_nome.strip(),
                                    "categoria": ed_cat,
                                    "referente": ed_ref.strip(),
                                    "telefono": tel_p,
                                    "orario_consegna": ed_orario.strip(),
                                    "note": ed_note.strip()
                                }).eq("id", f["id"]).execute()
                                st.session_state.pop("edit_forn_id", None)
                                st.session_state.pop("ultimo_forn_orario", None)
                                st.rerun()
                        with b_annulla:
                            if st.form_submit_button("Annulla", use_container_width=True):
                                st.session_state.pop("edit_forn_id", None)
                                st.rerun()
