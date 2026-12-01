"""Panel structure. Data is inserted by the script, always as text."""
MARKUP = r'''<a class="skip" href="#content">Ir para o conteúdo</a>
<header><div class="brand"><span class="logo" aria-hidden="true">TT</span><h1>TracerTransfer</h1></div></header>
<main id="content">
<p id="message" role="status" aria-live="polite"></p>
<section id="login" class="card" aria-labelledby="logintitle">
 <h2 id="logintitle">Entrar no painel</h2>
 <p class="hint">Use sua conta de operador ou administrador.</p>
 <form id="loginform">
  <label for="username">Usuário<input id="username" autocomplete="username" required></label>
  <label for="password">Senha<input id="password" type="password" autocomplete="current-password" required></label>
  <button id="loginbutton">Entrar</button>
 </form>
</section>
<div id="panel" hidden>
 <div class="toolbar"><span id="identity"></span><span id="syncstatus" role="status" aria-live="polite">Aguardando atualização.</span>
  <div class="actions"><button id="refresh" type="button" class="secondary">Atualizar agora</button><button id="logout" type="button" class="secondary">Sair e limpar painel</button></div>
 </div>
 <nav class="navigation" aria-label="Seções do painel">
  <span id="adminnav" hidden><a id="tabtransfers" href="#transferssection">Transferências</a></span>
  <a id="tabdevices" href="#devicessection">Dispositivos</a>
  <a id="tabsystem" href="#systemsection">Sistema</a>
  <button id="activatebutton" type="button" hidden>+ Ativar dispositivo</button>
 </nav>

 <div id="admin" hidden>
  <section id="transferssection" aria-label="Transferências">
   <div class="kpi-grid" role="group" aria-label="Indicadores das transferências">
    <button id="kpiqueue" type="button" class="kpi"><span class="kpi-label">Na fila</span><span class="kpi-value" id="kpiqueuevalue">—</span><span class="kpi-detail">inclui em entrega</span></button>
    <button id="kpidelivered" type="button" class="kpi"><span class="kpi-label">Entregues</span><span class="kpi-value" id="kpideliveredvalue">—</span><span class="kpi-detail">recebidos nas últimas 24 h</span></button>
    <button id="kpiproblem" type="button" class="kpi"><span class="kpi-label">Com problema</span><span class="kpi-value" id="kpiproblemvalue">—</span><span class="kpi-detail">conflito ou incerto</span></button>
    <button id="kpioffline" type="button" class="kpi"><span class="kpi-label">Lojas sem contato</span><span class="kpi-value" id="kpiofflinevalue">—</span><span class="kpi-detail">há mais de 45 s</span></button>
   </div>
   <div class="block">
    <div class="filters">
     <label for="search">Buscar arquivo<input id="search" type="search" autocomplete="off" placeholder="Nome ou número do arquivo"></label>
     <label for="storefilter">Loja<select id="storefilter"></select></label>
     <label for="statusfilter">Status<select id="statusfilter">
      <option value="">Todos</option>
      <option value="waiting">Aguardando (na fila ou em entrega)</option>
      <option value="queued">Na fila</option>
      <option value="leased">Em entrega</option>
      <option value="delivered">Entregue</option>
      <option value="delivered24">Entregue, recebido em 24 h</option>
      <option value="problem">Com problema</option>
      <option value="conflict">Conflito</option>
      <option value="uncertain">Incerto</option>
     </select></label>
    </div>
    <p class="hint" id="deliverysummary" role="status"></p>
    <div class="scroll" id="deliveries" tabindex="0" role="region" aria-label="Tabela de transferências"></div>
    <p class="hint">Na fila não significa entregue ao laboratório. Conflitos e estados incertos não são repetidos automaticamente.</p>
   </div>
  </section>
 </div>

 <section id="devicessection" aria-label="Dispositivos" hidden>
  <div class="block">
   <h2>Dispositivos</h2>
   <label for="showarchived" class="inline"><input id="showarchived" type="checkbox">Mostrar arquivados</label>
   <p class="hint">Arquivados são dispositivos revogados e códigos usados, revogados ou vencidos. Nada é apagado. Contato recente não comprova conexão ativa.</p>
   <div class="scroll" id="devices" tabindex="0" role="region" aria-label="Tabela de dispositivos"></div>
  </div>
  <div class="block" id="codesblock" hidden>
   <h2>Códigos aguardando uso</h2>
   <div class="scroll" id="activations" tabindex="0" role="region" aria-label="Tabela de códigos de ativação"></div>
  </div>
 </section>

 <section id="systemsection" aria-label="Sistema" hidden>
  <div class="block"><h2>Saúde do servidor</h2><p id="maintenanceinfo">Ainda sem verificação de manutenção.</p></div>
  <div class="block" id="usersblock" hidden>
   <h2>Usuários e perfis</h2>
   <p class="hint">Admin gerencia o servidor; operador consulta dispositivos. Alterações revogam as sessões do usuário.</p>
   <form id="userform">
    <label for="newuser">Novo usuário<input id="newuser" autocomplete="off" required></label>
    <label for="newpassword">Senha — mínimo de 12 caracteres<input id="newpassword" type="password" autocomplete="new-password" minlength="12" maxlength="1024" required></label>
    <label for="role">Perfil<select id="role"><option value="operator">Operador</option><option value="admin">Admin</option></select></label>
    <button id="userbutton">Criar usuário</button>
   </form>
   <div class="scroll" id="users" tabindex="0" role="region" aria-label="Tabela de usuários"></div>
  </div>
  <div class="block" id="filesblock" hidden>
   <h2 id="filestitle">Arquivos recebidos</h2>
   <p class="hint" id="fileshint"></p>
   <div class="scroll" id="files" tabindex="0" role="region" aria-label="Tabela de arquivos recebidos"></div>
  </div>
 </section>
</div>

<div id="activationpanel" class="overlay" role="dialog" aria-modal="true" aria-labelledby="activationtitle" hidden>
 <div class="drawer">
  <div class="drawer-head"><h2 id="activationtitle">Ativar dispositivo</h2><button id="activationclose" type="button" class="secondary">Fechar</button></div>
  <form id="deviceform">
   <label for="devicename">Nome do dispositivo<input id="devicename" required maxlength="120"></label>
   <label for="activationrole">Tipo<select id="activationrole"><option value="sender">Loja (envia arquivos)</option><option value="delivery">Laboratório (entrega arquivos)</option></select></label>
   <label for="activationhours">Validade em horas<input id="activationhours" type="number" min="1" max="720" value="24" required></label>
   <button id="devicebutton">Gerar código</button>
  </form>
  <p class="hint">O código aparece uma única vez. Fechar este painel ou sair o apaga. Não é uma senha administrativa.</p>
  <output id="devicecredential" aria-live="polite"></output>
  <p class="hint" id="credentialinfo"></p>
  <button id="copycode" type="button" hidden>Copiar código</button>
  <p class="hint" id="activationfeedback" role="status" aria-live="polite"></p>
 </div>
</div>
</main>
'''
