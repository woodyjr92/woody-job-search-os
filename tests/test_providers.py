import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from woody.providers import ModelSelector,ModelReviewer,greenhouse_feed
P=json.loads((Path(__file__).parents[1]/'examples/demo.json').read_text())
class Fake:
    def __init__(self,result):self.result=result;self.responses=self
    def create(self,**kwargs):return SimpleNamespace(output_text=self.result)

def test_model_selection_requires_approved_ids():
    assert ModelSelector(Fake('["E1"]'),'example')(P['jobs'][0],P['evidence'])==['E1']
    with pytest.raises(ValueError):ModelSelector(Fake('["E4"]'),'example')(P['jobs'][0],P['evidence'])

def test_model_critique_is_structured():
    c=ModelReviewer(Fake('{"pass":false,"findings":["Improve relevance"]}'),'example')
    assert c(P['jobs'][0],P['evidence'],['E1'])['pass'] is False

def test_feed_input_validation():
    with pytest.raises(ValueError):greenhouse_feed('https://bad.invalid')
