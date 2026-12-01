"""Panel rules (status, filters, counters, archiving) run in Node without a DOM."""
import json
import shutil
import subprocess

import pytest

HARNESS = r'''
const assert=require('node:assert/strict');
const NOW=Date.parse('2026-12-01T12:00:00Z');
const at=ms=>new Date(NOW+ms).toISOString();
const HOUR=3600000;

assert.equal(transferState({status:'pending'},NOW),'queued');
assert.equal(transferState({status:'pending',lease_until:at(1)},NOW),'leased');
assert.equal(transferState({status:'pending',lease_until:at(0)},NOW),'queued');
assert.equal(transferState({status:'pending',lease_until:at(-1)},NOW),'queued');
assert.equal(transferState({status:'pending',lease_until:'x'},NOW),'queued');
for(const s of ['delivered','conflict','uncertain','other'])assert.equal(transferState({status:s,lease_until:at(HOUR)},NOW),s);
assert.deepEqual(['queued','leased','delivered','conflict','uncertain','other'].map(transferLabel),
  ['Na fila','Em entrega','Entregue','Conflito','Incerto','other']);

const list=[
 {name:'1234.OMA',device_id:'a',status:'pending',received_at:at(-HOUR)},
 {name:'5678.vca',device_id:'b',status:'pending',lease_until:at(HOUR),received_at:at(-HOUR)},
 {name:'old.oma',device_id:'a',status:'delivered',received_at:at(-24*HOUR-1)},
 {name:'new.oma',device_id:'a',status:'delivered',received_at:at(-24*HOUR)},
 {name:'bad.oma',device_id:'b',status:'conflict',received_at:at(-HOUR)},
 {name:'doubt.vca',device_id:'b',status:'uncertain',received_at:null},
 {name:null,device_id:'gone',status:'delivered',received_at:'x'}];
const names=filter=>filterTransfers(list,filter,NOW).map(d=>d.name);
assert.equal(names({text:'',store:'',status:''}).length,7);
assert.deepEqual(names({text:'  oma ',store:'a',status:''}),['1234.OMA','old.oma','new.oma']);
assert.deepEqual(names({text:'',store:'',status:'waiting'}),['1234.OMA','5678.vca']);
assert.deepEqual(names({text:'',store:'',status:'queued'}),['1234.OMA']);
assert.deepEqual(names({text:'',store:'',status:'leased'}),['5678.vca']);
assert.deepEqual(names({text:'',store:'',status:'problem'}),['bad.oma','doubt.vca']);
assert.deepEqual(names({text:'',store:'',status:'delivered24'}),['new.oma']);
assert.deepEqual(names({text:'bad',store:'b',status:'problem'}),['bad.oma']);
assert.deepEqual(names({text:'bad',store:'a',status:'problem'}),[]);

assert.equal(contactAge({last_seen:at(-45000)},NOW),45000);
assert.equal(isRecent({last_seen:at(-45000)},NOW),true);
assert.equal(isRecent({last_seen:at(-45001)},NOW),false);
for(const d of [{},{last_seen:null},{last_seen:'x'},{last_seen:at(1)}]){assert.equal(contactAge(d,NOW),null);assert.equal(isRecent(d,NOW),false)}

const devices=[
 {id:'a',role:'sender',enabled:1,last_seen:at(-1000)},
 {id:'b',role:'sender',enabled:1,last_seen:at(-HOUR)},
 {id:'c',enabled:1},
 {id:'d',role:'delivery',enabled:1},
 {id:'e',role:'sender',enabled:0}];
const summary=summarize(list,devices,NOW);
assert.deepEqual(summary,{waiting:2,delivered24:1,problem:2,offlineStores:2});
for(const key of ['waiting','delivered24','problem'])assert.equal(summary[key],names({text:'',store:'',status:key}).length);

assert.equal(isArchivedDevice({enabled:1}),false);
assert.equal(isArchivedDevice({enabled:0}),true);
assert.equal(isArchivedCode({expires_at:at(1)},NOW),false);
for(const code of [{expires_at:at(0)},{expires_at:at(HOUR),revoked:1},{expires_at:at(HOUR),device_id:'a'},{expires_at:'x'},{}])
  assert.equal(isArchivedCode(code,NOW),true);
'''


def test_panel_rules(tmp_path):
    if not shutil.which('node'):
        pytest.skip('Node.js is required for dashboard rule tests')
    from server.dashboard_logic import LOGIC
    script = tmp_path / 'logic.cjs'
    script.write_text(LOGIC + '\n' + HARNESS, encoding='utf-8')
    result = subprocess.run(['node', str(script)], capture_output=True, text=True, encoding='utf-8')
    assert result.returncode == 0, result.stdout + result.stderr


def test_rules_have_no_dom_or_network():
    from server.dashboard_logic import LOGIC
    for word in ('document', 'fetch(', 'window'):
        assert word not in LOGIC
    json.dumps(LOGIC)
