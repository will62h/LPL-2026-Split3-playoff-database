from pathlib import Path
import re
import json
import importlib
import xml.etree.ElementTree as ET
from urllib.parse import unquote
import pandas as pd
import pytest
import sqlglot
from streamlit.testing.v1 import AppTest
from research.phase1 import cid,unique
from research.analysis import availability


def test_identity():
    assert cid("  A’B  ")==cid("a'b")
    assert cid('Alpha')!=cid('Beta')
    with pytest.raises(ValueError):
        cid('  ')
    with pytest.raises(ValueError):
        unique(['same','same'],lambda x:x)


def sample():
    return pd.DataFrame([(1,1,1,1,'ban','B'),(1,1,2,2,'pick','A'),
                         (1,2,1,1,'pick','B'),(2,3,1,1,'pick','A')],
                         columns='series game_id step team_id action_kind champion'.split())


def test_prior_picks_and_ban_reset():
    acts=sample()
    locks=pd.DataFrame({'game':[1,2,3],'step':[2,1,1]})
    choices=availability(acts,locks)
    assert choices.groupby('game').champion.apply(list).to_dict()=={1:['A'],2:['B'],3:['A','B']}
    assert choices.chosen.sum()==3


def test_illegal_repick():
    acts=sample()
    acts.loc[2,'champion']='A'
    with pytest.raises(ValueError,match='scenario conflict'):
        availability(acts,pd.DataFrame({'game':[2],'step':[1]}))


def test_sql():
    paths=[Path('sql/01_create_tables.sql'),Path('sql/04_create_views.sql'),*Path('sql/migrations').glob('*.sql')]
    statements=[q for f in paths for q in sqlglot.parse(f.read_text(encoding='utf8'),read='mysql') if q]
    for kind in ('TABLE','VIEW'):
        assert sum(isinstance(q,sqlglot.exp.Create) and q.kind==kind for q in statements)==12


def test_docs():
    for doc in Path('.').rglob('*.md'):
        if any(i.startswith('.') for i in doc.parts):continue
        for href in re.findall(r'\]\(([^)\n]+)\)',doc.read_text(encoding='utf8')):
            if href.startswith(('https://','#')):continue
            dst=(doc.parent/unquote(href.split('#')[0])).resolve()
            assert dst.is_relative_to(Path.cwd()) and dst.exists(),(doc,href)


def test_images():
    assert not list(Path('assets').rglob('*.png'))
    assert Path('assets/architecture/pipeline.svg').is_file()
    for f in Path('assets').rglob('*.svg'):
        assert ET.parse(f).getroot().tag.endswith('svg')


def test_imports_and_manifest():
    for name in ('analysis','advanced','meta51','dashboard','desk45','schema_check','check45','phase4','phase45'):
        importlib.import_module('research.'+name)
    files=json.loads(Path('scripts/inputs.json').read_text())
    assert len(files)==23 and all(re.fullmatch('[a-f0-9]{64}',d) for d in files.values())


def test_no_data_preview():
    from unittest.mock import patch
    with patch('research.dashboard.sources',return_value={'missing':Path('missing.preview.file')}):
        a=AppTest.from_file(str(Path('app.py').resolve()),default_timeout=30).run()
        assert not a.exception and 'Local review' in a.info[0].value
        a.toggle[0].set_value(False).run()
        assert not a.exception and '授权数据' in a.info[0].value
