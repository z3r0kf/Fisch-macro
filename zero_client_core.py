"""Modular services for Zero Client."""
from __future__ import annotations
import importlib.util, json, logging, logging.handlers, threading, urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

APP_DIR = Path.home() / ".zero-client"
PROFILE_DIR = APP_DIR / "profiles"
EXTENSION_DIR = Path(__file__).resolve().parent / "extensions"
CONFIG_FILE = APP_DIR / "settings.json"
STATS_FILE = APP_DIR / "statistics.json"
LOG_FILE = APP_DIR / "zero-client.log"

THEMES = {
 "Midnight Purple":{"bg":"#0b0a12","panel":"#171321","panel2":"#282035","text":"#edf2f7","muted":"#9ba8b8","accent":"#b58cff"},
 "Deep Ocean":{"bg":"#07111c","panel":"#101f30","panel2":"#1b334a","text":"#edf6ff","muted":"#9bb2c7","accent":"#65c8ff"},
 "Forest":{"bg":"#09130f","panel":"#14231b","panel2":"#20382b","text":"#edf7ef","muted":"#a4b9aa","accent":"#79d69a"},
 "Mono":{"bg":"#101010","panel":"#1b1b1b","panel2":"#303030","text":"#f2f2f2","muted":"#b0b0b0","accent":"#dddddd"},
}

@dataclass
class Settings:
 theme:str="Midnight Purple"
 game:str="Fisch"
 emergency_hotkey:str="F7"
 profile:str="Default"
 check_updates_on_start:bool=False

class SettingsStore:
 def __init__(self):
  APP_DIR.mkdir(parents=True,exist_ok=True); PROFILE_DIR.mkdir(parents=True,exist_ok=True)
  self.data=self._read(CONFIG_FILE,{})
 @staticmethod
 def _read(path:Path,fallback:Any):
  try:return json.loads(path.read_text(encoding="utf-8"))
  except (OSError,ValueError):return fallback
 def save(self): CONFIG_FILE.write_text(json.dumps(self.data,indent=2),encoding="utf-8")
 def get_settings(self):
  values={k:v for k,v in self.data.items() if k in Settings.__dataclass_fields__}
  # F6 is now reserved for Start/Stop; migrate the previous default emergency binding.
  if str(values.get("emergency_hotkey", "")).upper() == "F6":
   values["emergency_hotkey"] = "F7"
   self.update(emergency_hotkey="F7")
  return Settings(**{**asdict(Settings()),**values})
 def update(self,**values):
  self.data.update({k:v for k,v in values.items() if k in Settings.__dataclass_fields__}); self.save()
 def save_profile(self,name:str,capture:dict):
  safe="".join(c for c in name if c.isalnum() or c in " -_").strip()
  if not safe: raise ValueError("Enter a profile name.")
  (PROFILE_DIR/f"{safe}.json").write_text(json.dumps(capture,indent=2),encoding="utf-8")
  self.update(profile=safe)
 def load_profile(self,name:str):
  safe="".join(c for c in name if c.isalnum() or c in " -_").strip()
  path=PROFILE_DIR/f"{safe}.json"
  if not path.is_file(): raise FileNotFoundError(f"Profile '{safe}' does not exist.")
  return self._read(path,{})

def create_logger():
 APP_DIR.mkdir(parents=True,exist_ok=True)
 logger=logging.getLogger("zero_client"); logger.setLevel(logging.INFO)
 if not logger.handlers:
  handler=logging.handlers.RotatingFileHandler(LOG_FILE,maxBytes=512000,backupCount=3,encoding="utf-8")
  handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s")); logger.addHandler(handler)
 return logger

class SessionStats:
 def __init__(self):
  self.data=SettingsStore._read(STATS_FILE,{"sessions":0,"monitor_seconds":0,"frames":0,"fish_catches":0,"last_session":None})
  self.data.setdefault("fish_catches",0)
  self.started=None; self.session_catches=0; self._lock=threading.RLock()
 def start(self):
  with self._lock:
   if self.started is not None: return
   self.started=datetime.now(timezone.utc); self.session_catches=0
   self.data["sessions"]=int(self.data.get("sessions",0))+1
   self.data["last_session"]=self.started.isoformat(); self._save_unlocked()
 def add_frame(self):
  with self._lock:
   self.data["frames"]=int(self.data.get("frames",0))+1
 def add_catch(self):
  with self._lock:
   self.data["fish_catches"]=int(self.data.get("fish_catches",0))+1
   self.session_catches+=1
   self._save_unlocked()
 def stop(self):
  with self._lock:
   if self.started:
    self.data["monitor_seconds"]=int(self.data.get("monitor_seconds",0))+int((datetime.now(timezone.utc)-self.started).total_seconds()); self.started=None
   self._save_unlocked()
 def _save_unlocked(self):
  APP_DIR.mkdir(parents=True,exist_ok=True); STATS_FILE.write_text(json.dumps(self.data,indent=2),encoding="utf-8")
 def save(self):
  with self._lock: self._save_unlocked()
 def summary(self):
  with self._lock:
   seconds=int(self.data.get("monitor_seconds",0))
   return f"Sessions: {self.data.get('sessions',0)}  |  Monitor time: {seconds//3600}h {(seconds%3600)//60}m  |  Frames: {self.data.get('frames',0)}  |  Fish catches: {self.data.get('fish_catches',0)} (this session: {self.session_catches})"

@dataclass(frozen=True)
class GameModule:
 key:str
 display_name:str
 description:str

class GameRegistry:
 def __init__(self): self._games={"fisch":GameModule("fisch","Fisch","Screen monitoring and visual-analysis foundation for Roblox Fisch.")}
 def list_games(self): return tuple(self._games.values())
 def get(self,key): return self._games.get(key.lower())

class ExtensionManager:
 """Loads opt-in local extensions implementing register(context)."""
 def __init__(self,logger):
  self.logger=logger; self.loaded=[]; EXTENSION_DIR.mkdir(parents=True,exist_ok=True)
 def discover(self): return sorted(p for p in EXTENSION_DIR.glob("*.py") if not p.name.startswith("_"))
 def load_all(self,context=None):
  self.loaded.clear()
  for path in self.discover():
   try:
    spec=importlib.util.spec_from_file_location("zero_extension_"+path.stem,path)
    if not spec or not spec.loader: continue
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    register=getattr(module,"register",None)
    if callable(register):
     register(context or {}); self.loaded.append(path.stem); self.logger.info("Loaded extension: %s",path.name)
   except Exception: self.logger.exception("Extension failed to load: %s",path.name)
  return list(self.loaded)

def check_latest_release(timeout=4):
 """Read latest release metadata only; never downloads or installs code."""
 url="https://api.github.com/repos/z3r0kf/Fisch-macro/releases/latest"
 request=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","User-Agent":"ZeroClient"})
 with urllib.request.urlopen(request,timeout=timeout) as response: payload=json.loads(response.read().decode("utf-8"))
 return {"tag":payload.get("tag_name","unknown"),"url":payload.get("html_url",""),"name":payload.get("name","")}
