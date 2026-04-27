import streamlit as st
import pandas as pd
import json
import time
import base64
from html import escape
from pathlib import Path
from database import SessionLocal, Location, Item, Facility, Module, Recipe, Stock, init_db, migrate_db_schema

st.set_page_config(page_title="Foxhole Logi Command", layout="wide", initial_sidebar_state="collapsed")

STORAGE_TYPES = ["Base", "Storage Depot", "Seaport", "Reserve Stockpile"]
STORAGE_LABELS = {
    "Base": "Trammel Pool",
    "Storage Depot": "Depot",
    "Seaport": "Seaport",
    "Reserve Stockpile": "Reserve",
}
ACTIVE_REGION = "Stonecradle"
ACTIVE_BASE = "Trammel Pool"
ACTIVE_GROUP = "Bravo"
FALLBACK_ICON = "https://foxhole.wiki.gg/images/8/87/CrateIcon.png"

def asset_data_uri(path):
    asset_path = Path(path)
    if not asset_path.exists():
        return ""
    encoded = base64.b64encode(asset_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"

BANNER_URI = asset_data_uri("baniere.png")
BACKGROUND_URI = asset_data_uri("fond.png")

# --- UI FOXHOLE THEME ---
st.markdown("""
<style>
    :root {
        --bg: #181b18;
        --panel: #222720;
        --panel-blue: #183047;
        --panel-soft: #293028;
        --line: #3f493b;
        --blue-line: #3e6075;
        --line-bright: #647258;
        --paper: #d9d4c7;
        --muted: #9fa894;
        --blue-muted: #a9bccb;
        --gold: #d6ad63;
        --red: #d36b5f;
        --green: #8aa277;
    }

    .stApp {
        background:
            linear-gradient(rgba(12, 15, 13, 0.56), rgba(12, 15, 13, 0.82)),
            repeating-linear-gradient(90deg, rgba(255,255,255,0.025) 0 1px, transparent 1px 88px),
            radial-gradient(circle at 20% 10%, rgba(214, 173, 99, 0.13), transparent 28%),
            url("__BACKGROUND_URI__"),
            var(--bg);
        background-size: cover, auto, auto, cover, auto;
        background-attachment: fixed;
        background-position: center;
        color: var(--paper);
    }

    .stApp::before {
        content: "";
        position: fixed;
        inset: 0;
        background: url("__BACKGROUND_URI__") center / cover no-repeat;
        opacity: 0.55;
        pointer-events: none;
        z-index: 0;
    }

    .stApp::after {
        content: "";
        position: fixed;
        inset: 0;
        background: rgba(10, 13, 11, 0.42);
        pointer-events: none;
        z-index: 0;
    }

    .stApp > * {
        position: relative;
        z-index: 1;
    }

    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    section.main {
        background: transparent !important;
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 1500px;
    }

    h1, h2, h3 {
        color: var(--paper);
        font-family: Arial, sans-serif;
        text-transform: uppercase;
        letter-spacing: 0;
    }

    h1 { font-size: 2rem; }
    h2, h3 { color: var(--gold); }

    div[data-testid="stTabs"] button {
        color: var(--muted);
        font-weight: 900;
        text-transform: uppercase;
        letter-spacing: 0;
        font-size: 1.05rem;
        padding: 0.75rem 1.25rem;
    }

    div[data-testid="stTabs"] button[aria-selected="true"] {
        color: var(--gold);
        border-bottom-color: var(--gold);
    }

    div[data-testid="stMetric"] {
        background: rgba(34, 39, 32, 0.9);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 12px 14px;
        box-shadow: inset 0 1px 0 rgba(255,255,255,0.04);
    }

    div[data-testid="stMetricLabel"] {
        color: var(--muted);
        text-transform: uppercase;
        font-size: 0.76rem;
    }

    div[data-testid="stMetricValue"] {
        color: var(--gold);
        font-family: "Courier New", monospace;
        font-size: 1.55rem;
    }

    .command-header {
        border: 0;
        border-radius: 0;
        padding: 0;
        margin: 0 auto 18px;
        max-width: 840px;
        background: transparent;
        box-shadow: none;
    }

    .banner-image {
        display: block;
        width: 100%;
        height: auto;
        max-height: none;
        object-fit: contain;
        object-position: center;
        border-radius: 12px;
        border: 1px solid rgba(214, 173, 99, 0.32);
        box-shadow: 0 18px 55px rgba(0,0,0,0.32);
    }

    .login-strip {
        display: flex;
        justify-content: center;
        margin: 12px 0 6px;
    }

    .login-chip {
        border: 1px solid rgba(214, 173, 99, 0.42);
        border-radius: 999px;
        padding: 7px 14px;
        background: rgba(17, 22, 20, 0.72);
        color: var(--paper);
        font-weight: 900;
        text-transform: uppercase;
        font-size: 0.88rem;
    }

    .status-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin: 0;
        padding: 0 0 12px;
        justify-content: center;
    }

    .status-chip {
        border: 1px solid rgba(214, 173, 99, 0.36);
        border-radius: 999px;
        padding: 5px 10px;
        color: var(--paper);
        background: rgba(24, 27, 24, 0.48);
        font-size: 0.8rem;
        font-weight: 700;
    }

    .section-callout {
        border-left: 4px solid var(--gold);
        background: rgba(34, 39, 32, 0.75);
        padding: 10px 14px;
        margin: 0.4rem 0 1rem;
        color: var(--muted);
    }

    .selector-panel {
        border: 1px solid rgba(62, 96, 117, 0.7);
        border-radius: 8px;
        background: linear-gradient(135deg, rgba(24, 48, 71, 0.64), rgba(27, 32, 27, 0.72));
        padding: 12px;
        margin-bottom: 18px;
    }

    .selector-panel.compact {
        padding: 10px 12px 12px;
        margin: 0 0 18px;
        max-width: 820px;
    }

    .selector-label {
        color: var(--blue-muted);
        font-size: 0.72rem;
        font-weight: 900;
        text-transform: uppercase;
        margin-bottom: 8px;
    }

    .stButton>button { 
        border: 1px solid var(--line); 
        background: linear-gradient(180deg, #30372e, #252a24);
        color: var(--paper); 
        width: 100%; 
        border-radius: 6px;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0;
        min-height: 2.25rem;
    }

    .stButton>button:hover {
        background: linear-gradient(180deg, #3d4739, #2c332a);
        border-color: var(--gold);
        color: #ffffff;
    }

    .stButton>button[kind="primary"] {
        background: linear-gradient(180deg, rgba(214, 173, 99, 0.28), rgba(62, 76, 52, 0.92));
        border-color: var(--gold);
        color: #ffffff;
        box-shadow: inset 0 0 0 1px rgba(214, 173, 99, 0.28), 0 0 0 1px rgba(214, 173, 99, 0.12);
    }

    .stSelectbox label, .stToggle label, .stTextInput label, .stNumberInput label {
        color: var(--muted) !important;
        text-transform: uppercase;
        font-weight: 800;
        font-size: 0.78rem;
    }

    .panel-block {
        border: 1px solid rgba(62, 96, 117, 0.7);
        border-radius: 8px;
        background: linear-gradient(180deg, rgba(24, 48, 71, 0.66), rgba(22, 29, 28, 0.86));
        padding: 16px;
        margin: 12px 0;
    }

    .resource-card {
        border: 1px solid rgba(62, 96, 117, 0.72);
        border-radius: 8px;
        background: linear-gradient(180deg, rgba(24, 48, 71, 0.58), rgba(22, 29, 28, 0.92));
        padding: 10px;
        margin-bottom: 6px;
        min-height: 92px;
    }

    .resource-head {
        display: flex;
        align-items: center;
        gap: 12px;
        margin-bottom: 0;
    }

    .resource-name {
        color: var(--paper);
        font-size: 1rem;
        font-weight: 900;
        line-height: 1.2;
    }

    .resource-state {
        color: var(--muted);
        font-size: 0.78rem;
        text-transform: uppercase;
        font-weight: 800;
        margin-top: 2px;
    }

    .item-icon {
        width: 58px;
        height: 58px;
        object-fit: contain;
        filter: drop-shadow(1px 2px 2px rgba(0,0,0,0.75));
        background: rgba(0,0,0,0.18);
        border-radius: 6px;
        padding: 4px;
    }
    .flow-card {
        border: 1px solid rgba(62, 96, 117, 0.75);
        border-radius: 8px;
        background: rgba(24, 48, 71, 0.42);
        padding: 14px;
        min-height: 128px;
    }

    .flow-title {
        color: var(--gold);
        font-weight: 900;
        text-transform: uppercase;
        margin-bottom: 10px;
    }

    .flow-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        padding: 10px 0;
        border-bottom: 1px solid rgba(255,255,255,0.06);
    }

    .flow-row:last-child { border-bottom: none; }
    .flow-qty { color: var(--paper); font-family: "Courier New", monospace; font-weight: 900; }
    .flow-item { display: flex; align-items: center; gap: 10px; }
    .flow-item img {
        width: 58px;
        height: 58px;
        object-fit: contain;
        background: rgba(0,0,0,0.18);
        border-radius: 6px;
        padding: 4px;
    }

    .admin-panel {
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 16px;
        background: rgba(34, 39, 32, 0.76);
    }

    @media (max-width: 720px) {
        .login-strip { margin-top: 10px; }
    }
</style>
""".replace("__BACKGROUND_URI__", BACKGROUND_URI), unsafe_allow_html=True)

db = SessionLocal()

try:
    migrate_db_schema()
    db.query(Location).first()
except:
    db.rollback()
    init_db()

if 'current_loc_id' not in st.session_state:
    first_loc = db.query(Location).first()
    st.session_state.current_loc_id = first_loc.id if first_loc else None
if 'current_storage_type' not in st.session_state:
    st.session_state.current_storage_type = STORAGE_TYPES[0]

locations = db.query(Location).order_by(Location.name).all()
if not locations:
    st.error("Aucune base n'est disponible. Lancez l'initialisation de la base de donnees.")
    st.stop()

loc_dict = {loc.name: loc.id for loc in locations}
if ACTIVE_REGION in loc_dict:
    st.session_state.current_loc_id = loc_dict[ACTIVE_REGION]
current_loc = db.query(Location).filter(Location.id == st.session_state.current_loc_id).first() or locations[0]
current_loc_name = current_loc.name
selected_loc_name = current_loc_name

st.markdown(f"""
<div class="command-header">
    {'<img class="banner-image" src="' + BANNER_URI + '" />' if BANNER_URI else ''}
    <div class="login-strip"><span class="login-chip">Connecte en tant que GaD</span></div>
    <div class="status-strip">
        <span class="status-chip">Groupe: {escape(ACTIVE_GROUP)}</span>
        <span class="status-chip">Hex: {escape(current_loc_name)}</span>
        <span class="status-chip">Base: {escape(ACTIVE_BASE)}</span>
    </div>
</div>
""", unsafe_allow_html=True)

st.divider()
tab1, tab2, tab3, tab4 = st.tabs(["Inventaire", "Terrain", "Production", "Admin"])

def render_context_selector(key_prefix):
    st.markdown("<div class='selector-panel compact'>", unsafe_allow_html=True)
    st.markdown("<div class='selector-label'>Stockage</div>", unsafe_allow_html=True)
    storage_cols = st.columns([1.2, 1, 1, 1])
    for index, storage_type in enumerate(STORAGE_TYPES):
        button_type = "primary" if storage_type == st.session_state.current_storage_type else "secondary"
        if storage_cols[index].button(STORAGE_LABELS.get(storage_type, storage_type), key=f"{key_prefix}_storage_{storage_type}", type=button_type):
            st.session_state.current_storage_type = storage_type
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

def item_display(item):
    return item.name_fr if item else "Ressource inconnue"

def item_icon(name_en):
    item_obj = db.query(Item).filter_by(name_en=name_en).first()
    return item_obj.icon_url if item_obj and item_obj.icon_url else FALLBACK_ICON

def item_label_from_en(name_en):
    item_obj = db.query(Item).filter_by(name_en=name_en).first()
    return item_obj.name_fr if item_obj else name_en

# ==========================================
# TAB 1: DASHBOARD
# ==========================================
with tab1:
    render_context_selector("inventory")
    st.subheader(f"Inventaire global - {selected_loc_name} / {STORAGE_LABELS.get(st.session_state.current_storage_type, st.session_state.current_storage_type)}")
    st.markdown(
        "<div class='section-callout'>Vue de situation du stockage selectionne. Les totaux melangent les formats, le tableau permet de separer caisses et unites.</div>",
        unsafe_allow_html=True
    )
    stocks = db.query(Stock).filter(
        Stock.location_id == st.session_state.current_loc_id,
        Stock.storage_type == st.session_state.current_storage_type,
        Stock.is_crate == False
    ).all()
    if not stocks:
        st.info("Stockpile vide dans ce secteur.")
    else:
        df_stocks = pd.DataFrame([{
            'Ressource': s.item.name_fr,
            'Categorie': s.item.category,
            'Quantite': s.quantity,
            'Stockage': s.storage_type
        } for s in stocks])
        
        total_units = df_stocks['Quantite'].sum()
        tracked_refs = len(df_stocks)
        low_stock_count = len(df_stocks[df_stocks['Quantite'] < 100])
        top_category = df_stocks.groupby('Categorie')['Quantite'].sum().sort_values(ascending=False).index[0]

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Materiel en stock", f"{total_units:,.0f}")
        m2.metric("References suivies", f"{tracked_refs}")
        m3.metric("Stocks bas", f"{low_stock_count}")
        m4.metric("Categorie dominante", top_category)

        st.markdown("### Totaux par categorie")
        cats = df_stocks['Categorie'].unique()
        cols = st.columns(min(len(cats), 4))
        for i, cat in enumerate(cats):
            cat_total = df_stocks[df_stocks['Categorie'] == cat]['Quantite'].sum()
            cols[i % len(cols)].metric(label=cat, value=f"{cat_total:,.0f}")

        selected_categories = st.multiselect(
            "Filtrer les categories",
            sorted(df_stocks['Categorie'].unique()),
            default=sorted(df_stocks['Categorie'].unique())
        )

        filtered_df = df_stocks[df_stocks['Categorie'].isin(selected_categories)]

        st.dataframe(
            filtered_df.sort_values(['Categorie', 'Ressource']),
            hide_index=True,
            width="stretch"
        )

# ==========================================
# TAB 2: LOGISTIQUE TERRAIN
# ==========================================
with tab2:
    render_context_selector("field")
    st.subheader(f"Operations terrain - {selected_loc_name} / {STORAGE_LABELS.get(st.session_state.current_storage_type, st.session_state.current_storage_type)}")
    st.markdown(
        "<div class='section-callout'>Choisissez une categorie, tapez la quantite, c'est enregistre automatiquement. Les icones cassées se corrigent dans l'onglet Admin.</div>",
        unsafe_allow_html=True
    )

    def set_stock_quantity(item_id, quantity):
        stock = db.query(Stock).filter_by(
            location_id=st.session_state.current_loc_id,
            item_id=item_id,
            is_crate=False,
            storage_type=st.session_state.current_storage_type
        ).first()
        if not stock:
            stock = Stock(
                location_id=st.session_state.current_loc_id,
                item_id=item_id,
                is_crate=False,
                storage_type=st.session_state.current_storage_type,
                quantity=0
            )
            db.add(stock)
        stock.quantity = max(0, int(quantity or 0))
        db.commit()

    def move_stock(item_id, destination_storage, quantity):
        quantity = max(0, int(quantity or 0))
        if quantity == 0 or destination_storage == st.session_state.current_storage_type:
            return False

        source = db.query(Stock).filter_by(
            location_id=st.session_state.current_loc_id,
            item_id=item_id,
            is_crate=False,
            storage_type=st.session_state.current_storage_type
        ).first()
        if not source or source.quantity < quantity:
            return False

        destination = db.query(Stock).filter_by(
            location_id=st.session_state.current_loc_id,
            item_id=item_id,
            is_crate=False,
            storage_type=destination_storage
        ).first()
        if not destination:
            destination = Stock(
                location_id=st.session_state.current_loc_id,
                item_id=item_id,
                is_crate=False,
                storage_type=destination_storage,
                quantity=0
            )
            db.add(destination)

        source.quantity -= quantity
        destination.quantity += quantity
        db.commit()
        return True

    items = db.query(Item).order_by(Item.category, Item.name_fr).all()
    categories = sorted(list(set([i.category for i in items])))
    selected_category = st.segmented_control("Categorie", categories, default=categories[0])
    cat_items = [i for i in items if i.category == selected_category]

    original_quantities = {}
    item_quantities = {}
    for item in cat_items:
        stock_entry = db.query(Stock).filter_by(
            location_id=st.session_state.current_loc_id,
            item_id=item.id,
            is_crate=False,
            storage_type=st.session_state.current_storage_type
        ).first()
        current_qty = stock_entry.quantity if stock_entry else 0
        original_quantities[item.id] = current_qty
        item_quantities[item.id] = current_qty

    category_total = sum(item_quantities.values())
    st.metric(f"Total {selected_category}", f"{category_total:,.0f}")

    changed_count = 0
    move_count = 0
    for row_start in range(0, len(cat_items), 3):
        cols = st.columns(3)
        for col_index, item in enumerate(cat_items[row_start:row_start + 3]):
            current_qty = item_quantities[item.id]
            state = "A surveiller" if current_qty < 100 else "OK"
            with cols[col_index]:
                st.markdown(f"""
                <div class="resource-card">
                    <div class="resource-head">
                        <img class="item-icon" src="{escape(item.icon_url or FALLBACK_ICON)}" />
                        <div>
                            <div class="resource-name">{escape(item.name_fr)}</div>
                            <div class="resource-state">{escape(selected_category)} / {state}</div>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                input_col, move_col = st.columns([2, 1])
                new_quantity = input_col.number_input(
                    "Quantite",
                    min_value=0,
                    step=1,
                    value=int(current_qty),
                    key=f"stock_card_{selected_category}_{st.session_state.current_loc_id}_{st.session_state.current_storage_type}_{item.id}",
                    label_visibility="collapsed"
                )
                with move_col.popover("Deplacer"):
                    destinations = [storage for storage in STORAGE_TYPES if storage != st.session_state.current_storage_type]
                    destination_storage = st.selectbox(
                        "Vers",
                        destinations,
                        format_func=lambda storage: STORAGE_LABELS.get(storage, storage),
                        key=f"move_dest_{selected_category}_{item.id}_{st.session_state.current_storage_type}"
                    )
                    move_quantity = st.number_input(
                        "Quantite a bouger",
                        min_value=0,
                        max_value=int(current_qty),
                        step=1,
                        value=0,
                        key=f"move_qty_{selected_category}_{item.id}_{st.session_state.current_storage_type}"
                    )
                    if st.button("Valider", key=f"move_btn_{selected_category}_{item.id}_{st.session_state.current_storage_type}"):
                        if move_stock(item.id, destination_storage, move_quantity):
                            move_count += 1
                            st.toast(f"{move_quantity} x {item.name_fr} deplace(s).")
                            st.rerun()
                        else:
                            st.error("Deplacement impossible.")
                if original_quantities.get(item.id) != int(new_quantity):
                    set_stock_quantity(item.id, new_quantity)
                    changed_count += 1
                    st.rerun()
    if changed_count:
        st.toast(f"{changed_count} quantite(s) mise(s) a jour.")

# ==========================================
# TAB 3: CRAFTING ENGINE
# ==========================================
with tab3:
    render_context_selector("production")
    st.header("Usines d'armement & installations")
    st.markdown(
        "<div class='section-callout'>Choisissez une installation, un module, puis lancez une production si les ressources sont disponibles dans le stockage actif en unites.</div>",
        unsafe_allow_html=True
    )
    col_fac, col_mod, col_rec = st.columns(3)
    
    facilities = db.query(Facility).order_by(Facility.name).all()
    facility_ids = [facility.id for facility in facilities]
    if "production_facility_id" not in st.session_state or st.session_state.production_facility_id not in facility_ids:
        st.session_state.production_facility_id = facility_ids[0] if facility_ids else None

    selected_facility_id = col_fac.selectbox(
        "Installation",
        facility_ids,
        key="production_facility_id",
        format_func=lambda facility_id: next(facility.name for facility in facilities if facility.id == facility_id)
    )
    selected_fac = db.get(Facility, selected_facility_id) if selected_facility_id else None
    
    if selected_fac:
        modules = db.query(Module).filter(Module.facility_id == selected_fac.id).order_by(Module.name).all()
        module_ids = [module.id for module in modules]
        if "production_module_id" not in st.session_state or st.session_state.production_module_id not in module_ids:
            st.session_state.production_module_id = module_ids[0] if module_ids else None

        selected_module_id = col_mod.selectbox(
            "Module d'extension",
            module_ids,
            key="production_module_id",
            format_func=lambda module_id: next(f"{module.name} ({module.power_mw} MW)" for module in modules if module.id == module_id)
        )
        selected_mod = db.get(Module, selected_module_id) if selected_module_id else None
        
        if selected_mod:
            recipes = db.query(Recipe).filter(Recipe.module_id == selected_mod.id).order_by(Recipe.id).all()
            recipe_ids = [recipe.id for recipe in recipes]
            if "production_recipe_id" not in st.session_state or st.session_state.production_recipe_id not in recipe_ids:
                st.session_state.production_recipe_id = recipe_ids[0] if recipe_ids else None
            
            def format_recipe(recipe_id):
                r = next(recipe for recipe in recipes if recipe.id == recipe_id)
                outs = json.loads(r.outputs)
                out_name_en = list(outs.keys())[0]
                item_obj = db.query(Item).filter_by(name_en=out_name_en).first()
                display_name = item_obj.name_fr if item_obj else out_name_en
                return f"{display_name} - {r.duration_sec}s"

            selected_recipe_id = col_rec.selectbox(
                "Ordre de production",
                recipe_ids,
                key="production_recipe_id",
                format_func=format_recipe
            )
            selected_rec = db.get(Recipe, selected_recipe_id) if selected_recipe_id else None
            
            if selected_rec:
                inputs = json.loads(selected_rec.inputs)
                outputs = json.loads(selected_rec.outputs)
                
                def render_flow_list(title, payload, sign):
                    rows_html = "".join(
                        f"""
                        <div class="flow-row">
                            <span class="flow-item">
                                <img src="{escape(item_icon(name_en))}" />
                                <strong>{escape(item_label_from_en(name_en))}</strong>
                            </span>
                            <span class="flow-qty">{sign}{qty:,.0f}</span>
                        </div>
                        """
                        for name_en, qty in payload.items()
                    )
                    st.markdown(
                        f"""
                        <div class="flow-card">
                            <div class="flow-title">{escape(title)}</div>
                            {rows_html}
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

                in_col, out_col, time_col = st.columns([2, 2, 1])
                with in_col:
                    render_flow_list("Ressources debitees", inputs, "-")
                with out_col:
                    render_flow_list("Materiel credite", outputs, "+")
                with time_col:
                    st.metric("Duree", f"{selected_rec.duration_sec}s")
                    st.metric("Puissance", f"{selected_mod.power_mw} MW")
                
                if st.button("Lancer l'ordre de production", type="primary"):
                    can_craft = True
                    for item_name, req_qty in inputs.items():
                        item_obj = db.query(Item).filter_by(name_en=item_name).first()
                        if item_obj:
                            stock = db.query(Stock).filter_by(
                                location_id=st.session_state.current_loc_id,
                                item_id=item_obj.id,
                                is_crate=False,
                                storage_type=st.session_state.current_storage_type
                            ).first()
                            if not stock or stock.quantity < req_qty:
                                can_craft = False
                                st.error(f"Ressource insuffisante: {item_obj.name_fr} (Requis: {req_qty})")
                                break
                        else:
                            can_craft = False
                            st.error(f"Item système '{item_name}' introuvable.")
                            break
                    
                    if can_craft:
                        progress = st.progress(0)
                        status = st.empty()
                        
                        sim_time = min(selected_rec.duration_sec, 5) 
                        for i in range(100):
                            time.sleep(sim_time / 100.0)
                            progress.progress(i + 1)
                            status.text(f"Fabrication en cours... {i+1}%")
                            
                        try:
                            for item_name, req_qty in inputs.items():
                                item_obj = db.query(Item).filter_by(name_en=item_name).first()
                                stock = db.query(Stock).filter_by(
                                    location_id=st.session_state.current_loc_id,
                                    item_id=item_obj.id,
                                    is_crate=False,
                                    storage_type=st.session_state.current_storage_type
                                ).first()
                                stock.quantity -= req_qty
                                
                            for item_name, out_qty in outputs.items():
                                item_obj = db.query(Item).filter_by(name_en=item_name).first()
                                stock = db.query(Stock).filter_by(
                                    location_id=st.session_state.current_loc_id,
                                    item_id=item_obj.id,
                                    is_crate=False,
                                    storage_type=st.session_state.current_storage_type
                                ).first()
                                if not stock:
                                    stock = Stock(
                                        location_id=st.session_state.current_loc_id,
                                        item_id=item_obj.id,
                                        is_crate=False,
                                        storage_type=st.session_state.current_storage_type,
                                        quantity=0
                                    )
                                    db.add(stock)
                                stock.quantity += out_qty
                                
                            db.commit()
                            status.text("✅ Ordre terminé et livré au stockpile.")
                            st.success("Inventaire mis à jour.")
                            time.sleep(1)
                            st.rerun()
                        except Exception as e:
                            db.rollback()
                            st.error(f"Erreur système: {e}")

# ==========================================
# TAB 4: ADMIN
# ==========================================
with tab4:
    st.header("Terminal logistique")
    st.markdown(
        "<div class='section-callout'>Outils globaux de base de donnees. Aucun contexte de region ou de stockage n'est applique ici.</div>",
        unsafe_allow_html=True
    )

    if "admin_panel" not in st.session_state:
        st.session_state.admin_panel = "icons"

    panel_cols = st.columns(3)
    if panel_cols[0].button("Corriger les icones", type="primary" if st.session_state.admin_panel == "icons" else "secondary"):
        st.session_state.admin_panel = "icons"
        st.rerun()
    if panel_cols[1].button("Ajouter une ressource", type="primary" if st.session_state.admin_panel == "items" else "secondary"):
        st.session_state.admin_panel = "items"
        st.rerun()
    if panel_cols[2].button("Ajouter une recette", type="primary" if st.session_state.admin_panel == "recipes" else "secondary"):
        st.session_state.admin_panel = "recipes"
        st.rerun()

    if st.session_state.admin_panel == "items":
        st.markdown("<div class='panel-block'>", unsafe_allow_html=True)
        st.subheader("Ajouter une ressource")
        with st.form("new_item"):
            n_en = st.text_input("Nom EN / systeme DB")
            n_fr = st.text_input("Nom FR / affichage")
            cat = st.selectbox("Categorie", ["Raw", "Refined", "Facility", "Ammo", "Weapon", "Uniform", "Vehicle"])
            stack = st.number_input("Stack Max", value=100)
            url = st.text_input("URL de l'image / Wiki Foxhole", value=FALLBACK_ICON)
            
            if st.form_submit_button("Ajouter à la BDD"):
                n_en_clean = n_en.strip()
                n_fr_clean = n_fr.strip() or n_en_clean
                if not n_en_clean:
                    st.error("Le nom EN est obligatoire.")
                elif not db.query(Item).filter_by(name_en=n_en_clean).first():
                    try:
                        db.add(Item(name_en=n_en_clean, name_fr=n_fr_clean, category=cat, stack_base=stack, icon_url=url))
                        db.commit()
                        st.success("Ressource ajoutée !")
                    except Exception as error:
                        db.rollback()
                        st.error(f"Impossible d'ajouter la ressource: {error}")
                else:
                    st.error("Cette ressource existe déjà.")
        st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state.admin_panel == "icons":
        st.markdown("<div class='panel-block'>", unsafe_allow_html=True)
        st.subheader("Corriger une icone")
        db.expire_all()
        editable_items = db.query(Item).order_by(Item.category, Item.name_fr).all()
        selected_item_id = st.selectbox(
            "Ressource",
            [item.id for item in editable_items],
            format_func=lambda item_id: next(
                f"{item.category} / {item.name_fr}" for item in editable_items if item.id == item_id
            )
        )
        selected_item = db.get(Item, selected_item_id)
        if selected_item:
            preview_col, form_col = st.columns([1, 3])
            preview_col.image(selected_item.icon_url or FALLBACK_ICON, width=72)
            with form_col.form("edit_icon"):
                new_icon_url = st.text_input("URL de l'icone", value=selected_item.icon_url or FALLBACK_ICON)
                new_name_fr = st.text_input("Nom FR", value=selected_item.name_fr)
                new_category = st.selectbox(
                    "Categorie",
                    ["Raw", "Refined", "Facility", "Ammo", "Weapon", "Uniform", "Vehicle"],
                    index=["Raw", "Refined", "Facility", "Ammo", "Weapon", "Uniform", "Vehicle"].index(selected_item.category)
                    if selected_item.category in ["Raw", "Refined", "Facility", "Ammo", "Weapon", "Uniform", "Vehicle"] else 0
                )
                if st.form_submit_button("Enregistrer les changements"):
                    try:
                        selected_item.icon_url = new_icon_url.strip() or FALLBACK_ICON
                        selected_item.name_fr = new_name_fr.strip() or selected_item.name_en
                        selected_item.category = new_category
                        db.commit()
                        db.refresh(selected_item)
                        db.expire_all()
                        st.success("Ressource mise a jour.")
                        time.sleep(0.4)
                        st.rerun()
                    except Exception as error:
                        db.rollback()
                        st.error(f"Impossible de mettre a jour la ressource: {error}")
        st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state.admin_panel == "recipes":
        st.markdown("<div class='panel-block'>", unsafe_allow_html=True)
        st.subheader("Ajouter une recette de fabrication")
        st.markdown("</div>", unsafe_allow_html=True)
        st.markdown("<div class='panel-block'>", unsafe_allow_html=True)
        recipe_facilities = db.query(Facility).order_by(Facility.name).all()
        recipe_items = db.query(Item).order_by(Item.category, Item.name_fr).all()
        item_options = [""] + [f"{item.name_fr} [{item.name_en}]" for item in recipe_items]
        label_to_name_en = {f"{item.name_fr} [{item.name_en}]": item.name_en for item in recipe_items}

        rec_fac_col, rec_mod_col = st.columns(2)
        recipe_facility = rec_fac_col.selectbox("Installation cible", recipe_facilities, format_func=lambda fac: fac.name)
        recipe_modules = db.query(Module).filter(Module.facility_id == recipe_facility.id).order_by(Module.name).all() if recipe_facility else []
        recipe_module = rec_mod_col.selectbox("Module cible", recipe_modules, format_func=lambda mod: f"{mod.name} ({mod.power_mw} MW)")

        def recipe_resource_row(kind, index):
            icon_col, item_col, qty_col = st.columns([0.35, 3, 0.9])
            selected_label = item_col.selectbox(
                "Ressource",
                item_options,
                key=f"recipe_{kind}_item_{index}",
                label_visibility="collapsed"
            )
            selected_name_en = label_to_name_en.get(selected_label)
            icon_col.image(item_icon(selected_name_en) if selected_name_en else FALLBACK_ICON, width=46)
            qty = qty_col.number_input(
                "Quantite",
                min_value=0,
                step=1,
                value=0,
                key=f"recipe_{kind}_qty_{index}",
                label_visibility="collapsed"
            )
            return selected_name_en, qty

        input_col, output_col = st.columns(2)
        with input_col:
            st.markdown("<strong>Ressources consommees</strong>", unsafe_allow_html=True)
            input_rows = [recipe_resource_row("input", index) for index in range(4)]

        with output_col:
            st.markdown("<strong>Ressources produites</strong>", unsafe_allow_html=True)
            output_rows = [recipe_resource_row("output", index) for index in range(3)]

        duration = st.number_input("Duree en secondes", value=60, min_value=1)

        if st.button("Ajouter la recette", type="primary"):
            parsed_inputs = {}
            parsed_outputs = {}

            for item_name_en, qty in input_rows:
                if item_name_en and qty > 0:
                    parsed_inputs[item_name_en] = int(qty)

            for item_name_en, qty in output_rows:
                if item_name_en and qty > 0:
                    parsed_outputs[item_name_en] = int(qty)

            if not recipe_module:
                st.error("Aucun module selectionne.")
            elif not parsed_inputs:
                st.error("Ajoute au moins une ressource consommee.")
            elif not parsed_outputs:
                st.error("Ajoute au moins une ressource produite.")
            else:
                try:
                    db.add(Recipe(
                        module_id=recipe_module.id,
                        inputs=json.dumps(parsed_inputs),
                        outputs=json.dumps(parsed_outputs),
                        duration_sec=int(duration)
                    ))
                    db.commit()
                    st.success("Recette ajoutee.")
                    time.sleep(0.4)
                    st.rerun()
                except Exception as error:
                    db.rollback()
                    st.error(f"Impossible d'ajouter la recette: {error}")
        st.markdown("</div>", unsafe_allow_html=True)
