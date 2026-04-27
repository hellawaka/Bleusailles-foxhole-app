import json
import os
import shutil
import tempfile
from pathlib import Path
from sqlalchemy import create_engine, Column, Integer, String, Boolean, ForeignKey, text
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

APP_DIR = Path(__file__).resolve().parent

def resolve_db_path():
    local_db = APP_DIR / "foxhole_erp.db"
    if os.access(APP_DIR, os.W_OK) and (not local_db.exists() or os.access(local_db, os.W_OK)):
        return local_db

    fallback_db = Path(tempfile.gettempdir()) / "bleusailles_foxhole_erp.db"
    if not fallback_db.exists() and local_db.exists():
        shutil.copy2(local_db, fallback_db)
    return fallback_db

DB_PATH = resolve_db_path()
DB_URL = f"sqlite:///{DB_PATH}"
engine = create_engine(DB_URL, connect_args={"check_same_thread": False, "timeout": 15})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Location(Base):
    __tablename__ = "locations"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)

class Item(Base):
    __tablename__ = "items"
    id = Column(Integer, primary_key=True, index=True)
    name_en = Column(String, unique=True)
    name_fr = Column(String)
    category = Column(String)
    stack_base = Column(Integer)
    icon_url = Column(String) 

class Facility(Base):
    __tablename__ = "facilities"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True)

class Module(Base):
    __tablename__ = "modules"
    id = Column(Integer, primary_key=True, index=True)
    facility_id = Column(Integer, ForeignKey("facilities.id"))
    name = Column(String)
    power_mw = Column(Integer)
    facility = relationship("Facility", backref="modules")

class Recipe(Base):
    __tablename__ = "recipes"
    id = Column(Integer, primary_key=True, index=True)
    module_id = Column(Integer, ForeignKey("modules.id"))
    inputs = Column(String) 
    outputs = Column(String) 
    duration_sec = Column(Integer)
    module = relationship("Module", backref="recipes")

class Stock(Base):
    __tablename__ = "stocks"
    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id"))
    item_id = Column(Integer, ForeignKey("items.id"))
    quantity = Column(Integer, default=0)
    is_crate = Column(Boolean, default=False)
    storage_type = Column(String, default="Base")
    location = relationship("Location")
    item = relationship("Item")

def migrate_db_schema():
    with engine.begin() as conn:
        stock_columns = [row[1] for row in conn.execute(text("PRAGMA table_info(stocks)")).fetchall()]
        if "storage_type" not in stock_columns:
            conn.execute(text("ALTER TABLE stocks ADD COLUMN storage_type VARCHAR DEFAULT 'Base'"))
            conn.execute(text("UPDATE stocks SET storage_type = 'Base' WHERE storage_type IS NULL"))

def init_db():
    Base.metadata.create_all(bind=engine)
    migrate_db_schema()
    db = SessionLocal()
    
    # 37 Hexes from the initial prompt
    hexes = ["Acrithia", "Allod's Bight", "Ash Fields", "Basin Sionnach", "Callahan's Passage", 
             "Callum's Cape", "Clanshead Valley", "Endless Shore", "Farranac Coast", "Fisherman's Row", 
             "Godcrofts", "Great March", "Howl County", "Kalokai", "Loch Mór", "Marban Hollow", 
             "Morgen's Crossing", "Nevish Line", "Origin", "Reaching Trail", "Red River", 
             "Shackled Chasm", "Speaking Woods", "Stonecradle", "Tempest Island", "Terminus", 
             "The Drowned Vale", "The Fingers", "The Heartlands", "The Linn of Mercy", 
             "The Moors", "The Oarbreaker Isles", "Weathered Expanse", "Westgate"]
    
    if not db.query(Location).first():
        for h in hexes:
            db.add(Location(name=h))
        db.commit()

    if not os.path.exists("foxhole_data.json"):
        print("Erreur: foxhole_data.json introuvable.")
        return

    with open("foxhole_data.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    if not db.query(Item).first():
        for item in data.get("items", []):
            db.add(Item(
                name_en=item["name_en"],
                name_fr=item.get("name_fr", item["name_en"]),
                category=item["category"],
                stack_base=item["stack"],
                icon_url=item.get("icon_url", "https://foxhole.wiki.gg/images/8/87/CrateIcon.png")
            ))
        db.commit()

    if not db.query(Facility).first():
        for fac_data in data.get("facilities", []):
            fac = Facility(name=fac_data["name"])
            db.add(fac)
            db.commit()
            db.refresh(fac)
            for mod_data in fac_data.get("modules", []):
                mod = Module(facility_id=fac.id, name=mod_data["name"], power_mw=mod_data["power_mw"])
                db.add(mod)
                db.commit()
                db.refresh(mod)
                for rec_data in mod_data.get("recipes", []):
                    rec = Recipe(module_id=mod.id, inputs=json.dumps(rec_data["inputs"]), outputs=json.dumps(rec_data["outputs"]), duration_sec=rec_data["duration_sec"])
                    db.add(rec)
        db.commit()
    db.close()
    print("DB V3 (Foxhole Theme & VF Complète) initialisée !")

if __name__ == "__main__":
    init_db()
