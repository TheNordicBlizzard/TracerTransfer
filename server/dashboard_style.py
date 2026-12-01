"""Panel stylesheet: dark, dense and self-contained."""
STYLE = r'''
:root{color-scheme:dark;--bg:#101416;--surface:#181e21;--raised:#141a1c;--line:#35413e;--ink:#edf2f1;--muted:#a5b5b0;--accent:#58d6aa;--warning:#f2cc8f;--danger:#e5737a;--mono:"Cascadia Mono",Consolas,monospace}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{font:14px/1.45 "Segoe UI",system-ui,sans-serif;margin:0;background:var(--bg);color:var(--ink)}
header{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:10px 24px;background:var(--raised);border-bottom:1px solid var(--line)}
main{max-width:1500px;margin:auto;padding:12px 24px 32px}
h1{font-size:17px;margin:0}
h2{font-size:15px;margin:0 0 10px}
.brand{display:flex;align-items:center;gap:10px}
.logo{width:30px;height:30px;border-radius:6px;display:grid;place-items:center;font:700 13px var(--mono);color:#101416;background:var(--accent)}
input,select,button{font:inherit;border-radius:4px;min-height:34px;max-width:100%;padding:5px 10px;border:1px solid var(--line)}
input,select{background:var(--bg);color:var(--ink);width:100%}
input[type=checkbox]{width:auto;min-height:0}
button{cursor:pointer;background:var(--accent);color:#101416;font-weight:600;border-color:var(--accent)}
button.secondary,td button{background:transparent;color:var(--ink);border-color:#53645e}
button:hover{filter:brightness(1.1)}
button:disabled{cursor:wait;opacity:.6}
button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible,.scroll:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
label{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted);min-width:0}
label.inline{flex-direction:row;align-items:center;gap:8px}
form{display:flex;align-items:end;flex-wrap:wrap;gap:10px;margin:8px 0 12px}
form label{flex:1 1 180px}
.hint{color:var(--muted);font-size:12px;margin:4px 0 8px}
.toolbar{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.toolbar .actions{margin-left:auto;display:flex;gap:8px}
#syncstatus{color:var(--muted);font-size:12px}
#identity{font-weight:600}
.navigation{display:flex;align-items:center;gap:2px;border-bottom:1px solid var(--line);margin:10px 0 14px;flex-wrap:wrap}
.navigation a{color:var(--muted);text-decoration:none;padding:9px 14px;border-bottom:2px solid transparent;font-weight:600}
.navigation a[aria-current="page"]{color:var(--accent);border-bottom-color:var(--accent)}
#adminnav{display:contents}
#activatebutton{margin-left:auto;margin-bottom:6px}
.kpi-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-bottom:14px}
button.kpi{display:flex;flex-direction:column;align-items:flex-start;text-align:left;background:var(--surface);color:var(--ink);border:1px solid var(--line);border-left:3px solid var(--accent);padding:10px 14px;font-weight:400}
button.kpi.warn{border-left-color:var(--warning)}
button.kpi.bad{border-left-color:var(--danger)}
.kpi-label{font-size:11px;text-transform:uppercase;letter-spacing:1px;color:var(--muted);font-weight:600}
.kpi-value{font:700 24px/1.2 var(--mono)}
.kpi-detail{font-size:11px;color:var(--muted)}
.filters{display:grid;grid-template-columns:2fr 1fr 1fr;gap:10px}
section.card,.block{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:14px;margin-bottom:14px;min-width:0}
.scroll{width:100%;overflow-x:auto;overscroll-behavior-x:contain}
table{width:100%;border-collapse:collapse;font-size:13px;min-width:640px}
th,td{text-align:left;padding:6px 10px;border-bottom:1px solid var(--line);vertical-align:middle;overflow-wrap:anywhere;max-width:360px}
th{color:var(--muted);font-weight:600;background:var(--raised);white-space:nowrap;font-size:11px;text-transform:uppercase;letter-spacing:.6px}
tbody tr:hover{background:#1d2527}
td button{min-height:28px;padding:2px 10px;font-size:12px;white-space:nowrap}
td small{color:var(--muted);font:11px var(--mono)}
.mono{font-family:var(--mono);font-size:12px;white-space:nowrap}
.detail td{background:var(--raised)}
.detail dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:3px 14px;margin:4px 0}
.detail dt{color:var(--muted)}
.detail dd{margin:0;font-family:var(--mono);font-size:12px;overflow-wrap:anywhere;user-select:all}
.status{white-space:nowrap;font-weight:600}
.status-delivered,.contact-ok{color:var(--accent)}
.status-leased{color:var(--ink)}
.status-queued{color:var(--muted)}
.status-conflict{color:var(--danger)}
.status-uncertain,.stale{color:var(--warning)}
#message{color:var(--warning);overflow-wrap:anywhere;margin:0}
#message:not(:empty){padding:10px 14px;margin:10px 0;border:1px solid #796344;border-radius:4px;background:#28251e}
#login{max-width:420px;margin:48px auto}
#loginform{display:grid;gap:14px}
.overlay{position:fixed;inset:0;background:rgba(5,8,9,.72);display:flex;justify-content:flex-end;z-index:10}
.drawer{width:min(440px,100%);height:100%;overflow-y:auto;background:var(--surface);border-left:1px solid var(--line);padding:18px}
.drawer-head{display:flex;justify-content:space-between;align-items:center;gap:12px}
.drawer form{display:grid;grid-template-columns:minmax(0,1fr)}
#devicecredential:not(:empty){display:block;padding:12px;border:1px solid var(--accent);border-radius:4px;overflow-wrap:anywhere;font:15px var(--mono);color:var(--accent);user-select:all}
.skip{position:absolute;left:16px;top:-100px;background:var(--accent);color:#101416;padding:8px;z-index:20}
.skip:focus{top:8px}
@media(max-width:1000px){.kpi-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:720px){
header,main{padding-left:12px;padding-right:12px}
.filters{grid-template-columns:minmax(0,1fr)}
input,select,button,.navigation a{min-height:44px}
input[type=checkbox]{min-height:0}
td button{min-height:36px}
#activatebutton{width:100%;margin-left:0}
#syncstatus{flex-basis:100%}
form{display:grid;grid-template-columns:minmax(0,1fr)}
}
'''
