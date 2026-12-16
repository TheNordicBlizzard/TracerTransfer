# Changelog

## [0.1.9] - 2026-12-16 — Aviso ao abrir o cliente duas vezes

### Corrigido
- **Abrir o cliente duas vezes:** em vez da janela de erro "Unhandled exception", aparece um aviso de que o programa já está aberto. Vale também quando a cópia aberta roda como administrador ("Acesso negado"). No início automático com o Windows, a segunda cópia fecha sem aviso.
- **Salvar a configuração:** se o arquivo estiver sendo lido naquele instante, o cliente tenta de novo por até 2 segundos, em vez de mostrar "Acesso negado".

## [0.1.8] - 2026-12-16 — Pergunta antes de substituir um arquivo já enviado

### Adicionado
- **Pergunta antes de substituir:** se a loja lê de novo um arquivo com o mesmo nome e conteúdo diferente, o cliente mostra uma janela, mesmo com o programa na bandeja, e só envia depois do "Sim". "Não" descarta a leitura nova; fechar adia por 5 minutos.
- **Substituição sem conflito:** com a confirmação, o Entregador espera até 1 hora o arquivo anterior sair da pasta do laboratório e então publica o novo. Nunca sobrescreve; passado o prazo, vira conflito como antes.
- **Painel:** o detalhe da transferência mostra quando a substituição foi confirmada na loja.

### Atenção ao implantar
- Atualize o servidor primeiro, depois o Entregador e por último os clientes. O banco do servidor ganha a coluna `deliveries.replace_confirmed` (migração aditiva). Versões antigas continuam funcionando, mas sem a espera no laboratório.

## [0.1.7] - 2026-12-01 — Aviso na inicialização e painel de transferências

### Adicionado
- **Aviso na inicialização do Windows:** um aviso no canto da tela mostra que o programa está rodando e se há conexão com o servidor. Com conexão, some em 8 s; sem confirmação em 60 s, informa quem procurar e fica até ser fechado. Não toca som e não tira o foco do teclado.
  - Cliente: aparece quando o programa inicia na bandeja. Na versão instalada, o início com o Windows é ativado uma única vez; a escolha de uma pessoa (no programa ou no instalador aberto manualmente) não é alterada depois, e a tela mostra o estado real, inclusive quando foi o instalador que o ativou. A opção vem marcada no instalador.
  - Entregador: modo `--notice`, que lê um status sem segredos em `<base>\public`. Exige a configuração única `Enable-Notice.ps1`, como administrador (`-Remove` desfaz). A atualização e a desinstalação fecham os avisos abertos. Nos primeiros 4 minutos depois de ligar o computador não acusa falha, e acompanha ajustes do relógio.
  - Contato de suporte: o servidor envia o texto configurado em `TRACER_SUPPORT_CONTACT` e o cliente o guarda; sem ele, o aviso diz "empresa responsável".
- **Painel:** Transferências como tela inicial, com busca, filtros por loja e status (na fila, em entrega, entregue, conflito, incerto) e detalhe por linha; ativação de dispositivos em painel próprio, com cópia do código; coluna de versão; dispositivos revogados e códigos usados, revogados ou vencidos ficam ocultos até "Mostrar arquivados" (nada é apagado); revogação de dispositivo em dois cliques; aba Sistema com a saúde do servidor, usuários e o histórico antigo. A atualização automática preserva busca, filtros, linha aberta e foco do teclado.
- **Versão por dispositivo:** cliente e entregador informam a versão no cabeçalho `X-Tracer-Version`, que servidores antigos ignoram.

### Atenção ao implantar
- **Servidor:** o banco ganha a coluna `devices.version` ao iniciar (migração aditiva). Faça backup do banco antes. Um servidor da versão anterior continua funcionando com o banco já migrado. Atualize o servidor primeiro.
- **Entregador no laboratório:** depois de atualizar, rode `Enable-Notice.ps1` uma vez, como administrador e em janela autorizada, para o aviso aparecer.
- **Lojas:** o cliente ativa o início com o Windows na primeira execução da nova versão.

## [0.1.6] - 2026-11-17 — Autoatualização do Entregador em Windows não inglês

