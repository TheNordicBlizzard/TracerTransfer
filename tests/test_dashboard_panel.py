"""The new panel, executed in Node against a tiny synthetic DOM (no network, no browser)."""
import json
import shutil
import subprocess
from html.parser import HTMLParser

import pytest

from server.dashboard import HTML

HARNESS = r'''
const vm=require('node:vm'),assert=require('node:assert/strict');
class Element {
 constructor(tag='div'){this.tagName=tag;this.children=[];this.textContent='';this.value='';this.hidden=false;this.disabled=false;this.checked=false}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(...nodes){
  const removed=this.children.flatMap(function all(n){return typeof n==='string'?[]:[n,...n.children.flatMap(all)]});
  if(removed.includes(document.activeElement)&&!nodes.includes(document.activeElement))document.activeElement=null;
  this.children=nodes;this.textContent='';
 }
 setAttribute(key,value){this[key]=value}
 focus(){document.activeElement=this}
}
// Elements start with the `hidden` attribute the shipped markup gives them.
const nodes=new Proxy({},{get:(store,id)=>store[id]||=Object.assign(new Element(),{hidden:HIDDEN.includes(id)})});
const document={getElementById:id=>nodes[id],createElement:tag=>new Element(tag),activeElement:null};
const walk=node=>[node,...node.children.flatMap(child=>typeof child==='string'?[]:walk(child))];
const text=node=>[node.textContent,...node.children.map(child=>typeof child==='string'?child:text(child))].join(' ');
const buttons=(id,label)=>walk(nodes[id]).filter(n=>n.tagName==='button'&&(label===undefined||n.textContent===label));
const iso=ms=>new Date(Date.now()+ms).toISOString();
const EVIL='<script>alert(1)</script>';
let role='admin',unauthorized=false,copied=null,clipboardFails=false,releaseCode=null;
const requests=[];
const status={delivery_mode:'queued',maintenance:{health_ok:true,space_ok:true,backup_ok:true},files:[],
 devices:[
  {id:'s1',name:'Loja 01',role:'sender',enabled:1,last_seen:iso(-1000),pending:0,version:'0.1.7'},
  {id:'s2',name:EVIL,role:'sender',enabled:1,last_seen:iso(-3600000),pending:2,error:'falha'},
  {id:'s3',name:'Loja Antiga',role:'sender',enabled:0,last_seen:null,pending:0},
  {id:'d1',name:'Laboratorio',role:'delivery',enabled:1,last_seen:'x',pending:0}],
 deliveries:[
  {receipt_id:'r1',name:'1234.oma',device_id:'s1',status:'delivered',size:2048,received_at:iso(-1000),sha256:'sha-one'},
  {receipt_id:'r2',name:EVIL+'.vca',device_id:'s2',status:'conflict',error:'destination_exists',size:10,received_at:iso(-2000),sha256:'sha-two'},
  {receipt_id:'r3',name:'9012.oma',device_id:'s3',status:'pending',lease_until:iso(60000),size:null,received_at:null,sha256:'sha-three'},
  {receipt_id:'r4',name:'7777.oma',device_id:'ghost',status:'uncertain',size:5,received_at:'not a date',sha256:'sha-four'}]};
const activations=[
 {id:'a-free',name:'Nova loja',role:'sender',expires_at:iso(3600000)},
 {id:'a-used',name:'Usado',role:'sender',expires_at:iso(3600000),device_id:'s1'},
 {id:'a-revoked',name:'Cancelado',role:'delivery',expires_at:iso(3600000),revoked:1},
 {id:'a-old',name:'Vencido',role:'sender',expires_at:iso(-1000)}];
const reply=data=>({ok:true,status:200,json:async()=>data});
const context=vm.createContext({document,console,Date,Error,JSON,Set,Map,Number,String,Boolean,Math,encodeURIComponent,setInterval(){},
 navigator:{clipboard:{writeText:async value=>{if(clipboardFails)throw Error('denied');copied=value}}},
 fetch:async(path,options)=>{
  requests.push({path,method:options.method,body:options.body?JSON.parse(options.body):null});
  if(unauthorized)return {ok:false,status:401,json:async()=>({detail:'x'})};
  if(path==='/api/login')return reply({token:'synthetic',role});
  if(path==='/api/me')return reply({role,username:'synthetic'});
  if(path==='/api/users')return reply([]);
  if(path==='/api/activations'){
   if(options.method==='POST'){if(releaseCode)await releaseCode;return reply({code:'TT-ONE-TIME',role:'delivery',expires_at:iso(3600000)})}
   return reply(activations);
  }
  if(path==='/api/status')return reply(role==='admin'?status:{...status,deliveries:[]});
  return reply({ok:true});
 }});
vm.runInContext(SOURCE,context);
const run=code=>vm.runInContext(code,context);
const submit={preventDefault(){}};
const login=async()=>{nodes.username.value='u';nodes.password.value='p';await nodes.loginform.onsubmit(submit)};
const openAndCreate=async()=>{nodes.activatebutton.onclick();nodes.devicename.value='Nova';nodes.activationrole.value='delivery';nodes.activationhours.value='24';await nodes.deviceform.onsubmit(submit)};
const shown=id=>!nodes[id].hidden;
(async()=>{
 await login();
 // Home for the admin.
 assert.ok(shown('transferssection'));assert.ok(!shown('devicessection'));assert.ok(!shown('systemsection'));
 assert.ok(shown('activatebutton'));assert.equal(nodes.tabtransfers['aria-current'],'page');
 // Counters.
 assert.equal(nodes.kpiqueuevalue.textContent,'1');assert.equal(nodes.kpideliveredvalue.textContent,'1');
 assert.equal(nodes.kpiproblemvalue.textContent,'2');assert.equal(nodes.kpiofflinevalue.textContent,'1');
 let table=text(nodes.deliveries);
 for(const part of ['✔ Entregue','▲ Conflito','◔ Em entrega','? Incerto','Loja 01','Loja Antiga','2,0 KB','ghost'])assert.ok(table.includes(part),part);
 // Review focus 2: hostile names are only text.
 assert.ok(table.includes(EVIL+'.vca'));
 // Review focus 3: bad dates and unknown devices never break the screen.
 assert.doesNotMatch(table,/Invalid Date|NaN|undefined|null/);
 assert.match(nodes.deliverysummary.textContent,/4 de 4/);assert.match(nodes.deliverysummary.textContent,/1\.000/);
 assert.doesNotMatch(table,/sha-one/);
 // Row detail.
 let toggle=buttons('deliveries')[0];assert.equal(toggle['aria-expanded'],'false');
 toggle.focus();
 await toggle.onclick();
 assert.equal(document.activeElement,buttons('deliveries')[0],'focus stays on the detail button');
 assert.match(text(nodes.deliveries),/sha-one/);assert.match(text(nodes.deliveries),/r1/);
 assert.equal(buttons('deliveries')[0]['aria-expanded'],'true');
 // Search, filters and counters as shortcuts.
 nodes.search.value=' 1234 ';nodes.search.oninput();
 assert.match(text(nodes.deliveries),/1234\.oma/);assert.doesNotMatch(text(nodes.deliveries),/9012\.oma/);
 assert.match(nodes.deliverysummary.textContent,/1 de 4/);
 // Review focus 1: a refresh with unchanged data keeps filters, the open row and the same nodes.
 const grid=nodes.deliveries.children[0],focused=buttons('deliveries')[0],storeOptions=nodes.storefilter.children;
 focused.focus();
 await run('refresh()');
 assert.equal(nodes.deliveries.children[0],grid);assert.equal(document.activeElement,focused);
 assert.equal(nodes.search.value,' 1234 ');assert.equal(nodes.storefilter.children,storeOptions);
 assert.match(text(nodes.deliveries),/sha-one/);
 nodes.search.value='';nodes.search.oninput();
 nodes.storefilter.value='s2';nodes.storefilter.onchange();
 assert.match(nodes.deliverysummary.textContent,/1 de 4/);
 await run('refresh()');assert.equal(nodes.storefilter.value,'s2');
 nodes.storefilter.value='';nodes.kpiproblem.onclick();
 assert.equal(nodes.statusfilter.value,'problem');assert.match(nodes.deliverysummary.textContent,/2 de 4/);
 nodes.kpiqueue.onclick();assert.equal(nodes.statusfilter.value,'waiting');
 nodes.kpidelivered.onclick();assert.equal(nodes.statusfilter.value,'delivered24');
 nodes.kpioffline.onclick();assert.ok(shown('devicessection'));
 // Devices: version, archived and two-step revoke.
 table=text(nodes.devices);
 for(const part of ['Loja 01','0.1.7','● Contato recente','Sem contato há 1 h','Sem contato registrado','Loja','Laboratório','falha'])assert.ok(table.includes(part),part);
 assert.doesNotMatch(table,/Loja Antiga/);
 assert.ok(walk(nodes.devices).some(n=>n.textContent==='—'&&n.title==='anterior à 0.1.7 ou ainda sem contato'));
 assert.match(text(nodes.activations),/Nova loja/);assert.doesNotMatch(text(nodes.activations),/Usado|Cancelado|Vencido/);
 nodes.showarchived.checked=true;nodes.showarchived.onchange();
 assert.match(text(nodes.devices),/Loja Antiga/);
 for(const part of ['Usado','Revogado','Expirado','Disponível'])assert.ok(text(nodes.activations).includes(part),part);
 // Only a code that can still be used offers revocation.
 assert.equal(buttons('activations','Revogar').length,1);
 nodes.showarchived.checked=false;nodes.showarchived.onchange();
 const deletes=()=>requests.filter(r=>r.method==='DELETE').map(r=>r.path);
 // Stores keep reporting: only the contact columns change, so the table and focus stay.
 const deviceGrid=nodes.devices.children[0],revoke=buttons('devices','Revogar')[1];
 revoke.focus();
 status.devices[0].last_seen=iso(-300);status.devices[1].last_seen=iso(-7200000);
 await run('refresh()');
 assert.equal(nodes.devices.children[0],deviceGrid,'contact updates must not rebuild the table');
 assert.equal(document.activeElement,revoke);
 assert.match(text(nodes.devices),/Sem contato há 2 h/);assert.doesNotMatch(text(nodes.devices),/Sem contato há 1 h/);
 buttons('devices','Revogar')[0].focus();
 await buttons('devices','Revogar')[0].onclick();
 assert.equal(document.activeElement,buttons('devices','Confirmar revogação')[0],'focus moves to the confirmation');
 assert.deepEqual(deletes(),[]);assert.equal(buttons('devices','Confirmar revogação').length,1);
 await run('refresh()');assert.equal(buttons('devices','Confirmar revogação').length,1);
 run("showTab('transfers')");run("showTab('devices')");
 assert.equal(buttons('devices','Confirmar revogação').length,0);
 await buttons('devices','Revogar')[0].onclick();
 await buttons('devices','Confirmar revogação')[0].onclick();
 assert.deepEqual(deletes(),['/api/devices/s1']);
 await buttons('activations','Revogar')[0].onclick();
 assert.deepEqual(deletes(),['/api/devices/s1','/api/activations/a-free']);
 // System tab: legacy history hidden while empty; a failed check is flagged on the tab.
 assert.ok(nodes.filesblock.hidden);assert.equal(nodes.tabsystem.textContent,'Sistema');
 status.maintenance.backup_ok=false;status.files=[{device_id:'s1',name:'velho.oma',size:1,received_at:iso(0),sha256:'x'}];
 await run('refresh()');
 assert.equal(nodes.filesblock.hidden,false);assert.match(text(nodes.files),/velho\.oma/);
 const filesGrid=nodes.files.children[0];await run('refresh()');
 assert.equal(nodes.files.children[0],filesGrid,'unchanged history must not be rebuilt');
 assert.equal(nodes.tabsystem.textContent,'Sistema ▲');assert.match(nodes.maintenanceinfo.textContent,/Backup: Falha/);
 // Activation panel.
 await openAndCreate();
 assert.ok(shown('activationpanel'));assert.equal(nodes.panel.inert,true);
 assert.equal(nodes.devicecredential.textContent,'TT-ONE-TIME');
 assert.match(nodes.credentialinfo.textContent,/Laboratório/);
 assert.deepEqual(requests.find(r=>r.method==='POST'&&r.path==='/api/activations').body,{name:'Nova',role:'delivery',expires_hours:24});
 await run('refresh()');assert.equal(nodes.devicecredential.textContent,'TT-ONE-TIME');
 await nodes.copycode.onclick();assert.equal(copied,'TT-ONE-TIME');assert.match(nodes.activationfeedback.textContent,/copiado/i);
 // Review focus 4: without clipboard access the code stays on screen.
 clipboardFails=true;await nodes.copycode.onclick();
 assert.equal(nodes.activationfeedback.textContent,'Selecione o código e copie manualmente.');
 assert.equal(nodes.devicecredential.textContent,'TT-ONE-TIME');
 document.onkeydown({key:'Escape'});
 assert.ok(nodes.activationpanel.hidden);assert.equal(nodes.devicecredential.textContent,'');
 assert.equal(nodes.credentialinfo.textContent,'');assert.equal(nodes.panel.inert,false);
 assert.equal(document.activeElement,nodes.activatebutton);
 // A code that arrives after the panel was closed is never shown later.
 let release;releaseCode=new Promise(r=>release=r);
 const late=openAndCreate();await new Promise(r=>setImmediate(r));
 nodes.activationclose.onclick();release();await late;releaseCode=null;
 assert.equal(nodes.devicecredential.textContent,'');assert.match(nodes.message.textContent,/revogue/i);
 nodes.activatebutton.onclick();assert.equal(nodes.devicecredential.textContent,'');nodes.activationclose.onclick();
 // Review focus 5: demotion to operator closes the panel and drops admin data.
 run("showTab('transfers')");assert.ok(shown('transferssection'));
 await openAndCreate();role='operator';await run('refresh()');
 assert.ok(nodes.activationpanel.hidden);assert.equal(nodes.devicecredential.textContent,'');
 assert.ok(shown('devicessection'));assert.ok(nodes.transferssection.hidden);assert.ok(nodes.activatebutton.hidden);
 assert.ok(nodes.adminnav.hidden);assert.ok(nodes.codesblock.hidden);assert.ok(nodes.usersblock.hidden);
 for(const id of ['deliveries','deliverysummary','activations','users'])assert.equal(text(nodes[id]).trim(),'',id);
 assert.equal(buttons('devices').length,0);
 run("showTab('transfers')");assert.ok(nodes.transferssection.hidden);
 // A fresh operator login starts on devices.
 run('logout()');await login();assert.ok(shown('devicessection'));
 // Review focus 5: an expired session clears everything, including filters and open rows.
 role='admin';run('logout()');await login();
 await buttons('deliveries')[0].onclick();nodes.search.value='12';nodes.search.oninput();nodes.showarchived.checked=true;
 nodes.statusfilter.value='delivered';nodes.storefilter.value='s1';
 await openAndCreate();unauthorized=true;await run('refresh()');
 assert.equal(nodes.panel.inert,false);
 assert.ok(nodes.panel.hidden);assert.ok(nodes.activationpanel.hidden);assert.equal(nodes.search.value,'');
 assert.equal(nodes.statusfilter.value,'');assert.equal(nodes.storefilter.value,'');assert.equal(nodes.showarchived.checked,false);
 for(const id of ['devices','deliveries','activations','users','files','devicecredential','credentialinfo','deliverysummary','maintenanceinfo'])assert.equal(text(nodes[id]).trim(),'',id);
 assert.equal(run('openRows.size'),0);
 unauthorized=false;await login();assert.doesNotMatch(text(nodes.deliveries),/sha-one/);
 console.log('SCRIPT-COMPLETED');
})().catch(error=>{console.error(error);process.exitCode=1});
'''


