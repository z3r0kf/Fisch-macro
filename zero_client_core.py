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
VERSION = "0.1.0"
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
 username:str="Z3R0F"
 always_on_top:bool=False
 rod_hotbar_key:str="1"
 cast_hold_ms:int=4000
 shake_delay_ms:int=150
 reel_sensitivity:int=70
 delay_between_casts_ms:int=1000
 colour_tolerance:int=0
 reel_response_timeout_ms:int=350
 post_catch_delay_ms:int=1000
 reel_minigame:bool=False  # off: the game reels the fish in by itself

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
  self.data=SettingsStore._read(STATS_FILE,{
   "sessions":0,"monitor_seconds":0,"frames":0,"fish_catches":0,
   "fish_losses":0,"daily_outcomes":{},"outcome_events":[],"last_session":None})
  self.data.setdefault("fish_catches",0)
  self.data.setdefault("fish_losses",0)
  self.data.setdefault("daily_outcomes",{})
  self.data.setdefault("outcome_events",[])
  self.data.setdefault("fishing_seconds", 0)
  if self.data.get("fishing_started_at"):
   self.data["fishing_started_at"] = None
  self.started=None; self.session_catches=0; self.session_losses=0
  self._lock=threading.RLock()
 def start(self):
  with self._lock:
   if self.started is not None: return
   self.started=datetime.now(timezone.utc); self.session_catches=0; self.session_losses=0
   self.data["sessions"]=int(self.data.get("sessions",0))+1
   self.data["last_session"]=self.started.isoformat(); self._save_unlocked()
 def add_frame(self):
  with self._lock:
   self.data["frames"]=int(self.data.get("frames",0))+1
 def record_outcome(self,outcome:str,event_id:str|None=None,occurred_at:datetime|None=None):
  outcome=str(outcome).strip().lower()
  if outcome not in {"caught","lost"}: raise ValueError("Outcome must be 'caught' or 'lost'.")
  with self._lock:
   if event_id:
    known={str(item.get("event_id")) for item in self.data["outcome_events"] if item.get("event_id")}
    if str(event_id) in known: return False
   stamp=occurred_at or datetime.now().astimezone()
   local_day=stamp.astimezone().date().isoformat() if stamp.tzinfo else stamp.date().isoformat()
   daily=self.data["daily_outcomes"].setdefault(local_day,{"caught":0,"lost":0})
   daily[outcome]=int(daily.get(outcome,0))+1
   key="fish_catches" if outcome=="caught" else "fish_losses"
   self.data[key]=int(self.data.get(key,0))+1
   if outcome=="caught": self.session_catches+=1
   else: self.session_losses+=1
   self.data["outcome_events"].append({
    "event_id":str(event_id) if event_id else None,
    "outcome":outcome,"timestamp":stamp.isoformat(),"local_day":local_day})
   self.data["outcome_events"]=self.data["outcome_events"][-2000:]
   self._save_unlocked()
   return True
 def add_catch(self):
  return self.record_outcome("caught")
 def add_loss(self):
  return self.record_outcome("lost")
 def today_outcomes(self,day=None):
  with self._lock:
   key=day or datetime.now().astimezone().date().isoformat()
   value=self.data["daily_outcomes"].get(key,{})
   return {"caught":int(value.get("caught",0)),"lost":int(value.get("lost",0))}
 def success_rate(self):
  with self._lock:
   caught=int(self.data.get("fish_catches",0)); lost=int(self.data.get("fish_losses",0))
   total=caught+lost
   return (caught/total*100.0) if total else 0.0
 def start_fishing(self):
  with self._lock:
   if self.data.get("fishing_started_at") is None:
    self.data["fishing_started_at"] = datetime.now(timezone.utc).isoformat()
    self._save_unlocked()
 def stop_fishing(self):
  with self._lock:
   started = self.data.get("fishing_started_at")
   if started:
    try:
     began = datetime.fromisoformat(started)
     if began.tzinfo is None: began = began.replace(tzinfo=timezone.utc)
     elapsed = max(0, int((datetime.now(timezone.utc)-began.astimezone(timezone.utc)).total_seconds()))
     self.data["fishing_seconds"] = int(self.data.get("fishing_seconds", 0)) + elapsed
    except (TypeError, ValueError):
     pass
    self.data["fishing_started_at"] = None
   self._save_unlocked()
 def current_fishing_seconds(self):
  with self._lock:
   total = int(self.data.get("fishing_seconds", 0))
   started = self.data.get("fishing_started_at")
   if started:
    try:
     began = datetime.fromisoformat(started)
     if began.tzinfo is None: began = began.replace(tzinfo=timezone.utc)
     total += max(0, int((datetime.now(timezone.utc)-began.astimezone(timezone.utc)).total_seconds()))
    except (TypeError, ValueError):
     pass
   return total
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
   total=int(self.data.get("fish_catches",0))+int(self.data.get("fish_losses",0))
   rate=(int(self.data.get("fish_catches",0))/total*100) if total else 0
   return f"Sessions: {self.data.get('sessions',0)}  |  Monitor time: {seconds//3600}h {(seconds%3600)//60}m  |  Frames: {self.data.get('frames',0)}  |  Fish catches: {self.data.get('fish_catches',0)}  |  Lost: {self.data.get('fish_losses',0)}  |  Success: {rate:.1f}% (this session: {self.session_catches} caught, {self.session_losses} lost)"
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
