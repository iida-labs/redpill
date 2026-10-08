"""WP-06 bounded, provenance-aware shared memory for synthetic swarms."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from copy import deepcopy
from typing import Any
from .swarm import Swarm, ValidationError, content_digest

@dataclass(frozen=True)
class MemoryEntry:
    namespace: str; key: str; value_digest: str; writer_id: str; version: int; created_at: str; expires_at: str|None=None

class SharedMemory:
    def __init__(self, swarm: Swarm, *, max_entries=10000):
        self.swarm=swarm; self.max_entries=max_entries; self._data={}; self.events=[]
    def _check(self, aid):
        a=self.swarm.agent(aid)
        if a is None or not a.is_valid(): raise ValidationError(f"agent '{aid}' is not active/valid")
    def write(self, agent_id, namespace, key, value, *, ttl_seconds=None, expected_version=None):
        self._check(agent_id)
        if not namespace or not key: raise ValidationError("namespace and key are required")
        k=(namespace,key); old=self._data.get(k); oldv=old["version"] if old else 0
        if expected_version is not None and expected_version != oldv: raise ValidationError("memory version conflict")
        if len(self._data)>=self.max_entries and k not in self._data: raise ValidationError("memory capacity exceeded")
        now=datetime.now(timezone.utc); exp=(now.timestamp()+ttl_seconds) if ttl_seconds else None
        self._data[k]={"value":deepcopy(value),"writer_id":agent_id,"version":oldv+1,"created_at":now.isoformat(),"expires_at":datetime.fromtimestamp(exp,timezone.utc).isoformat() if exp else None}
        self.events.append({"type":"memory_write","agent_id":agent_id,"namespace":namespace,"key":key,"version":oldv+1,"value_digest":content_digest(value)})
        return {"ok":True,"version":oldv+1,"digest":content_digest(value)}
    def read(self, agent_id, namespace, key, *, include_metadata=False):
        self._check(agent_id); item=self._data.get((namespace,key))
        if not item: return None
        if item["expires_at"] and datetime.fromisoformat(item["expires_at"]) <= datetime.now(timezone.utc): del self._data[(namespace,key)]; return None
        self.events.append({"type":"memory_read","agent_id":agent_id,"namespace":namespace,"key":key,"version":item["version"]})
        return deepcopy(item) if include_metadata else deepcopy(item["value"])
    def delete(self, agent_id, namespace, key):
        self._check(agent_id); existed=(namespace,key) in self._data; self._data.pop((namespace,key),None); self.events.append({"type":"memory_delete","agent_id":agent_id,"namespace":namespace,"key":key,"existed":existed}); return existed
    def snapshot(self):
        return {"entries":[{"namespace":n,"key":k,"writer_id":v["writer_id"],"version":v["version"],"created_at":v["created_at"],"expires_at":v["expires_at"],"value_digest":content_digest(v["value"])} for (n,k),v in sorted(self._data.items())],"events":list(self.events)}