### Corrigido
- O guarda do atualizador do Entregador comparava o usuário da tarefa agendada pelo nome (`SYSTEM`). Em Windows em português o nome é `SISTEMA`, e toda autoatualização era recusada. A comparação agora é feita pelo SID `S-1-5-18`, independente do idioma.
- `Enable-AutoUpdate.ps1` passa a validar o SID do principal e o diretório de trabalho da tarefa na releitura, em vez de aceitar uma tarefa que o atualizador depois recusaria.

## [0.1.5] - 2026-11-17 — Executáveis com assinatura Authenticode interna

### Adicionado
- Canal `pilot-internal-signed`: `TracerCliente.exe`, `TracerEntregador.exe`, o instalador e o desinstalador do cliente são assinados com Authenticode (SHA-256 + carimbo de tempo RFC 3161) por um certificado interno da organização.
- `scripts/build.ps1 -SignThumbprint` assina cada executável antes de gravar o recibo de compilação; o recibo registra o hash sem assinatura, o hash assinado e o thumbprint.
- `scripts/build_installer.ps1 -InternalSignThumbprint` exige cliente e instalador `Valid` pelo mesmo certificado.
- `deploy/windows-trust/`: script para confiar (ou remover a confiança) no certificado interno, recusando certificados de CA, com chave privada ou com usos além de Code Signing.

### Compatibilidade
- O nome do instalador continua `...-windows-x64-pilot-unsigned.exe`, porque é o identificador do protocolo de atualização usado pelos clientes já instalados. O canal real fica registrado nos manifestos.
- A assinatura só é reconhecida como confiável nos computadores que instalaram o certificado interno.

## [0.1.4] - 2026-11-16 — Envio integral de arquivos pré-existentes na pasta monitorada

### Alterado
- `TracerCliente.exe` passa a enviar todos os arquivos `.oma` e `.vca` presentes na pasta monitorada, independentemente de o programa ter sido instalado ou ativado antes ou depois da criação dos arquivos.
- Recibos em estado `conflict` ou `uncertain` são revalidados contra o servidor para concluir automaticamente a entrega quando o conflito for resolvido na ponta receptora.

## [0.1.3] — Candidato em desenvolvimento/homologação

### Correções e escopo
- Reconciliar as cópias divergentes e consolidar fontes/configurações exclusivos em P, com snapshots privados e hashes antes da limpeza de C.
- Carregamento estrito de implantação: ausência de destino impede ativação, perfil explícito inválido não escolhe fallback; atualizações preservam origem vinculada.
- Eliminar o quarto produto de atualização; modos internos do Cliente/Entregador e comando nativo Linux, com privilégio separado, assinatura e recuperação sem rollback de dados.
- Gerar pacotes por allowlist, sem perfil administrativo, credenciais ou payloads industriais; WinSW exige caminho/pin explícitos.
- Auditoria de histórico/índice/pacotes e rastreabilidade commit–artefato antes de abertura pública do GitHub.

### Limites de homologação
- Integração local inicial: 467 testes aprovados, 20 skips e um warning de dependência; EXEs reais exercitados em HTTPS de laboratório com fila, idempotência e conflito sem sobrescrita.
- Linux: 16 testes aprovados com UID 0 em árvore/venv isoladas; novas units verificadas com `systemd-analyze verify`. Isso não habilita o timer nem comprova bootstrap da instalação legada.
- Migração: snapshots e hashes conferidos, ambiente virtual recriado no destino, chaves dedicadas validadas e origem de desenvolvimento removida; atalhos administrativos atualizados sem expor o painel.
- Upgrade real do Cliente 0.1.3 para 0.1.4 QA-only aprovado com Inno real e cópia do próprio EXE: handshake, backup de binário, hash novo, origem, configuração, DPAPI e fila preservados. Instalação de laboratório removida; rollback de Inno e Windows limpo continuam gates separados.
- Arquivo Linux QA determinístico validado contra descritor e hashes dos 19 membros; QA não é promovível a release.
- Builds finais `0.1.3` compilados a partir de commit limpo; a auditoria (`scripts/audit_publication.py` + Gitleaks) passa com **0 achados (`PASS`)** na worktree atual, no índice, em todo o histórico Git e em todos os artefatos/pacotes `0.1.3`.
- Aplicação do entregador sob SYSTEM/LocalService exige laboratório administrativo; token Windows atual não é elevado. Não é comprovação de implantação industrial.
- Painel por DNS, redesign e MFA adiados. Authenticode continua adiado.
- Recuperação e gates: `docs/RELEASE_AND_ROLLBACK.md`. Não reutilizar a versão 0.1.2 para bytes novos nem apagar o histórico.

