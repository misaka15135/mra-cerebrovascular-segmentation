"""Bounded atomic publication despite temporary Windows read-sharing locks."""
import json
import os
import time
from pathlib import Path


def replace_file(source,target,timeout=2.):
    deadline=time.monotonic()+timeout;delay=.01
    while True:
        try:
            os.replace(source,target)
            return
        except OSError as error:
            if getattr(error,'winerror',None) not in {5,32,33} or time.monotonic()>=deadline:
                raise
            time.sleep(min(delay,max(0.,deadline-time.monotonic())))
            delay=min(.1,delay*2)


def save_json(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    replace_file(temporary,path)
