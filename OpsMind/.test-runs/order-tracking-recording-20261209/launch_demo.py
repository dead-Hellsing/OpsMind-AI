"""Launch a disposable, offline-model OpsMind rehearsal from the prepared snapshot."""
import argparse
from contextlib import closing
from datetime import datetime
import os
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

import dotenv
import uvicorn

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--port', type=int, default=8001)
port = parser.parse_args().port

folder = Path(__file__).resolve().parent
project = folder.parents[1]
source = folder / 'recording.db'
session = folder / f"take-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:6]}.db"
with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as original:
    with closing(sqlite3.connect(session)) as copy:
        original.backup(copy)

# A recording can use the local planner and the labeled example without provider credentials.
for credential in ('OPENAI_API_KEY', 'GEMINI_API_KEY', 'PROBLEM_SOLVING_API_KEY', 'GOOGLE_API_KEY'):
    os.environ.pop(credential, None)
dotenv.load_dotenv = lambda *args, **kwargs: False
dotenv.dotenv_values = lambda *args, **kwargs: {}
os.environ['DATABASE_PATH'] = str(session)
sys.path.insert(0, str(project))

print(f'Recording database: {session}', flush=True)
uvicorn.run('web_api:app', host='127.0.0.1', port=port)