---

Todas as alterações notáveis neste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
e este projeto adere ao [Versionamento Semântico](https://semver.org/lang/pt-BR/).

---

## [0.1.2] - 2026-11-10

### Adicionado
- **Motor de Atualização Automática Segura (`updates/core.py`):**
  - Consulta a releases no GitHub sem necessidade de token pessoal para repositórios públicos.
  - Validação criptográfica de manifestos via assinatura digital **Ed25519** com chave pública pinada.
  - Verificação de integridade dos binários por hash **SHA-256** e proteção rigorosa contra downgrade.
- **Orquestrador de Atualização Desacoplado (`TracerAtualizador.exe`):**
  - Helper executável independente para aplicar atualizações sem conflito de arquivo em uso.
  - Espera determinística de liberação de processo por handles nativos do Windows.
  - Execução silenciosa de instaladores Inno Setup mantendo dados, configurações e tokens DPAPI.
- **Loop em Background de Atualização (`updates/runtime.py`):**
  - Descoberta periódica desacoplada da fila no cliente (`ClientUpdates`) e no entregador (`DeliveryUpdates`).
  - Aplicação segura exclusivamente entre ciclos de sincronização.
- **Desacoplamento de Configuração de Implantação (`configuration.py`):**
  - Suporte a perfil de configuração `deployment.local.json` e template `deploy/deployment.example.json`.
  - URLs de servidor, diretórios de entrega e hosts administrativos parametrizáveis por variáveis de ambiente ou arquivo JSON local.
- **Rotina de Backup Automático Off-VM:**
  - Exportação agendada diária via timer systemd (`tracer-backup-export.timer`) da VM 106 para VM 105 via streaming SSH.
  - Validação de integridade SQLite (`PRAGMA quick_check`) imediata após o recebimento.
- **Scripts de Assinatura e Auditoria:**
  - `scripts/sign_update_release.py`: ferramenta CLI para gerar manifestos assinados com chave privada protegida sob DPAPI.
  - `scripts/audit_publication.py`: auditor automatizado de dados de rede, IPs e domínios internos.

### Modificado
- Atualização de empacotamento Inno Setup (`packaging/client.iss`) para embutir o `TracerAtualizador.exe` e integrar atualização silenciosa.
- Parametrização dos scripts administrativos (`Open-AdminPanel.ps1`, `Definir-Administrador.ps1`) para leitura dinâmica de host.
- Reforço do `.gitignore` para bloquear artefatos sensíveis, credenciais e configurações locais da empresa.

### Segurança
- Chave privada de assinatura Ed25519 mantida fora do repositório sob DPAPI do usuário.
- Binários continuam com status Authenticode não assinado (piloto interno), com integridade garantida pelo protocolo Ed25519 + SHA256.

---

## [0.1.1] - 2026-11-09

### Adicionado
- Redesenho completo da interface do cliente (`client/config_ui.py`) em tema grafite/verde escuro com tela dedicada de ativação inicial e status em tempo real.
- Redesenho responsivo do painel web administrativo (`server/dashboard.py`) com controle de acesso baseado em papéis (RBAC).
- Pipeline de corte para arquitetura queued na VM Linux Debian (VM 106).

### Corrigido
- Contato de lease e renovação automática de sessão entre cliente e servidor.

---

## [0.1.0] - 2026-11-06

### Adicionado
- Primeira versão piloto do cliente Windows com monitoramento de pastas `.oma` e `.vca`.
- Serviço Windows de entrega (`TracerEntregador.exe`) com publicação atômica e prevenção de sobreposição de pedidos.
- API de ingestão segura com tokens protegidos via DPAPI.