def script_source():
    return HTML.split('<script>', 1)[1].split('</script>', 1)[0]


def test_panel_behaviour(tmp_path):
    if not shutil.which('node'):
        pytest.skip('Node.js is required for dashboard interaction tests')
    script = tmp_path / 'panel.cjs'
    markup = Markup()
    markup.feed(HTML)
    hidden = [name for name, (_, attrs) in markup.elements.items() if 'hidden' in attrs]
    script.write_text('const SOURCE=' + json.dumps(script_source()) + ',HIDDEN=' + json.dumps(hidden)
                      + ';\n' + HARNESS, encoding='utf-8')
    result = subprocess.run(['node', str(script)], capture_output=True, text=True, encoding='utf-8')
    assert result.returncode == 0, result.stdout + result.stderr
    # A promise that never settles would also exit 0: require the script to reach its end.
    assert 'SCRIPT-COMPLETED' in result.stdout, result.stdout + result.stderr


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.elements[attrs['id']] = (tag, attrs)


def test_page_structure():
    markup = Markup()
    markup.feed(HTML)
    for identifier in ('tabtransfers', 'tabdevices', 'tabsystem', 'transferssection', 'devicessection',
                       'systemsection', 'search', 'storefilter', 'statusfilter', 'showarchived', 'kpiqueue',
                       'kpidelivered', 'kpiproblem', 'kpioffline', 'activatebutton', 'activationpanel',
                       'activationclose', 'credentialinfo', 'copycode'):
        assert identifier in markup.elements, identifier
    dialog = markup.elements['activationpanel'][1]
    assert dialog['role'] == 'dialog' and dialog['aria-modal'] == 'true' and 'hidden' in dialog
    for name in ('kpiqueue', 'kpidelivered', 'kpiproblem', 'kpioffline'):
        assert markup.elements[name][0] == 'button'
    for text in ('Transferências', 'Dispositivos', 'Sistema', '+ Ativar dispositivo', 'Mostrar arquivados',
                 'Códigos aguardando uso'):
        assert text in HTML, text
    assert 'innerHTML' not in HTML and 'localStorage' not in HTML
    assert '[hidden]{display:none!important}' in HTML
    assert HTML.count('<script>') == 1
