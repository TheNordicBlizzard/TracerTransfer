"""Panel rules as plain JavaScript: no DOM and no network, so Node can test them."""
LOGIC = r'''
const RECENT_MS=45000,DAY_MS=86400000;
const STATE_LABELS={queued:'Na fila',leased:'Em entrega',delivered:'Entregue',conflict:'Conflito',uncertain:'Incerto'};
function transferState(item,now){
 if(item.status!=='pending')return item.status;
 return Date.parse(item.lease_until)>now?'leased':'queued';
}
function transferLabel(state){return STATE_LABELS[state]||state}
function matchesStatus(item,status,now){
 if(!status)return true;
 const state=transferState(item,now);
 if(status==='waiting')return state==='queued'||state==='leased';
 if(status==='problem')return state==='conflict'||state==='uncertain';
 if(status==='delivered24')return state==='delivered'&&now-Date.parse(item.received_at)<=DAY_MS;
 return state===status;
}
function filterTransfers(list,filter,now){
 const text=String(filter.text||'').trim().toLowerCase();
 return list.filter(item=>(!text||String(item.name||'').toLowerCase().includes(text))
  &&(!filter.store||item.device_id===filter.store)&&matchesStatus(item,filter.status,now));
}
function contactAge(device,now){
 const age=now-Date.parse(device.last_seen);
 return Number.isFinite(age)&&age>=0?age:null;
}
function isRecent(device,now){const age=contactAge(device,now);return age!==null&&age<=RECENT_MS}
function isArchivedDevice(device){return !device.enabled}
function isArchivedCode(code,now){return Boolean(code.device_id||code.revoked)||!(Date.parse(code.expires_at)>now)}
function summarize(deliveries,devices,now){
 const count=status=>deliveries.filter(item=>matchesStatus(item,status,now)).length;
 return {waiting:count('waiting'),delivered24:count('delivered24'),problem:count('problem'),
  offlineStores:devices.filter(d=>!isArchivedDevice(d)&&(d.role||'sender')==='sender'&&!isRecent(d,now)).length};
}
'''
