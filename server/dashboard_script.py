"""Panel behaviour. Credentials stay in memory; every value is rendered as text."""
SCRIPT = r'''
let token='',isAdmin=false,sessionVersion=0,refreshSequence=0,usersSnapshot='',refreshError='';
let lastData=null,lastActivations=[],currentTab='transfers',pendingRevoke='',activationSequence=0;
let transfersSnapshot='',devicesSnapshot='',codesSnapshot='',storesSnapshot='',filesSnapshot='';
const toggles=new Map(),contactCells=new Map(),revokeButtons=new Map();
const openRows=new Set();
const $=id=>document.getElementById(id);
function message(e){if(!e.stale)$('message').textContent=e.message||String(e)}
function focus(node){if(node&&node.focus)node.focus()}

// ---------- building blocks ----------
function element(tag,text){const node=document.createElement(tag);if(text!==undefined)node.textContent=String(text);return node}
function styled(tag,text,className){const node=element(tag,text);node.className=className;return node}
function button(label,action){
 const node=element('button',label);node.type='button';
 node.onclick=async()=>{
  if(node.disabled)return;node.disabled=true;
  try{await action()}catch(e){message(e)}finally{node.disabled=false}
 };
 return node;
}
function table(id,headers,rows){
 const grid=element('table'),head=element('thead'),heading=element('tr'),body=element('tbody');
 grid.setAttribute('aria-label',headers.join(' · '));
 for(const title of headers){const cell=element('th',title);cell.scope='col';heading.append(cell)}
 head.append(heading);grid.append(head,body);
 for(const values of rows){
  const row=element('tr');
  for(const value of values){
   const cell=element('td');
   if(value!==null&&typeof value==='object')cell.append(value);else cell.textContent=String(value??'—');
   row.append(cell);
  }
  body.append(row);
 }
 if(!rows.length){const row=element('tr'),cell=element('td','Nenhum registro.');cell.colSpan=headers.length;row.append(cell);body.append(row)}
 $(id).replaceChildren(grid);
 return body;
}
function timestamp(value){
 if(!value)return '—';
 const date=new Date(value);
 return Number.isNaN(date.getTime())?'Data inválida':date.toLocaleString('pt-BR');
}
function formatSize(value){
 if(value===null||value===undefined||!Number.isFinite(Number(value)))return '—';
 const bytes=Number(value);
 if(bytes<1024)return bytes+' B';
 const unit=bytes<1048576?['KB',1024]:['MB',1048576];
 return (bytes/unit[1]).toFixed(1).replace('.',',')+' '+unit[0];
}
function elapsed(ms){
 const seconds=Math.floor(ms/1000);
 if(seconds<60)return seconds+' s';
 if(seconds<3600)return Math.floor(seconds/60)+' min';
 if(seconds<172800)return Math.floor(seconds/3600)+' h';
 return Math.floor(seconds/86400)+' d';
}
function deviceRole(role){return ({sender:'Loja',delivery:'Laboratório'})[role]||role}
function deviceNames(){return new Map(((lastData&&lastData.devices)||[]).map(d=>[d.id,d.name]))}

// ---------- tabs ----------
const TABS=[['transfers','transferssection','tabtransfers'],['devices','devicessection','tabdevices'],['system','systemsection','tabsystem']];
function showTab(name){
 if(name==='transfers'&&!isAdmin)name='devices';
 if(name!==currentTab&&pendingRevoke){pendingRevoke='';currentTab=name;renderDevices()}
 currentTab=name;
 for(const [tab,section,link] of TABS){
  $(section).hidden=tab!==name;
  if(tab===name)$(link).setAttribute('aria-current','page');
  else if($(link).removeAttribute)$(link).removeAttribute('aria-current');
  else $(link)['aria-current']=undefined;
 }
}
for(const [tab,,link] of TABS)$(link).onclick=e=>{if(e&&e.preventDefault)e.preventDefault();showTab(tab)};

// ---------- transfers ----------
const SYMBOLS={queued:'○',leased:'◔',delivered:'✔',conflict:'▲',uncertain:'?'};
function statusBadge(state){return styled('span',(SYMBOLS[state]?SYMBOLS[state]+' ':'')+transferLabel(state),'status status-'+(SYMBOLS[state]?state:'queued'))}
function currentFilter(){return {text:$('search').value,store:$('storefilter').value,status:$('statusfilter').value}}
function renderStores(){
 const names=deviceNames(),stores=new Map();
 for(const d of (lastData.devices||[]))if((d.role||'sender')==='sender')stores.set(d.id,d.name+(d.enabled?'':' (revogado)'));
 for(const d of (lastData.deliveries||[]))if(!stores.has(d.device_id))stores.set(d.device_id,names.get(d.device_id)||d.device_id);
 const entries=[...stores].sort((a,b)=>String(a[1]).localeCompare(String(b[1]),'pt-BR'));
 const snapshot=JSON.stringify(entries);
 if(snapshot===storesSnapshot)return;
 storesSnapshot=snapshot;
 const chosen=$('storefilter').value;
 $('storefilter').replaceChildren(...[['','Todas'],...entries].map(([value,label])=>{const option=element('option',label);option.value=value;return option}));
 $('storefilter').value=stores.has(chosen)?chosen:'';
}
function detailRow(item,columns){
 const row=styled('tr',undefined,'detail'),cell=element('td'),list=element('dl');
 for(const [label,value] of [['SHA-256',item.sha256],['Recibo',item.receipt_id],['Dispositivo',item.device_id],['Substituição',item.replace_confirmed?'confirmada na loja':''],['Erro',item.error],['Reserva até',item.lease_until?timestamp(item.lease_until):'']]){
  list.append(element('dt',label),element('dd',value||'—'));
 }
 cell.colSpan=columns;cell.append(list);row.append(cell);
 return row;
}
function renderTransfers(){
 if(!lastData||!isAdmin)return;
 renderStores();
 const now=Date.now(),all=lastData.deliveries||[],names=deviceNames();
 const visible=filterTransfers(all,currentFilter(),now);
 const queued=lastData.delivery_mode==='queued';
 $('deliverysummary').textContent=queued
  ?'Mostrando '+visible.length+' de '+all.length+' recibos listados. Busca, filtros e contagens valem só para os últimos 1.000 recibos.'
  :'Este servidor não usa fila de entrega. Veja os recebimentos em Sistema.';
 const rows=visible.map(item=>({item,state:transferState(item,now),store:names.get(item.device_id)||item.device_id,open:openRows.has(item.receipt_id)}));
 // Rebuild only on real change, so refreshing never steals focus or closes a row.
 const snapshot=JSON.stringify(rows);
 if(snapshot===transfersSnapshot)return;
 transfersSnapshot=snapshot;
 const headers=['Recebido em','Loja','Arquivo','Tamanho','Status','Detalhe'];
 const body=table('deliveries',headers,[]);
 if(!rows.length)return;
 body.replaceChildren();
 for(const {item,state,store,open} of rows){
  const row=element('tr');
  const toggle=button(open?'▾ Ocultar':'▸ Detalhe',()=>{
   if(open)openRows.delete(item.receipt_id);else openRows.add(item.receipt_id);
   renderTransfers();
   focus(toggles.get(item.receipt_id));
  });
  toggle.setAttribute('aria-expanded',String(open));
  toggles.set(item.receipt_id,toggle);
  toggle.setAttribute('aria-label',(open?'Ocultar detalhe de ':'Ver detalhe de ')+(item.name||item.receipt_id));
  for(const value of [styled('span',timestamp(item.received_at),'mono'),store,item.name||'—',styled('span',formatSize(item.size),'mono'),statusBadge(state),toggle]){
   const cell=element('td');
   if(typeof value==='object')cell.append(value);else cell.textContent=String(value??'—');
   row.append(cell);
  }
  body.append(row);
  if(open)body.append(detailRow(item,headers.length));
 }
}
function renderKpis(){
 if(!lastData||!isAdmin)return;
 const summary=summarize(lastData.deliveries||[],lastData.devices||[],Date.now());
 for(const [id,value,tone] of [['kpiqueue',summary.waiting,summary.waiting?'warn':''],['kpidelivered',summary.delivered24,''],['kpiproblem',summary.problem,summary.problem?'bad':''],['kpioffline',summary.offlineStores,summary.offlineStores?'warn':'']]){
  $(id+'value').textContent=String(value);
  $(id).className='kpi'+(tone?' '+tone:'');
 }
}
$('search').oninput=renderTransfers;
$('storefilter').onchange=renderTransfers;
$('statusfilter').onchange=renderTransfers;
for(const [id,status] of [['kpiqueue','waiting'],['kpidelivered','delivered24'],['kpiproblem','problem']]){
 $(id).onclick=()=>{$('statusfilter').value=status;renderTransfers()};
}
$('kpioffline').onclick=()=>showTab('devices');

// ---------- devices and codes ----------
function contact(device){
 if(!device.enabled)return element('span','Revogado');
 const age=contactAge(device,Date.now());
 if(age===null){
  return element('span',Date.parse(device.last_seen)>Date.now()?'Horário de contato inconsistente':'Sem contato registrado');
 }
 return isRecent(device,Date.now())?styled('span','● Contato recente','contact-ok'):styled('span','○ Sem contato há '+elapsed(age),'stale');
}
function versionCell(device){
 if(device.version)return styled('span',device.version,'mono');
 const none=element('span','—');none.title='anterior à 0.1.7 ou ainda sem contato';
 return none;
}
function revokeCell(device){
 if(!device.enabled)return 'Revogado';
 const confirming=pendingRevoke===device.id;
 const control=button(confirming?'Confirmar revogação':'Revogar',async()=>{
  if(!confirming){pendingRevoke=device.id;renderDevices();focus(revokeButtons.get(device.id));return}
  pendingRevoke='';
  await api('/api/devices/'+encodeURIComponent(device.id),'DELETE');
  $('message').textContent='Dispositivo revogado.';
  await refresh();
 });
 revokeButtons.set(device.id,control);
 return control;
}
function renderDevices(){
 if(!lastData)return;
 const archived=$('showarchived').checked;
 const devices=(lastData.devices||[]).filter(d=>archived||!isArchivedDevice(d));
 // Contact time changes on every heartbeat: it is updated in place, never by rebuilding.
 const snapshot=JSON.stringify([isAdmin,pendingRevoke,devices.map(({last_seen,...rest})=>rest)]);
 if(snapshot===devicesSnapshot){
  for(const d of devices){
   const cells=contactCells.get(d.id),fresh=contact(d);
   cells.state.textContent=fresh.textContent;cells.state.className=fresh.className||'';
   cells.seen.textContent=timestamp(d.last_seen);
  }
  return;
 }
 devicesSnapshot=snapshot;contactCells.clear();revokeButtons.clear();
 table('devices',['Nome / ID','Tipo','Situação','Último contato','Versão','Pendentes','Último erro',...(isAdmin?['Ação']:[])],devices.map(d=>{
  const identity=element('div',d.name);identity.append(element('br'),element('small',d.id));
  const cells={state:contact(d),seen:styled('span',timestamp(d.last_seen),'mono')};
  contactCells.set(d.id,cells);
  const row=[identity,deviceRole(d.role||'sender'),cells.state,cells.seen,versionCell(d),d.pending,d.error||'—'];
  if(isAdmin)row.push(revokeCell(d));
  return row;
 }));
}
function codeState(code){
 if(code.device_id)return 'Usado';
 if(code.revoked)return 'Revogado';
 return isArchivedCode(code,Date.now())?'Expirado':'Disponível';
}
function renderCodes(){
 if(!isAdmin)return;
 const archived=$('showarchived').checked;
 const codes=lastActivations.filter(a=>archived||!isArchivedCode(a,Date.now()));
 const snapshot=JSON.stringify(codes.map(a=>[a,codeState(a)]));
 if(snapshot===codesSnapshot)return;
 codesSnapshot=snapshot;
 table('activations',['Nome / ID','Tipo','Validade','Situação','Ação'],codes.map(a=>{
  const identity=element('div',a.name);identity.append(element('br'),element('small',a.id));
  const action=codeState(a)==='Disponível'?button('Revogar',async()=>{
   await api('/api/activations/'+encodeURIComponent(a.id),'DELETE');
   $('message').textContent='Código revogado.';
   await refresh();
  }):'—';
  return [identity,deviceRole(a.role),styled('span',timestamp(a.expires_at),'mono'),codeState(a),action];
 }));
}
$('showarchived').onchange=()=>{renderDevices();renderCodes()};

// ---------- system ----------
function renderSystem(){
 if(!lastData)return;
 const m=lastData.maintenance||{};
 const state=v=>v===true?'OK':v===false?'Falha':'Não verificado';
 $('maintenanceinfo').textContent='Aplicação: '+state(m.health_ok)+' · Espaço: '+state(m.space_ok)+' · Backup: '+state(m.backup_ok)+' · Último backup: '+timestamp(m.last_backup_at)+' · Verificação: '+timestamp(m.checked_at)+(m.backup_error?' · Erro: '+m.backup_error:'');
 // A failed check stays visible from any tab.
 $('tabsystem').textContent=[m.health_ok,m.space_ok,m.backup_ok].includes(false)?'Sistema ▲':'Sistema';
 const files=lastData.files||[],queued=lastData.delivery_mode==='queued',names=deviceNames();
 $('filesblock').hidden=!files.length;
 $('filestitle').textContent=queued?'Histórico de recebimentos diretos':'Arquivos recebidos';
 $('fileshint').textContent=(queued?'Registros do receptor direto anterior. Os envios atuais estão em Transferências. ':'')+'Últimos 1.000 registros, do mais recente ao mais antigo.';
 const snapshot=JSON.stringify(files.map(f=>[f,names.get(f.device_id)]));
 if(snapshot===filesSnapshot)return;
 filesSnapshot=snapshot;
 if(!files.length){$('files').replaceChildren();return}
 table('files',['Arquivo','Dispositivo','Tamanho','Recebido em','SHA-256'],files.map(f=>[f.name,names.get(f.device_id)||f.device_id,formatSize(f.size),timestamp(f.received_at),f.sha256]));
}
function renderUsers(users){
 // Reuse unchanged controls: polling must not discard a typed password, role or focus.
 const snapshot=JSON.stringify(users);if(snapshot===usersSnapshot)return;usersSnapshot=snapshot;
 table('users',['Usuário','Perfil','Situação','Alterar perfil','Redefinir senha','Acesso'],users.map(user=>{
  const path='/api/users/'+encodeURIComponent(user.username),roles=element('select');
  roles.setAttribute('aria-label','Perfil de '+user.username);
  for(const [value,label] of [['operator','Operador'],['admin','Admin']]){const option=element('option',label);option.value=value;roles.append(option)}
  roles.value=user.role;
  const roleControl=element('div');roleControl.append(roles,button('Salvar perfil',async()=>{await api(path,'PATCH',{role:roles.value});usersSnapshot='';await refresh()}));
  const password=element('input');password.type='password';password.minLength=12;password.maxLength=1024;password.autocomplete='new-password';password.placeholder='Nova senha (mín. 12)';password.setAttribute('aria-label','Nova senha de '+user.username);
  const reset=element('div');reset.append(password,button('Redefinir senha',async()=>{const secret=password.value;password.value='';if(secret.length<12||secret.length>1024)throw Error('Senha deve ter de 12 a 1024 caracteres.');await api(path,'PATCH',{password:secret});await refresh()}));
  return [user.username,user.role==='admin'?'Admin':'Operador',user.enabled?'Habilitado':'Desabilitado',roleControl,reset,button(user.enabled?'Desativar':'Ativar',async()=>{await api(path,'PATCH',{enabled:!user.enabled});await refresh()})];
 }));
}

// ---------- activation panel ----------
function clearCredential(){
 for(const id of ['devicecredential','credentialinfo','activationfeedback'])$(id).replaceChildren();
 $('copycode').hidden=true;
}
function openActivation(){
 if(!isAdmin)return;
 clearCredential();$('activationpanel').hidden=false;$('panel').inert=true;focus($('devicename'));
}
function closeActivation(){
 activationSequence++;
 clearCredential();
 $('devicename').value='';$('activationrole').value='sender';$('activationhours').value='24';
 if($('activationpanel').hidden)return;
 $('activationpanel').hidden=true;$('panel').inert=false;focus($('activatebutton'));
}
$('activatebutton').onclick=openActivation;
$('activationclose').onclick=closeActivation;
document.onkeydown=e=>{if(e.key==='Escape'&&!$('activationpanel').hidden)closeActivation()};
$('copycode').onclick=async()=>{
 try{
  await navigator.clipboard.writeText($('devicecredential').textContent);
  $('activationfeedback').textContent='Código copiado.';
 }catch(_){$('activationfeedback').textContent='Selecione o código e copie manualmente.'}
};
$('deviceform').onsubmit=async e=>{
 e.preventDefault();if($('devicebutton').disabled)return;
 $('devicebutton').disabled=true;clearCredential();
 const sequence=activationSequence;
 try{
  const created=await api('/api/activations','POST',{name:$('devicename').value,role:$('activationrole').value,expires_hours:Number($('activationhours').value)});
  if(sequence!==activationSequence){
   $('message').textContent='Um código foi gerado depois que o painel foi fechado. Se não for usar, revogue-o em Dispositivos.';
  }else{
   $('devicecredential').textContent=created.code;
   $('credentialinfo').textContent=deviceRole(created.role)+' · expira '+timestamp(created.expires_at);
   $('copycode').hidden=false;
  }
  await refresh();
 }catch(e){message(e);if(sequence===activationSequence)$('activationfeedback').textContent=e.message||String(e)}
 finally{$('devicebutton').disabled=false}
};

// ---------- session ----------
function clearAdminData(){
 closeActivation();
 for(const id of ['users','activations','deliveries','deliverysummary'])$(id).replaceChildren();
 for(const id of ['kpiqueue','kpidelivered','kpiproblem','kpioffline'])$(id+'value').textContent='—';
 $('storefilter').replaceChildren();
 for(const id of ['search','storefilter','statusfilter','newuser','newpassword'])$(id).value='';
 openRows.clear();lastActivations=[];
 usersSnapshot='';transfersSnapshot='';codesSnapshot='';storesSnapshot='';
}
function clearSession(){
 token='';isAdmin=false;sessionVersion++;refreshSequence++;refreshError='';
 clearAdminData();
 lastData=null;pendingRevoke='';devicesSnapshot='';filesSnapshot='';
 toggles.clear();contactCells.clear();revokeButtons.clear();
 $('panel').hidden=true;$('admin').hidden=true;$('login').hidden=false;
 for(const id of ['devices','files','maintenanceinfo','identity','syncstatus'])$(id).replaceChildren();
 $('filesblock').hidden=true;$('tabsystem').textContent='Sistema';$('showarchived').checked=false;
 $('refresh').disabled=false;
 for(const id of ['username','password'])$(id).value='';
 $('role').value='operator';$('message').textContent='';
 applyRole();showTab('transfers');
}
function applyRole(){
 for(const id of ['admin','adminnav','activatebutton','codesblock','usersblock'])$(id).hidden=!isAdmin;
}
function staleResponse(){const error=Error('Sessão alterada');error.stale=true;return error}
async function api(path,method='GET',body){
 const version=sessionVersion;
 const r=await fetch(path,{method,headers:{'Authorization':'Bearer '+token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store'});
 if(version!==sessionVersion)throw staleResponse();
 if(r.status===401){clearSession();throw Error('Sessão inválida ou credenciais incorretas. Entre novamente.')}
 const j=await r.json();
 if(version!==sessionVersion)throw staleResponse();
 if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:'Não foi possível concluir a operação.');
 return j;
}
async function refresh(){
 if(!token)return;
 const version=sessionVersion,sequence=++refreshSequence;
 $('syncstatus').textContent='Atualizando dados…';$('refresh').disabled=true;
 try{
  const me=await api('/api/me'),data=await api('/api/status');
  const users=me.role==='admin'?await api('/api/users'):[];
  const activations=me.role==='admin'?await api('/api/activations'):[];
  if(version!==sessionVersion||sequence!==refreshSequence||!token)return;
  const wasAdmin=isAdmin;
  isAdmin=me.role==='admin';
  applyRole();
  if(!isAdmin){if(wasAdmin)clearAdminData();if(currentTab==='transfers')showTab('devices');else showTab(currentTab)}
  $('identity').textContent=(me.username||'Conta autenticada')+' · '+(isAdmin?'Administrador':'Operador');
  lastData=data;lastActivations=activations;
  renderKpis();renderTransfers();renderDevices();renderCodes();renderSystem();
  if(isAdmin)renderUsers(users);
  if(refreshError&&$('message').textContent===refreshError)$('message').textContent='';
  refreshError='';
  $('syncstatus').textContent='Atualizado em '+new Date().toLocaleTimeString('pt-BR')+' · consulta automática a cada 15 s';
 }catch(e){
  if(sequence===refreshSequence&&version===sessionVersion){
   message(e);
   if(token){refreshError=e.message||String(e);$('syncstatus').textContent='Falha na atualização. Os dados exibidos podem estar desatualizados.'}
  }else if(!e.stale&&!token)message(e);
 }finally{if(version===sessionVersion&&sequence===refreshSequence)$('refresh').disabled=false}
}
function logout(){
 const credential=token;clearSession();
 // Best effort revocation: UI and pending requests are invalidated immediately.
 if(credential){try{fetch('/api/logout',{method:'POST',headers:{Authorization:'Bearer '+credential},cache:'no-store'}).catch(()=>{})}catch(_){}}
}
$('loginform').onsubmit=async e=>{
 e.preventDefault();if($('loginbutton').disabled)return;const version=sessionVersion;$('loginbutton').disabled=true;$('message').textContent='Autenticando…';
 try{
  const username=$('username').value,password=$('password').value;$('password').value='';
  const j=await api('/api/login','POST',{username,password});
  if(version!==sessionVersion)return;
  token=j.token;isAdmin=j.role==='admin';sessionVersion++;
  $('login').hidden=true;$('panel').hidden=false;applyRole();$('message').textContent='';
  showTab('transfers');
  await refresh();
 }catch(e){message(e)}finally{$('loginbutton').disabled=false}
};
$('userform').onsubmit=async e=>{e.preventDefault();if($('userbutton').disabled)return;$('userbutton').disabled=true;const password=$('newpassword').value;$('newpassword').value='';$('message').textContent='Criando usuário…';try{await api('/api/users','POST',{username:$('newuser').value,password,role:$('role').value});$('message').textContent='Usuário criado.';await refresh()}catch(e){message(e)}finally{$('userbutton').disabled=false}};
$('refresh').onclick=refresh;$('logout').onclick=logout;
showTab('transfers');
setInterval(()=>{if(token)refresh()},15000);
'''
